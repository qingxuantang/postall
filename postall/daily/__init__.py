"""
PostAll Daily — an optional daily content-stream pipeline.

Complementary to the weekly batch: watch content sources, rank candidates, ask a
human to pick one, expand it into angle options, generate a post, and schedule it.
Built in phases; this package currently ships the front half (D1):

  - sources  — pluggable SourceAdapter (youtube_rss, manual URLs)
  - scoring  — config-driven candidate ranking
  - dedup    — subject-level dedup (collapse clips of the same thing)
  - shortlist— nightly shortlist with cooldown rotation, pushed via postall.notify

Opt-in and config-driven (postall.config.get_project_root; POSTALL_DAILY_* env
overrides). See examples/config.example.json. The human-in-the-loop pick uses the
postall.notify module; with nothing configured it degrades to printing + reading
last_shortlist.json.
"""
from .shortlist import build_shortlist, run as run_shortlist

__all__ = ["build_shortlist", "run_shortlist"]
