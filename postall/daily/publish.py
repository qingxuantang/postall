"""Publish scheduled daily posts (phase D3).

Reads the pending-publish queue, finds due posts, and — only for platforms you
explicitly opt into via config["publish"]["auto"] — routes each draft to the
corresponding engine publisher. The safe default is empty: nothing is
auto-published, drafts are left marked ready for you to publish by hand
(generate-only). Best-effort with a posted ledger; a publish failure leaves the
row scheduled (never silently lost).

This is deliberately minimal — wire your own richer routing if you need
per-platform accounts, first-comment handling, etc. (the engine publishers
support those; this just calls publisher.publish(content)).
"""
from datetime import datetime

from .common import data_path, load_config, load_json, log, save_json_atomic, tz
from .pipeline import platform_files
from .workflow import _out_dir, _queue_path, lock, load, save

_PUBLISHERS = {
    "linkedin": ("postall.publishers.linkedin_publisher", "LinkedInPublisher"),
    "twitter": ("postall.publishers.twitter_publisher", "TwitterPublisher"),
    "threads": ("postall.publishers.threads_publisher", "ThreadsPublisher"),
}


def _publisher(platform):
    spec = _PUBLISHERS.get(platform)
    if not spec:
        return None
    mod_name, cls_name = spec
    try:
        mod = __import__(mod_name, fromlist=[cls_name])
        return getattr(mod, cls_name)()
    except Exception as e:  # noqa: BLE001
        log("publish: cannot init %s publisher: %s" % (platform, e))
        return None


def _due(queue, cfg):
    now = datetime.now(tz(cfg))
    out = []
    for row in queue.get("queue", []):
        if row.get("status") != "pending":
            continue
        try:
            when = datetime.fromisoformat(row["scheduled_at"])
            if when.tzinfo is None:
                when = when.replace(tzinfo=tz(cfg))
        except Exception:
            continue
        if when <= now:
            out.append(row)
    return out


def publish_due(cfg=None):
    cfg = cfg or load_config()
    auto = set(cfg.get("publish", {}).get("auto", []))   # default: none
    files = platform_files(cfg)
    ledger = load_json(data_path("posted_ledger.json"), {"posted": []})
    with lock(_queue_path().with_suffix(".lock")):
        queue = load(_queue_path(), {"queue": []})
        for row in _due(queue, cfg):
            topic = row["topic_name"]
            if not auto:
                log("publish: %s is due — generate-only (no platforms in publish.auto); "
                    "publish by hand from %s" % (topic, _out_dir() / topic))
                continue
            results, any_ok, any_fail = {}, False, False
            for rel, platform in files.items():
                if platform not in auto:
                    continue
                pub = _publisher(platform)
                content_path = _out_dir() / topic / rel
                if pub is None or not content_path.exists():
                    any_fail = True
                    results[platform] = "unconfigured_or_missing"
                    continue
                try:
                    content = content_path.read_text(encoding="utf-8")
                    pub.publish(content)
                    results[platform] = "ok"
                    any_ok = True
                except Exception as e:  # noqa: BLE001 — best-effort per platform
                    log("publish: %s/%s failed: %s" % (topic, platform, e))
                    results[platform] = "failed"
                    any_fail = True
            if any_ok:
                row["status"] = "partial" if any_fail else "published"
                row["published_at"] = datetime.now(tz(cfg)).isoformat()
                ledger["posted"].append({"topic": topic, "at": row["published_at"], "results": results})
        save(_queue_path(), queue)
    save_json_atomic(data_path("posted_ledger.json"), ledger)
    return ledger
