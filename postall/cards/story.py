"""Weekly story-prompt rotation.

A recurring ritual: every week, ask a human a small, rotating subset of questions
about what they actually did; their real answers become first-party ``story``
cards (``run.py add-card --kind story``) that feed the card pool. This is the
antidote to a pipeline that drifts into generic, echo-chamber content — it keeps
injecting concrete, true, non-repeating raw material at the source.

This module only SELECTS the questions. Pushing them to a human is the notifier's
job (``postall.notify``); landing the answers is ``add-card --kind story``.

The question bank is a Markdown file: one or more ``## Section`` blocks, each with
``**A. ...**`` category headers and ``N. question`` lines. Each week it emits
``questions_per_week`` questions total, split across sections proportionally to
size, picked from a category-interleaved order with a week-rotating offset — so a
week's slice spreads across categories and, over a few weeks, the whole bank gets
asked, then keeps rotating. Deterministic per week (safe to re-run).
"""
import datetime
import os
import re

Q_RE = re.compile(r"^(\d+)\.\s+(.*\S)\s*$")
CAT_RE = re.compile(r"^\*\*([A-Za-z])\.\s*(.*?)\*\*\s*$")
H2_RE = re.compile(r"^##\s+(.*\S)\s*$")


def default_bank_path():
    return (os.getenv("POSTALL_STORY_BANK")
            or os.path.join(os.path.dirname(__file__), "examples", "questions.md"))


def week_index(today=None):
    """Monotonic week counter (advances cleanly across year boundaries)."""
    d = today or datetime.date.today()
    return d.toordinal() // 7


def parse_banks(text):
    """-> ordered list of (section_name, [(num, cat, qtext), ...])."""
    banks = []
    cur_name = None
    cur_cat = None
    cur_list = None
    for line in text.splitlines():
        m = H2_RE.match(line)
        if m:
            cur_name = m.group(1)
            cur_cat = None
            cur_list = []
            banks.append((cur_name, cur_list))
            continue
        if cur_list is None:
            continue
        mc = CAT_RE.match(line)
        if mc:
            cur_cat = mc.group(1)
            continue
        mq = Q_RE.match(line)
        if mq:
            cur_list.append((int(mq.group(1)), cur_cat or "?", mq.group(2)))
    return [(name, qs) for name, qs in banks if qs]


def _allocate(sizes, total):
    """Split `total` across banks proportionally to size, >=1 each (capped at
    the bank's own size), summing to <= total."""
    if not sizes:
        return []
    n = len(sizes)
    alloc = [1] * n
    remaining = max(0, total - n)
    grand = sum(sizes) or 1
    for i, sz in enumerate(sizes):
        alloc[i] += int(remaining * sz / grand)
    alloc = [min(a, sz) for a, sz in zip(alloc, sizes)]
    return alloc


def interleave_by_category(questions):
    """Round-robin across categories so a contiguous slice spreads categories."""
    cats, buckets = [], {}
    for q in questions:
        c = q[1]
        if c not in buckets:
            buckets[c] = []
            cats.append(c)
        buckets[c].append(q)
    out, i, remaining = [], 0, len(questions)
    while remaining:
        c = cats[i % len(cats)]
        if buckets[c]:
            out.append(buckets[c].pop(0))
            remaining -= 1
        i += 1
        if i > len(questions) * len(cats) + len(cats):
            out.extend(q for b in buckets.values() for q in b)
            break
    return out


def _select(questions, k, widx):
    order = interleave_by_category(questions)
    n = len(order)
    if n == 0 or k <= 0:
        return []
    k = min(k, n)
    start = (widx * k) % n
    return [order[(start + i) % n] for i in range(k)]


def select_week(bank_path=None, questions_per_week=12, widx=None):
    """Return [(section_name, [(num, cat, qtext), ...]), ...] for this week."""
    path = bank_path or default_bank_path()
    with open(path, encoding="utf-8") as f:
        banks = parse_banks(f.read())
    if not banks:
        return []
    if widx is None:
        widx = week_index()
    alloc = _allocate([len(qs) for _, qs in banks], questions_per_week)
    out = []
    for (name, qs), k in zip(banks, alloc):
        picked = _select(qs, k, widx)
        if picked:
            out.append((name, picked))
    return out


def build_message(selection, intro=None):
    """Render the weekly selection as plain text for a notifier."""
    if not selection:
        return None
    lines = [intro or "Weekly story prompt — answer a few, however many you like:",
             ""]
    for name, qs in selection:
        lines.append(name)
        for num, _cat, qtext in qs:
            lines.append("%d. %s" % (num, qtext))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
