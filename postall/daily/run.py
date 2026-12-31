"""CLI for the PostAll daily-stream module (front half / D1).

  python -m postall.daily.run shortlist [--notify]   # build tonight's shortlist
  python -m postall.daily.run status

More subcommands (angles, generate, schedule, fallback) arrive in later phases.
"""
import argparse
import sys

from .common import data_path, load_config, load_json, log
from . import shortlist as shortlist_mod


def cmd_shortlist(args):
    shortlist_mod.run(load_config(), notify=args.notify)
    return 0


def cmd_status(args):
    cfg = load_config()
    last = load_json(data_path("last_shortlist.json"), {})
    state = load_json(data_path("shortlist_state.json"), {})
    log("source adapter: %s" % cfg.get("source", {}).get("adapter"))
    log("last shortlist: %s (%d items)" % (last.get("date", "-"), len(last.get("items", []))))
    log("state: picked=%d evicted=%d tracked=%d"
        % (len(state.get("picked", [])), len(state.get("evicted", [])),
           len(state.get("history", {}))))
    return 0


def main():
    p = argparse.ArgumentParser(prog="postall.daily.run")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("shortlist")
    s.add_argument("--notify", action="store_true",
                   help="push via the configured notifier instead of printing")
    s.set_defaults(fn=cmd_shortlist)
    st = sub.add_parser("status")
    st.set_defaults(fn=cmd_status)
    args = p.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
