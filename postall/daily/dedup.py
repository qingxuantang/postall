"""Subject-level dedup: collapse different clips of the same thing into one key.

Deduping only by source id (e.g. a video id) misses the case where one
conversation is chopped into N clips with N different ids — they'd all slip
through. This derives a "subject signature" from the title (known people /
series), so the same subject collapses to one key, plus a cross-day cooldown so
a subject that already went into the queue won't resurface for a while.

The people-alias map and series hints are *config* (config["dedup"]); the default
is empty, so without config this is a no-op (every title is its own subject,
never mis-merged). Titles with no recognizable subject -> key None -> kept.
State: <data_dir>/posted_subjects.json  {subject_key: "YYYY-MM-DD"}.
"""
import re
from datetime import datetime, timedelta

from .common import data_path, load_json, save_json_atomic, tz

EP_RE = re.compile(r"(?:\bep\.?\s*\d+|#\d+)")
DEFAULT_SERIES_HINTS = ["podcast", "clips", "clip", "full episode", "interview"]


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower().strip())


def subject_key(title, cfg=None):
    """Derive a subject signature; return None if none is recognizable."""
    if not title:
        return None
    dd = (cfg or {}).get("dedup", {}) if cfg else {}
    people = dd.get("people", {})          # alias(lower) -> canonical
    series_hints = dd.get("series_hints", DEFAULT_SERIES_HINTS)
    tl = _norm(title)

    found = set()
    for alias, canon in people.items():
        if re.search(r"(?<![a-z])" + re.escape(alias.lower()) + r"(?![a-z])", tl):
            found.add(canon)
    if found:
        return "ppl:" + "|".join(sorted(found))

    m = re.search(r"[|\-–—]\s*([^|\-–—]{3,60})$", title)
    if m:
        seg = _norm(m.group(1))
        if any(h in seg for h in series_hints) or EP_RE.search(seg):
            seg = re.sub(r"[^a-z0-9 ]", "", seg).strip()
            if seg:
                return "ser:" + seg
    return None


def _subjects_path():
    return data_path("posted_subjects.json")


def load_recent_subjects(cfg=None, ref=None):
    cfg = cfg or {}
    days = cfg.get("dedup", {}).get("cooldown_days", 14)
    ref = ref or datetime.now(tz(cfg))
    cutoff = (ref - timedelta(days=days)).strftime("%Y-%m-%d")
    data = load_json(_subjects_path(), {})
    return {k for k, d in data.items() if d and d >= cutoff}


def record_subject(title, cfg=None, when=None):
    key = subject_key(title, cfg)
    if not key:
        return None
    when = when or datetime.now(tz(cfg or {})).strftime("%Y-%m-%d")
    data = load_json(_subjects_path(), {})
    if data.get(key, "") < when:
        data[key] = when
    save_json_atomic(_subjects_path(), data)
    return key


def filter_candidates(cands, cfg=None, ref=None):
    """Two-layer dedup on a priority-descending list: drop subjects used within
    the cooldown window, and keep only the top-scoring item per subject. Items
    with no recognizable subject (key None) are always kept."""
    recent = load_recent_subjects(cfg, ref=ref)
    seen_keys = set()
    out = []
    for c in cands:
        key = subject_key(c.get("title", ""), cfg)
        if key:
            if key in recent or key in seen_keys:
                continue
            seen_keys.add(key)
        out.append(c)
    return out
