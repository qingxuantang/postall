"""Shared helpers for the PostAll cards module (stdlib only).

Layout (config-driven, all under the active project root):
  - cards live in   <project_root>/cards/*.md
  - config/state/topics live in <project_root>/cards/_data/

Paths come from postall.config.get_project_root() and can be overridden with the
PROJECT_ROOT / POSTALL_CARDS_DIR / POSTALL_CARDS_DATA_DIR env vars. Nothing here
is specific to any deployment. Secrets are read from the environment by NAME
only — never hardcoded, never logged. Every write is atomic (tmp + os.replace).
"""
import json
import os
from pathlib import Path

try:
    from postall.config import get_project_root
except Exception:  # pragma: no cover - lets the module load outside the package
    def get_project_root() -> Path:
        return Path(os.getenv("PROJECT_ROOT", os.getcwd()))


def cards_dir() -> str:
    return os.getenv("POSTALL_CARDS_DIR") or os.path.join(str(get_project_root()), "cards")


def data_dir() -> str:
    return os.getenv("POSTALL_CARDS_DATA_DIR") or os.path.join(cards_dir(), "_data")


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
    """Load cards config, filling safe defaults. Override location with
    POSTALL_CARDS_CONFIG; default <data_dir>/config.json."""
    path = path or os.getenv("POSTALL_CARDS_CONFIG") or data_path("config.json")
    cfg = load_json(path, {})
    cfg.setdefault("llm", {
        "backend": "gemini",
        "model": "gemini-flash-latest",
        "thinking_level": "MEDIUM",
    })
    cfg.setdefault("limits", {
        "max_topics_per_week": 12,
        "max_cards_in_collide": 200,
    })
    cfg.setdefault("project", {
        # Fed into the collision prompt so topics match your channel. Replace.
        "name": "your channel",
        "description": "a channel about <your topic>",
        "output_language": "English",
        # id prefixes for generated cards/topics (keep short, a-z0-9-)
        "card_prefix": "card",
        "topic_prefix": "topic",
    })
    return cfg


def load_dotenv(path=None):
    """Read KEY=VALUE lines from a .env into os.environ (never overwrites).
    Default: <project_root>/.env. Used so a cron/CLI run sees the same keys the
    app does."""
    path = path or os.path.join(str(get_project_root()), ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_state():
    return load_json(data_path("state.json"), {"last_collide_at": None})


def save_state(state):
    save_json_atomic(data_path("state.json"), state)


def load_topics():
    return load_json(data_path("topics.json"), [])


def save_topics(topics):
    save_json_atomic(data_path("topics.json"), topics)


def log(msg):
    print(msg, flush=True)
