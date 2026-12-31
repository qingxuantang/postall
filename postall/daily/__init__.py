"""
PostAll Daily — an optional daily content-stream pipeline.

Complementary to the weekly batch: watch content sources, rank candidates, ask a
human to pick one, expand it into angle options, generate a post, and schedule it.
Built in phases:

  - sources  — pluggable SourceAdapter (youtube_rss, manual URLs)      [D1]
  - scoring  — config-driven candidate ranking                         [D1]
  - dedup    — subject-level dedup (collapse clips of the same thing)   [D1]
  - shortlist— nightly shortlist with cooldown rotation, via notify     [D1]
  - angles   — picked item -> transcript -> N distinct angle options    [D2]
  - workflow — durable selection + scheduling state machine (LL-026     [D2]
               human-override, fcntl locks)
  - pipeline — generate (per-platform, angle-grounded) + in-process      [D3]
               Director review steps the workflow drives
  - publish  — conservative queue publisher; generate-only by default,   [D3]
               auto-publishes only platforms opted into publish.auto
  - fallback — timeout gates so the human-in-the-loop never stalls       [D4]
  - monitor  — zero-noise deadman for stuck menus/queue rows             [D4]

Opt-in and config-driven (postall.config.get_project_root; POSTALL_DAILY_* env
overrides). See examples/config.example.json. The human-in-the-loop pick uses the
postall.notify module; with nothing configured it degrades to printing + reading
last_shortlist.json.
"""
from .shortlist import build_shortlist, run as run_shortlist

__all__ = ["build_shortlist", "run_shortlist"]
