"""Zero-noise deadman for the daily stream.

The cron-driven fallback only emits a signal when it has work to do; if it stalls,
or a menu/queue row gets stuck in an intermediate state, the absence of output
produces no signal (LL-009/014/019). This checks for *stuck state*, not "did we
post today" (with a skip-by-default policy, posting nothing is legitimate). It
stays silent unless something is actually wedged.

Checks:
  - a menu with a waiting job but no sent_at (its clock never started, so the
    timeout fallback can never fire)
  - a menu still waiting well past the timeout window (the fallback should have
    advanced it on some tick and didn't)
  - a queue row stuck in an intermediate state (needs_review / partial /
    publishing) past a tolerance
Alerts (only on findings) go through postall.notify.
"""
from datetime import datetime, timedelta

from .common import data_path, load_config, load_json, log, tz
from . import workflow

STUCK_STATUSES = {"needs_review", "needs_reconciliation", "partial", "publishing"}


def _aware(ts, cfg):
    try:
        dt = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return None
    return dt.replace(tzinfo=tz(cfg)) if dt.tzinfo is None else dt


def check_menus(now, cfg):
    issues = []
    menus_dir = workflow._menus_dir()
    if not menus_dir.exists():
        return issues
    overdue_grace_min = cfg.get("reply_timeout_hours", 2.5) * 60 + 30
    for path in sorted(menus_dir.glob("*.json")):
        try:
            menu = workflow.load(path)
        except (ValueError, OSError) as exc:
            issues.append("menu %s unreadable: %s" % (path.stem, str(exc)[:80]))
            continue
        waiting = [j for j in menu.get("jobs", []) if j["status"] == "waiting"]
        if not waiting:
            continue
        sent = menu.get("sent_at")
        if not sent:
            age_h = (now.timestamp() - path.stat().st_mtime) / 3600
            if age_h > 2:
                issues.append("menu %s waiting with no sent_at for %.1fh (clock never started)"
                              % (path.stem, age_h))
            continue
        sent_dt = _aware(sent, cfg)
        if sent_dt and (now - sent_dt) > timedelta(minutes=overdue_grace_min):
            issues.append("menu %s still waiting %.0fmin past timeout (fallback didn't advance it)"
                          % (path.stem, (now - sent_dt).total_seconds() / 60))
    return issues


def check_queue(now, cfg):
    issues = []
    queue = load_json(str(workflow._queue_path()), {"queue": []})
    max_h = cfg.get("monitor", {}).get("queue_stuck_hours", 6)
    for row in queue.get("queue", []):
        if row.get("status") not in STUCK_STATUSES:
            continue
        ts = _aware(row.get("scheduled_at", ""), cfg)
        if ts and (now - ts) > timedelta(hours=max_h):
            issues.append("queue row %s stuck in %s for >%dh"
                          % (row.get("topic_name"), row["status"], max_h))
    return issues


def run(cfg=None):
    cfg = cfg or load_config()
    now = datetime.now(tz(cfg))
    issues = check_menus(now, cfg) + check_queue(now, cfg)
    if issues:
        msg = "Daily stream deadman found %d stuck item(s):\n%s" % (len(issues), "\n".join("· " + i for i in issues))
        log(msg)
        try:
            from postall.notify import get_notifier
            get_notifier().notify(msg)
        except Exception as e:  # noqa: BLE001
            log("monitor: notify failed: %s" % e)
    else:
        log("daily deadman: clean")
    return issues
