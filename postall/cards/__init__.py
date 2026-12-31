"""
PostAll Cards — a Zettelkasten-style topic-ideation engine (optional module).

Turn an accumulating pool of idea cards into fresh, non-repeating post topics by
*colliding* cross-tag cards, and keep the pool fed with real first-party material
via a weekly rotating story prompt. This is the antidote to a content pipeline
that drifts into generic, echo-chamber output.

Pieces:
  - store   — one-idea-per-card Markdown library (add / load / dedup).
  - collide — cross-tag collision -> candidate topics (topics.json). LLM-backed.
  - story   — weekly rotating question selection to gather first-party answers.
  - run     — CLI: add-card / collide / story / status.

Opt-in: nothing runs unless you call it. Paths are config-driven
(postall.config.get_project_root(); override via PROJECT_ROOT / POSTALL_CARDS_DIR).
See examples/ for a starter config and question bank — replace them with your own.
"""
from .store import load_cards, write_card, next_seq_id, find_duplicate
from .collide import collide
from .story import select_week, build_message

__all__ = [
    "load_cards",
    "write_card",
    "next_seq_id",
    "find_duplicate",
    "collide",
    "select_week",
    "build_message",
]
