"""Timeout fallback so the human-in-the-loop never stalls the pipeline.

Run this on a short cron (e.g. every 15 min). Two gates, each with a "no reply in
reply_timeout_hours -> default" so the flow never blocks:

  video gate  — a shortlist was pushed but nobody picked. Default policy is
                "skip" (do not post today; the safest default — never post
                without a human pick). Set config["fallback"]["video_gate"]="auto"
                to instead pick the top shortlist item and build its angle menu.
  angle gate  — a menu is waiting past the timeout -> auto-pick its recommended
                angle and run it through to scheduled. This is just
                workflow.process() with no picks (it auto-picks on overdue).

A human reply within the window is handled interactively and marks the pending
state done, so the fallback does not fire. And per LL-026, even after the
fallback has run, an explicit human pick still overrides it up to the point of
publish (workflow.process reopens the auto-filled job).
"""
from datetime import datetime

from .common import data_path, load_config, load_json, log, save_json_atomic, tz
from . import workflow


def _overdue(sent_at, cfg):
    try:
        return workflow.overdue(sent_at, cfg)
    except Exception:
        return False


def _notify(msg):
    try:
        from postall.notify import get_notifier
        get_notifier().notify(msg)
    except Exception as e:  # noqa: BLE001
        log("fallback: notify failed: %s" % e)


def video_fallback(cfg):
    sl = load_json(data_path("pending_shortlist.json"), {})
    if sl.get("status") != "awaiting_video_pick" or not _overdue(sl.get("sent_at", ""), cfg):
        return False
    # reconcile: if a pick was recorded by any path, this is done, not skipped
    picked = set(load_json(data_path("shortlist_state.json"), {}).get("picked", []))
    last = load_json(data_path("last_shortlist.json"), {})
    if last.get("date") == sl.get("date") and {it.get("id") for it in last.get("items", [])} & picked:
        sl["status"] = "done"
        save_json_atomic(data_path("pending_shortlist.json"), sl)
        return False

    policy = cfg.get("fallback", {}).get("video_gate", "skip")
    if policy == "auto" and last.get("items"):
        # auto: take the top item, build its angle menu; the angle gate takes over
        from . import angles as angles_mod
        top = last["items"][0]
        video = angles_mod.process(top["url"], title=top.get("title", ""), cfg=cfg)
        workflow.register([video], cfg)
        sl["status"] = "done"
        save_json_atomic(data_path("pending_shortlist.json"), sl)
        _notify("No pick within the window — auto-selected the top candidate and built its angle menu.")
        return True

    sl["status"] = "skipped"
    save_json_atomic(data_path("pending_shortlist.json"), sl)
    _notify("No pick within the window — skipping today (default). Reply with a number "
            "to still run one.")
    return True


def angle_fallback(cfg):
    results = []
    menus_dir = workflow._menus_dir()
    if not menus_dir.exists():
        return False
    for path in sorted(menus_dir.glob("*.json")):
        try:
            results.extend(workflow.process(path, cfg=cfg))
        except (OSError, ValueError) as exc:
            log("angle menu %s failed: %s" % (path.stem, exc))
    if results:
        lines = []
        for job in results:
            outcome = job.get("scheduled_at") if job["status"] == "scheduled" else job.get("error")
            lines.append("· %s: %s · %s" % (job["video"]["title"], job["status"], outcome))
        _notify("Daily angle processing:\n" + "\n".join(lines))
    return bool(results)


def run(cfg=None):
    cfg = cfg or load_config()
    with workflow.lock(data_path(".fallback.lock"), blocking=False) as acquired:
        if not acquired:
            log("another fallback run in progress; skip")
            return
        v = video_fallback(cfg)
        a = angle_fallback(cfg)
        log("fallback @ %s: video=%s angle=%s"
            % (datetime.now(tz(cfg)).isoformat(timespec="seconds"),
               "fired" if v else "-", "fired" if a else "-"))
