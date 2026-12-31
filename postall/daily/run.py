"""CLI for the PostAll daily-stream module.

  python -m postall.daily.run shortlist [--notify]       # build tonight's shortlist
  python -m postall.daily.run angles <url> [--title T] [--n N]  # build + register an angle menu
  python -m postall.daily.run choose <picks...> [--menu ID]     # pick angle(s) -> generate/schedule
  python -m postall.daily.run sent <menu>                 # mark a menu as sent (start the clock)
  python -m postall.daily.run cancel <menu>
  python -m postall.daily.run status

The generate/review/publish steps that `choose` drives are wired in phase D3.
"""
import argparse
import json
import re
import sys

from .common import data_path, load_config, load_json, log
from . import shortlist as shortlist_mod


def cmd_shortlist(args):
    shortlist_mod.run(load_config(), notify=args.notify)
    return 0


def cmd_angles(args):
    from . import angles as angles_mod
    from . import workflow
    cfg = load_config()
    video = angles_mod.process(args.url, title=args.title, cfg=cfg, n=args.n)
    menu = workflow.register([video], cfg)
    log(json.dumps({"menu": menu["id"], "sent_at": menu["sent_at"],
                    "angles": video["angles"], "rec": video["rec"]}, ensure_ascii=False, indent=2))
    return 0


def cmd_choose(args):
    from . import workflow
    cfg = load_config()
    if args.menu:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", args.menu):
            log("invalid menu id"); return 1
        path = workflow._menus_dir() / (args.menu + ".json")
    else:
        paths = [p for p in workflow._menus_dir().glob("*.json")
                 if any(j["status"] == "waiting" for j in workflow.load(p)["jobs"])]
        if len(paths) != 1:
            log("specify --menu from: " + ", ".join(p.stem for p in paths)); return 1
        path = paths[0]
    picks = [[int(n) for n in grp.split("+")] for grp in args.picks]
    log(json.dumps(workflow.summary(workflow.process(path, picks, cfg=cfg)),
                   ensure_ascii=False, indent=2))
    return 0


def cmd_menu_action(args):
    from . import workflow
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.menu):
        log("invalid menu id"); return 1
    if args.cmd == "sent":
        workflow.mark_sent(args.menu)
    elif args.cmd == "cancel":
        workflow.cancel(args.menu)
    return 0


def cmd_publish(args):
    from . import publish
    publish.publish_due(load_config())
    return 0


def cmd_fallback(args):
    from . import fallback
    fallback.run(load_config())
    return 0


def cmd_deadman(args):
    from . import monitor
    return 1 if monitor.run(load_config()) else 0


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

    a = sub.add_parser("angles")
    a.add_argument("url")
    a.add_argument("--title", default="")
    a.add_argument("--n", type=int, default=4)
    a.set_defaults(fn=cmd_angles)

    ch = sub.add_parser("choose")
    ch.add_argument("picks", nargs="+")
    ch.add_argument("--menu")
    ch.set_defaults(fn=cmd_choose)

    for action in ("sent", "cancel"):
        mp = sub.add_parser(action)
        mp.add_argument("menu")
        mp.set_defaults(fn=cmd_menu_action)

    pb = sub.add_parser("publish")
    pb.set_defaults(fn=cmd_publish)

    fb = sub.add_parser("fallback")
    fb.set_defaults(fn=cmd_fallback)

    dm = sub.add_parser("deadman")
    dm.set_defaults(fn=cmd_deadman)

    st = sub.add_parser("status")
    st.set_defaults(fn=cmd_status)
    args = p.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
