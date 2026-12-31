"""Durable selection + scheduling orchestrator for the daily stream.

A "menu" (angle_menus/<id>.json) holds one job per picked item:
  {id, sent_at, jobs:[{video, status, selection, auto, draft_hashes, ...}]}
Job states: waiting -> selected -> drafted -> reviewed -> scheduled
            (+ needs_review on any error, cancelled on cancel)
A "queue" (pending_publish.json) holds the scheduled posts:
  {queue:[{topic_name, title, status, draft_hashes, scheduled_at}]}
Both are guarded by fcntl file locks for safe concurrency.

The generate + review steps are injected (a ``Steps`` object) so the state
machine is testable on its own and D3 wires the real generation/Director/publish.

LL-026 (human override of a timeout fallback): if a human supplies an explicit
pick after the fallback already auto-filled a job, we REOPEN that job and
regenerate — as long as it has not passed the point of no return (its queue row
is still pre-publish: pending/needs_review). A human's choice is never silently
dropped into a no-op.
"""
import fcntl
import hashlib
import json
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from .common import data_dir, load_config, tz

try:
    from postall.config import get_output_dir
except Exception:  # pragma: no cover
    import os
    def get_output_dir():
        return Path(os.getenv("OUTPUT_DIR", "output"))

PASS = {"approve", "approve_with_notes"}


def _menus_dir():
    return Path(data_dir()) / "angle_menus"


def _queue_path():
    return Path(data_dir()) / "pending_publish.json"


def _out_dir():
    return get_output_dir() / "single_topics"


def _platform_files(cfg):
    """{content_file: platform} the daily post produces. Config-driven; default
    LinkedIn only. Override via cfg["platforms"] = [{file, platform}, ...]."""
    plats = cfg.get("platforms")
    if plats:
        return {p["file"]: p["platform"] for p in plats}
    return {"linkedin-posts/linkedin_content.md": "linkedin"}


@contextmanager
def lock(path, blocking=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        yield True


def load(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def register(videos, cfg=None, menu_id=None, sent_at=None):
    cfg = cfg or load_config()
    if not videos:
        raise ValueError("empty menu")
    menu_id = menu_id or videos[0]["id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", menu_id):
        raise ValueError("invalid menu ID")
    path = _menus_dir() / (menu_id + ".json")
    with lock(path.with_suffix(".lock")):
        existing = load(path)
        if existing is None:
            jobs = []
            for source in videos:
                video = dict(source)
                video.setdefault("topic_name", "daily_" + re.sub(r"[^A-Za-z0-9_-]", "", str(video["id"])))
                if not re.fullmatch(r"[A-Za-z0-9_-]+", video["topic_name"]):
                    raise ValueError("invalid topic name")
                if not 1 <= video.get("rec", 1) <= len(video["angles"]):
                    raise ValueError("invalid recommended angle")
                jobs.append({"video": video, "status": "waiting"})
            existing = {"id": menu_id,
                        "sent_at": sent_at or datetime.now(tz(cfg)).isoformat(),
                        "jobs": jobs}
            save(path, existing)
        return existing


def mark_sent(menu_id, cfg=None):
    cfg = cfg or load_config()
    path = _menus_dir() / (menu_id + ".json")
    with lock(path.with_suffix(".lock")):
        menu = load(path)
        if not menu.get("sent_at"):
            menu["sent_at"] = datetime.now(tz(cfg)).isoformat()
            save(path, menu)
        return menu


def fingerprint(topic, cfg):
    hashes = {}
    for name in _platform_files(cfg):
        contents = (_out_dir() / topic / name).read_bytes()
        if not contents.strip():
            raise ValueError("empty draft: %s" % name)
        hashes[name] = hashlib.sha256(contents).hexdigest()
    return hashes


def overdue(timestamp, cfg):
    sent = datetime.fromisoformat(timestamp)
    if sent.tzinfo is None:
        sent = sent.replace(tzinfo=tz(cfg))
    hours = cfg.get("reply_timeout_hours", 2.5)
    return datetime.now(tz(cfg)) - sent > timedelta(hours=hours)


def enqueue_reviewed(topic, title, hashes, cfg):
    from .dedup import record_subject
    hour = cfg.get("schedule", {}).get("hour", 10)
    with lock(_queue_path().with_suffix(".lock")):
        queue = load(_queue_path(), {"queue": []})
        entry = next((row for row in queue["queue"] if row["topic_name"] == topic), None)
        if entry and entry["status"] != "needs_review":
            if entry["status"] not in ("pending", "published", "publishing", "partial") \
                    or entry.get("draft_hashes") != hashes:
                raise ValueError("topic already queued with another revision")
        else:
            day = datetime.now(tz(cfg)) + timedelta(days=1)
            occupied = {row["scheduled_at"][:10] for row in queue["queue"]
                        if row["status"] in ("pending", "published", "partial", "publishing")}
            while day.date().isoformat() in occupied:
                day += timedelta(days=1)
            entry = entry if entry is not None else {}
            entry.update(topic_name=topic, title=title, status="pending", draft_hashes=hashes,
                         scheduled_at=day.replace(hour=hour, minute=0, second=0,
                                                  microsecond=0).isoformat())
            if entry not in queue["queue"]:
                queue["queue"].append(entry)
            save(_queue_path(), queue)
        record_subject(title, cfg, when=entry["scheduled_at"][:10])
        return entry["scheduled_at"]


def hold_for_review(topic):
    with lock(_queue_path().with_suffix(".lock")):
        queue = load(_queue_path(), {"queue": []})
        for item in queue["queue"]:
            if item["topic_name"] != topic:
                continue
            if item["status"] not in ("pending", "needs_review"):
                raise ValueError("cannot reopen a queue entry in status %s" % item["status"])
            item["status"] = "needs_review"
            save(_queue_path(), queue)


def _queue_reopenable(topic):
    """A human override is only allowed before the point of no return: the
    topic's queue row is still pending/needs_review, or not queued yet. Once
    publishing/published/partial it is irreversible and cannot be overridden."""
    queue = load(_queue_path(), {"queue": []})
    row = next((r for r in queue["queue"] if r["topic_name"] == topic), None)
    return row is None or row["status"] in ("pending", "needs_review")


def run_job(path, menu, job, steps, cfg):
    video = job["video"]
    topic = video["topic_name"]
    try:
        if job["status"] == "selected":
            ok = steps.generate(video, job["selection"], cfg)
            if not ok:
                raise RuntimeError("draft generation failed")
            job["status"] = "drafted"
            save(path, menu)
        if job["status"] == "drafted":
            hashes = fingerprint(topic, cfg)
            reviews = steps.review(topic, cfg)
            if fingerprint(topic, cfg) != hashes:
                raise ValueError("draft changed during review")
            if {row["review_file"] for row in reviews} != set(_platform_files(cfg)) or any(
                    row["decision"] not in PASS for row in reviews):
                raise ValueError("Director requested further review")
            job.update(status="reviewed", draft_hashes=hashes)
            save(path, menu)
        if fingerprint(topic, cfg) != job["draft_hashes"]:
            raise ValueError("draft changed after review")
        job["scheduled_at"] = enqueue_reviewed(topic, video["title"], job["draft_hashes"], cfg)
        job["status"] = "scheduled"
        job.pop("error", None)
    except Exception as exc:  # noqa: BLE001 — any step failure -> needs_review (loud, never silent)
        job.update(status="needs_review", error=str(exc)[:300])
    save(path, menu)


def process(path, picks=None, rereview=False, steps=None, cfg=None):
    cfg = cfg or load_config()
    steps = steps or _default_steps()
    with lock(path.with_suffix(".lock"), blocking=picks is not None or rereview) as acquired:
        if not acquired:
            return []
        menu = load(path)
        human = picks is not None
        waiting = [job for job in menu["jobs"] if job["status"] == "waiting"]
        targets = waiting
        if human:
            if not waiting:
                # LL-026: an explicit human pick must override a timeout-fallback
                # auto result, up to the point of publish, never a silent no-op.
                reopenable = [job for job in menu["jobs"]
                              if job.get("auto")
                              and job["status"] in ("selected", "drafted", "reviewed", "scheduled")
                              and _queue_reopenable(job["video"]["topic_name"])]
                if not reopenable:
                    return menu["jobs"]
                for job in reopenable:
                    try:
                        hold_for_review(job["video"]["topic_name"])
                    except ValueError:
                        pass  # no pre-publish queue row to reopen; re-queued on regen
                    for key in ("draft_hashes", "scheduled_at", "error"):
                        job.pop(key, None)
                targets = reopenable
            if len(picks) != len(targets):
                raise ValueError("supply one angle selection per video")
            for job, nums in zip(targets, picks):
                if not nums or len(set(nums)) != len(nums) or any(
                        not 1 <= n <= len(job["video"]["angles"]) for n in nums):
                    raise ValueError("invalid angle selection")
        elif waiting and menu.get("sent_at") and overdue(menu["sent_at"], cfg):
            picks = [[job["video"].get("rec", 1)] for job in waiting]
        if picks is not None:
            for job, nums in zip(targets, picks):
                job.update(selection=nums, status="selected",
                           selected_at=datetime.now(tz(cfg)).isoformat(), auto=not human)
            save(path, menu)
        results = []
        for job in menu["jobs"]:
            if rereview and job["status"] in ("needs_review", "scheduled"):
                hold_for_review(job["video"]["topic_name"])
                job["status"] = "drafted"
                save(path, menu)
            if job["status"] in ("selected", "drafted", "reviewed"):
                run_job(path, menu, job, steps, cfg)
                results.append(job)
        return results


def cancel(menu_id, cfg=None):
    path = _menus_dir() / (menu_id + ".json")
    with lock(path.with_suffix(".lock")):
        menu = load(path)
        topics = {job["video"]["topic_name"] for job in menu["jobs"]}
        with lock(_queue_path().with_suffix(".lock")):
            queue = load(_queue_path(), {"queue": []})
            rows = [item for item in queue["queue"] if item["topic_name"] in topics]
            if any(item["status"] not in ("pending", "needs_review", "cancelled") for item in rows):
                raise ValueError("a publication has already started")
            for item in rows:
                item["status"] = "cancelled"
            if rows:
                save(_queue_path(), queue)
            for job in menu["jobs"]:
                job["status"] = "cancelled"
            save(path, menu)


def summary(jobs):
    return [{k: v for k, v in job.items() if k != "video"} | {"title": job["video"]["title"]}
            for job in jobs]


def _default_steps():
    """Real generate/review steps (wired in phase D3). Importable lazily so the
    state machine loads without the generation backend present."""
    from . import pipeline
    return pipeline.Steps()
