"""Candidate scoring: rank source items into a priority order for the shortlist.

priority = recency (capped) + category weight + title-signal boosts/penalties.
This is a coarse first pass — the real selection happens when a human picks an
angle — so it recalls generously rather than pruning aggressively.

All the keyword/weight tables below are *defaults*. Override any of them under
the config's "scoring" block to tune for your niche (keywords, category weights,
the skip list, title boosts). Only Shorts and obvious non-content are skipped.
"""
import re
from datetime import datetime, timezone

# ---- generic defaults (override via config["scoring"]) ----
DEFAULT_CATEGORY_KEYWORDS = {
    "how_to": ["how to", "how does", "how it works", "explained", "tutorial", "guide",
               "beginner", "intro", "introduction", "crash course", "deep dive", "fundamentals"],
    "news": ["release", "released", "launch", "announced", "just dropped", "is here",
             "first look", "hands on", "hands-on", "tested", "review", "update", "roundup"],
    "build": ["build", "building", "how i built", "case study", "ship", "shipped",
              "project", "from scratch", "0 to", "zero to"],
    "analysis": ["why", "vs", "comparison", "compare", "lessons", "mistakes", "deep dive",
                 "breakdown", "state of"],
}
DEFAULT_CAT_WEIGHT = {"how_to": 95, "build": 90, "news": 85, "analysis": 85, "skip": -100}
DEFAULT_RECENCY_CAP = 60
# obvious non-content (not a value judgement on topics — just low-signal formats)
DEFAULT_NON_TOPIC = ["day in my life", "storytime", "grwm", "makeup", "skincare", "recipe",
                     "cooking", "mukbang", "prank", "unboxing haul", "giveaway",
                     "get rich quick", "make money online", "passive income overnight"]
DEFAULT_TITLE_BOOSTS = [
    (["how to", "what is", "explained", "tutorial", "guide", "beginner", "deep dive"], 35),
    (["released", "launch", "announced", "first look", "hands on", "tested", "review"], 30),
    (["mistake", "avoid", "wrong", "best practice", "pitfall", "lesson"], 25),
    ([" vs ", "vs.", "comparison", "compare", "best "], 25),
]
DEFAULT_TITLE_PENALTIES = [
    (["shocking", "insane", "mind-blowing", "mind blowing", "will change everything",
      "destroys", "crushes", "the end of", "you won't believe", "gone wrong"], -30),
    (["comment below", "subscribe", "giveaway", "like and subscribe"], -30),
]
SHORTS_RE = re.compile(r"#(?:shorts?|ytshorts?|reels?)\b", re.IGNORECASE)


def _cfg(scoring):
    s = scoring or {}
    return {
        "keywords": s.get("category_keywords", DEFAULT_CATEGORY_KEYWORDS),
        "weights": s.get("category_weights", DEFAULT_CAT_WEIGHT),
        "recency_cap": s.get("recency_cap", DEFAULT_RECENCY_CAP),
        "non_topic": s.get("non_topic", DEFAULT_NON_TOPIC),
        "boosts": s.get("title_boosts", DEFAULT_TITLE_BOOSTS),
        "penalties": s.get("title_penalties", DEFAULT_TITLE_PENALTIES),
        "fallback_category": s.get("fallback_category", "news"),
    }


def categorize(title, scoring=None):
    c = _cfg(scoring)
    tl = (title or "").lower()
    if SHORTS_RE.search(title or ""):
        return "skip"
    if any(kw in tl for kw in c["non_topic"]):
        return "skip"
    scores = {cat: sum(1 for kw in kws if kw in tl) for cat, kws in c["keywords"].items()}
    scores = {k: v for k, v in scores.items() if v > 0}
    if scores:
        return max(scores, key=scores.get)
    return c["fallback_category"]


def _days_old(published_iso):
    if not published_iso:
        return None
    try:
        pub = datetime.fromisoformat(published_iso.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - pub).days
    except (ValueError, TypeError):
        return None


def compute_priority(item, scoring=None):
    """item: {title, category, published(ISO)}. Returns an int priority."""
    c = _cfg(scoring)
    days = _days_old(item.get("published"))
    recency = 15 if days is None else min(c["recency_cap"], max(0, 90 - days * 2))
    priority = recency + c["weights"].get(item.get("category", ""), 0)
    tl = (item.get("title", "") or "").lower()
    for words, pts in c["boosts"]:
        if any(w in tl for w in words):
            priority += pts
    if re.search(r"\b(\d+)\s*(tips?|tricks?|ways?|things?|mistakes?|lessons?|rules?)\b", tl):
        priority += 30
    for words, pts in c["penalties"]:
        if any(w in tl for w in words):
            priority += pts
    return priority
