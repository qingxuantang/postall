"""Shared helpers for the daily-stream module (stdlib only).

The daily stream is an optional pipeline: watch content sources, rank candidates,
ask a human to pick one, expand it into angle options, generate a post, and
schedule it — complementary to the weekly batch. Everything is config-driven and
isolated under the project root; nothing here is specific to any deployment.

Layout (override via env):
  - config   : <project_root>/daily/config.json      (POSTALL_DAILY_CONFIG)
  - data dir : <project_root>/daily/_data/            (POSTALL_DAILY_DATA_DIR)
"""
import json
import os
from datetime import timezone, timedelta
from pathlib import Path

try:
    from postall.config import get_project_root
except Exception:  # pragma: no cover
    def get_project_root() -> Path:
        return Path(os.getenv("PROJECT_ROOT", os.getcwd()))


def data_dir() -> str:
    return os.getenv("POSTALL_DAILY_DATA_DIR") or os.path.join(str(get_project_root()), "daily", "_data")


def data_path(*parts) -> str:
    return os.path.join(data_dir(), *parts)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json_atomic(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def load_config(path=None):
    """Load the daily config with safe defaults. See examples/config.example.json."""
    path = path or os.getenv("POSTALL_DAILY_CONFIG") or os.path.join(
        str(get_project_root()), "daily", "config.json")
    cfg = load_json(path, {})
    cfg.setdefault("timezone_offset_hours", 0)   # for day-boundary math; set to your tz
    cfg.setdefault("shortlist", {
        "size": 15,
        "max_shows": 3,          # shown this many times unpicked -> retire
        "cooldown_days": 1,      # shown yesterday -> skip today
    })
    cfg.setdefault("source", {"adapter": "manual", "recent_days": 21})
    cfg.setdefault("scoring", {})     # overrides merged onto scoring defaults
    cfg.setdefault("dedup", {"cooldown_days": 14, "people": {}, "series_hints": []})
    cfg.setdefault("reply_timeout_hours", 2.5)   # human-pick window before fallback
    return cfg


def tz(cfg=None):
    cfg = cfg or {}
    return timezone(timedelta(hours=cfg.get("timezone_offset_hours", 0)))


def log(msg):
    print(msg, flush=True)
