"""CLI for the PostAll cards module.

  python -m postall.cards.run add-card --text "…" --tags a,b [--why "…"] [--kind idea|story]
  python -m postall.cards.run collide [--dry-run]
  python -m postall.cards.run story [--questions N] [--bank PATH] [--notify]
  python -m postall.cards.run status

Notes:
- collide needs GEMINI_API_KEY in the environment (or the project .env). Missing
  key -> exit 2, loud. No fallback, no mock.
- story selects this week's rotating question subset; --notify pushes it through
  the configured notifier (postall.notify), else it prints.
- Exit codes: 0 ok, 1 usage/config error, 2 external service / key missing.
"""
import argparse
import datetime
import os
import sys

from .common import load_config, load_dotenv, load_state, load_topics, log
from .store import load_cards, next_seq_id, write_card


def cmd_add_card(args):
    cfg = load_config()
    cards = load_cards()
    kind = getattr(args, "kind", None) or "idea"
    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    if kind not in tags:
        tags.append(kind)  # mirror kind as a tag for traceability
    prefix = cfg.get("project", {}).get("card_prefix", "card")
    card_id = next_seq_id(cards, prefix)
    front = {
        "id": card_id,
        "tags": tags,
        "source": {"kind": kind},
        "links": [],
        "created_at": datetime.date.today().isoformat(),
    }
    body = "# %s\n\n%s\n" % (args.text.strip(), (args.why or "").strip())
    path = write_card(front, body)
    log("card wrote %s" % path)
    return 0


def cmd_collide(args):
    from .collide import collide
    try:
        collide(load_config(), dry_run=args.dry_run)
    except RuntimeError as e:
        log("ERROR: %s" % e)
        return 2
    return 0


def cmd_story(args):
    from . import story
    cfg = load_config()
    qpw = args.questions or cfg.get("story", {}).get("questions_per_week", 12)
    selection = story.select_week(bank_path=args.bank, questions_per_week=qpw)
    msg = story.build_message(selection)
    if not msg:
        log("story: no questions found in the bank")
        return 1
    if args.notify:
        from postall.notify import get_notifier
        get_notifier().notify(msg)
    else:
        print(msg)
    return 0


def cmd_status(args):
    cfg = load_config()
    cards = load_cards()
    topics = load_topics()
    by_status = {}
    for t in topics:
        by_status[t.get("status", "?")] = by_status.get(t.get("status", "?"), 0) + 1
    log("cards: %d | topics: %d %s" % (len(cards), len(topics), by_status))
    log("last collide: %s" % load_state().get("last_collide_at"))
    load_dotenv()
    key = os.environ.get("GEMINI_API_KEY", "")
    log("GEMINI_API_KEY: %s" % ("set (len %d)" % len(key) if key else "MISSING -- collide cannot run"))
    log("model: %s" % cfg.get("llm", {}).get("model"))
    return 0


def main():
    p = argparse.ArgumentParser(prog="postall.cards.run")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add-card")
    a.add_argument("--text", required=True)
    a.add_argument("--tags", default="")
    a.add_argument("--why", default="")
    a.add_argument("--kind", default="idea",
                   help="source kind: idea (ad-hoc, default) or story "
                        "(weekly first-party answer)")
    a.set_defaults(fn=cmd_add_card)

    c = sub.add_parser("collide")
    c.add_argument("--dry-run", action="store_true")
    c.set_defaults(fn=cmd_collide)

    s = sub.add_parser("story")
    s.add_argument("--questions", type=int, default=None)
    s.add_argument("--bank", default=None)
    s.add_argument("--notify", action="store_true",
                   help="push via the configured notifier instead of printing")
    s.set_defaults(fn=cmd_story)

    st = sub.add_parser("status")
    st.set_defaults(fn=cmd_status)

    args = p.parse_args()
    try:
        return args.fn(args)
    except RuntimeError as e:
        log("ERROR: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
