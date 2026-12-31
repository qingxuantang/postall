"""Generate + review steps for the daily workflow (phase D3).

generate(): for each configured platform, write a draft grounded in the chosen
angle(s) + source, using the channel voice. Self-contained (does not depend on a
prod-only generator): it reuses the same model helper as the angle builder.
review():  run the in-process Director over each draft and return per-file results.
"""
import os
from pathlib import Path

from .angles import _llm_text, _profile

try:
    from postall.config import get_output_dir
except Exception:  # pragma: no cover
    def get_output_dir():
        return Path(os.getenv("OUTPUT_DIR", "output"))

# generic per-platform constraints; override via cfg["generate"]["constraints"]
DEFAULT_CONSTRAINTS = {
    "linkedin": ("Write a LinkedIn post, roughly 800-1500 characters. Strong opening "
                 "hook in the first two lines, line breaks for readability, end with an "
                 "engagement question, no fabricated statistics, no parentheses."),
    "twitter": ("Write ONE single tweet, at most 280 characters. One tight idea, strong "
                "specific hook, no thread, no numbering."),
    "threads": ("Write a Threads post, conversational, under 500 characters."),
    "wechat": ("Write a WeChat article, 800-2000 characters, clear sections, a compelling "
               "first-line title."),
}


def platform_files(cfg):
    plats = cfg.get("platforms")
    if plats:
        return {p["file"]: p["platform"] for p in plats}
    return {"linkedin-posts/linkedin_content.md": "linkedin"}


class Steps:
    def generate(self, video, selection, cfg):
        out = get_output_dir() / "single_topics" / video["topic_name"]
        angles = [video["angles"][n - 1] for n in selection]
        angle_txt = "\n".join("- %s: %s | %s" % (a.get("label", ""), a.get("hook", ""),
                                                 a.get("take", "")) for a in angles)
        transcript = (video.get("transcript", "") or "")[:9000]
        profile = _profile(cfg)
        constraints = dict(DEFAULT_CONSTRAINTS)
        constraints.update(cfg.get("generate", {}).get("constraints", {}))
        for rel, platform in platform_files(cfg).items():
            con = constraints.get(platform, "Write a short, substantive social post.")
            system = ("%s\n\nWrite in the channel's voice. No hype, no fabrication, no "
                      "invented personal history, no parentheses." % profile)
            prompt = ("Source title: %s\nSource URL: %s\nChosen angle(s):\n%s\n\n"
                      "Transcript (excerpt):\n%s\n\n%s\n\nOutput only the post text."
                      % (video.get("title", ""), video.get("url", ""), angle_txt,
                         transcript, con))
            text = _llm_text(system, prompt, cfg, max_tokens=4096)
            f = out / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text.strip() + "\n", encoding="utf-8")
        return True

    def review(self, topic, cfg):
        from postall.director.director import ContentDirector
        out = get_output_dir() / "single_topics" / topic
        director = ContentDirector()
        reviews = []
        for rel, platform in platform_files(cfg).items():
            r = director._review_single_post(out / rel, platform)
            reviews.append(dict(r.to_dict(), review_file=rel))
        return reviews
