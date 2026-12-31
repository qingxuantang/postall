"""Weekly collision: cross-pollinate idea cards into fresh topic angles.

The core idea (a Zettelkasten move): take a pool of idea cards (each one claim +
tags) and ask the model for [cross-tag, seemingly unrelated] combinations, each
collided into a new post-topic angle. This is what keeps a content pipeline from
eating its own tail — instead of re-phrasing old posts, it surfaces genuinely new
angles from the collision of existing ideas.

HARD RULES (unchanged, enforced after the model returns):
- Only cross-tag combinations: the two cards' tag sets must not be identical.
- A combination already used by an existing topic is never re-proposed.
- Each candidate must state its collision point AND why it is surprising.
- At most limits.max_topics_per_week candidates per run.

Output goes to topics.json (status=candidate). Failure is LOUD: a missing key or
a failed LLM call raises; nothing is written, the previous slate stays untouched.
"""
import datetime
import json
import re

from .common import (load_config, load_state, load_topics, log,
                     save_state, save_topics)
from .store import load_cards

COLLIDE_PROMPT = """You are the editorial planner for {channel_name} ({channel_desc}).

Below are idea cards (one idea per card, with tags). Find [cross-tag, seemingly \
unrelated] card combinations and collide them into new post-topic angles.

Requirements:
- Only propose cross-tag combinations: the two cards' tag sets must not be \
identical; prefer cards from different areas.
- Each topic: write the collision point (what the two cards do to each other: \
supplement / contradict / analogy / transfer) and one line on why it is \
surprising. A proposal without reasons does not count.
- Title: ONE line, under ~160 characters, concrete enough that a writer knows \
exactly what to write. No fabricated stats, no invented user stories.
- Write the title in {output_language}. Write collision / why_new in \
{output_language} too.
- At most {max_topics} topics. Output JSON only:
{{"topics": [{{"title": "…", "card_ids": ["…", "…"], \
"collision": "…", "why_new": "…"}}]}}

Cards:
{cards_text}
"""

COLLIDE_SCHEMA = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "card_ids": {"type": "array", "items": {"type": "string"}},
                    "collision": {"type": "string"},
                    "why_new": {"type": "string"},
                },
                "required": ["title", "card_ids", "collision", "why_new"],
            },
        },
    },
    "required": ["topics"],
}


def _cards_text(cards):
    lines = []
    for c in cards:
        tags = ", ".join(c.get("tags") or [])
        lines.append("- %s [%s] %s" % (c.get("id"), tags, c.get("_claim", "")))
    return "\n".join(lines)


def _recent_cards(cards, cap):
    """Cap the prompt size: keep the most recent `cap` cards by trailing id seq."""
    def _seq(c):
        m = re.search(r"(\d+)$", str(c.get("id", "")))
        return int(m.group(1)) if m else 0
    return sorted(cards, key=_seq, reverse=True)[:cap] if len(cards) > cap else cards


def _used_combos(topics):
    used = set()
    for t in topics:
        ids = tuple(sorted(t.get("cards") or []))
        if len(ids) >= 2:
            used.add(ids)
    return used


def _tags_of(card_by_id, card_id):
    return set((card_by_id.get(card_id) or {}).get("tags") or [])


def collide(config=None, dry_run=False, llm=None):
    from .llm import LLM, require_gemini_key  # local import keeps failures lazy
    config = config or load_config()
    require_gemini_key()  # loud guard first: no key -> raise, write nothing
    llm = llm or LLM(config)
    cards = load_cards()
    if len(cards) < 2:
        log("collide: need >= 2 cards, have %d" % len(cards))
        return 0
    limits = config.get("limits", {})
    proj = config.get("project", {})
    max_topics = limits.get("max_topics_per_week", 12)
    topics = load_topics()
    used = _used_combos(topics)
    card_by_id = {c.get("id"): c for c in cards}
    prompt = COLLIDE_PROMPT.format(
        channel_name=proj.get("name", "your channel"),
        channel_desc=proj.get("description", ""),
        output_language=proj.get("output_language", "English"),
        max_topics=max_topics,
        cards_text=_cards_text(_recent_cards(cards, limits.get("max_cards_in_collide", 200))),
    )
    raw = llm.complete(prompt, json_mode=True, json_schema=COLLIDE_SCHEMA)
    data = json.loads(raw)
    topic_prefix = proj.get("topic_prefix", "topic")
    existing_ids = {t.get("id") for t in topics}
    n = len(topics)
    made = 0
    for cand in data.get("topics", [])[:max_topics]:
        ids = list(cand.get("card_ids") or [])
        if len(ids) < 2 or any(i not in card_by_id for i in ids):
            continue
        if tuple(sorted(ids)) in used:
            continue
        tag_sets = [_tags_of(card_by_id, i) for i in ids]
        if len(set().union(*tag_sets)) <= 1 or tag_sets[0] == tag_sets[1]:
            continue  # same-tag-only combination: rejected by the hard rule
        if not (cand.get("collision") or "").strip() or not (cand.get("why_new") or "").strip():
            continue  # no stated surprise: does not count
        n += 1
        topic_id = "%s-%03d" % (topic_prefix, n)
        while topic_id in existing_ids:
            n += 1
            topic_id = "%s-%03d" % (topic_prefix, n)
        topic = {
            "id": topic_id,
            "title": (cand.get("title") or "").strip(),
            "cards": ids,
            "collision": cand.get("collision", "").strip(),
            "why_new": cand.get("why_new", "").strip(),
            "status": "candidate",
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        if dry_run:
            log("[dry-run] would add %s: %s" % (topic_id, topic["title"]))
        else:
            topics.append(topic)
            existing_ids.add(topic_id)
        used.add(tuple(sorted(ids)))
        made += 1
    if not dry_run and made:
        save_topics(topics)
        state = load_state()
        state["last_collide_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        save_state(state)
    log("collide: %d candidate topics" % made)
    return made
