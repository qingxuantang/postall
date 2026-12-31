"""Generate / review / publish steps for the daily workflow.

The workflow state machine calls these; they are kept behind a small ``Steps``
object so the state machine (including the LL-026 override logic) is testable on
its own. The real generation (via the engine's ad-hoc generator), the in-process
Director review, and publishing are wired in phase D3; until then these raise a
clear error and tests inject their own steps.
"""


class Steps:
    def generate(self, video, selection, cfg):
        """Generate the platform drafts for the chosen angle(s). Return True on
        success. Wired in phase D3 (wraps generation_controller.generate_adhoc_topic)."""
        raise NotImplementedError("daily generation is wired in phase D3")

    def review(self, topic, cfg):
        """Run the Director over the drafts; return a list of per-file review
        dicts ({review_file, decision, ...}). Wired in phase D3 (in-process
        ContentDirector)."""
        raise NotImplementedError("daily review is wired in phase D3")
