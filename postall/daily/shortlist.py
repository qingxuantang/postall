"""Build the nightly shortlist and push it to a human for a pick.

Pulls candidates from the configured source, scores + subject-dedups them, then
applies cooldown rotation so the same unpicked item does not spam every night:

  - an item shown yesterday is skipped today (cooldown_days)
  - an item shown max_shows times without being picked is retired
  - a picked item is removed permanently

State: <data_dir>/shortlist_state.json {picked, evicted, history{id:{last_shown,
shown_count}}} and <data_dir>/last_shortlist.json (tonight's ordered list, so a
reply of "7" maps back to an id). Pushing uses postall.notify; with no notifier
configured it just prints (you can read last_shortlist.json and pick manually).
"""
from datetime import datetime, timedelta

from .common import data_path, load_config, load_json, log, save_json_atomic, tz
from .dedup import filter_candidates
from .scoring import categorize, compute_priority
from .sources import get_source


def _load_state():
    s = load_json(data_path("shortlist_state.json"), {})
    s.setdefault("picked", [])
    s.setdefault("evicted", [])
    s.setdefault("history", {})
    return s


def build_shortlist(cfg=None):
    cfg = cfg or load_config()
    sc = cfg.get("shortlist", {})
    size = sc.get("size", 15)
    max_shows = sc.get("max_shows", 3)
    cooldown_days = sc.get("cooldown_days", 1)
    now = datetime.now(tz(cfg))
    today = now.strftime("%Y-%m-%d")
    cold_cutoff = (now - timedelta(days=cooldown_days)).strftime("%Y-%m-%d")

    # gather + score
    cands = get_source(cfg).fetch_candidates()
    scoring = cfg.get("scoring", {})
    scored = []
    for c in cands:
        cat = categorize(c.get("title", ""), scoring)
        if cat == "skip":
            continue
        c = dict(c, category=cat)
        c["priority"] = compute_priority(c, scoring)
        scored.append(c)
    scored.sort(key=lambda c: c["priority"], reverse=True)
    scored = filter_candidates(scored, cfg)

    state = _load_state()
    picked, evicted, hist = set(state["picked"]), set(state["evicted"]), state["history"]
    eligible = []
    for c in scored:
        cid = c["id"]
        if cid in picked or cid in evicted:
            continue
        h = hist.get(cid)
        if h:
            if h.get("last_shown", "") > cold_cutoff:   # shown within cooldown -> skip
                continue
            if h.get("shown_count", 0) >= max_shows:
                evicted.add(cid)
                continue
        eligible.append(c)

    shortlist = eligible[:size]
    for c in shortlist:
        h = hist.setdefault(c["id"], {"shown_count": 0})
        h["last_shown"] = today
        h["shown_count"] = h.get("shown_count", 0) + 1

    state["evicted"] = sorted(evicted)
    save_json_atomic(data_path("shortlist_state.json"), state)
    save_json_atomic(data_path("last_shortlist.json"), {
        "date": today,
        "items": [{"n": i + 1, **{k: c.get(k) for k in
                                  ("id", "title", "channel", "url", "priority",
                                   "category", "published")}}
                  for i, c in enumerate(shortlist)],
    })
    return today, shortlist


def format_message(today, shortlist):
    lines = ["Tonight's candidates (%s) — reply with a number to pick one:" % today, ""]
    for i, c in enumerate(shortlist, 1):
        d = (c.get("published") or "")[:10]
        lines.append("%d. [%s] %s" % (i, (c.get("channel") or "")[:16], (c.get("title") or "")[:72]))
        lines.append("    P%s · %s · %s" % (c.get("priority"), d, c.get("url")))
    return "\n".join(lines)


def run(cfg=None, notify=False):
    cfg = cfg or load_config()
    today, shortlist = build_shortlist(cfg)
    msg = format_message(today, shortlist)
    if notify:
        from postall.notify import get_notifier
        # record a pending-pick marker so a timeout fallback can act (later phase)
        save_json_atomic(data_path("pending_shortlist.json"), {
            "sent_at": datetime.now(tz(cfg)).isoformat(timespec="seconds"),
            "date": today, "status": "awaiting_video_pick",
        })
        get_notifier().notify(msg)
    else:
        print(msg)
    log("shortlist: %d items" % len(shortlist))
    return today, shortlist
