"""Turn a picked source item into a menu of distinct angle options.

For an item the human already picked:
  1. extract its text (a transcript, an article) via a ContentExtractor
  2. (optional) a substance pre-gate — only used when auto-pre-filtering
     candidates, never to veto a human's own pick; FAIL-OPEN
  3. ask the model for N mutually-distinct angles + a recommended one (``rec``)

The angles are grounded in the item's real content and in the channel's point of
view (config["channel"]["profile"]). The hard rules below are generic and good
defaults; a project's own voice layer (postall/cards or manual/rules_loader) can
further shape tone. Nothing here is specific to any deployment.
"""
import json
import os
import re
import urllib.request

from .common import load_config

TRANSCRIPT_CLIP = 9000
UA = {"User-Agent": "Mozilla/5.0 (compatible; PostAll-daily/1.0)"}

DEFAULT_PROFILE = (
    "A builder's channel sharing first-person observations and opinions on the "
    "topics it covers. The audience are practitioners; they dislike clickbait and "
    "empty content. Honest, concrete, substance over hype."
)

ANGLE_HARD_RULES = (
    "Hard rules: (1) Show, don't label — do not open with evaluative tags like "
    "'counterintuitively' / 'the crazy part'. (2) No hype, no fabrication, no "
    "forcing. (3) Do not insert product names or self-coronate. (4) Never invent "
    "specific personal history for the author (no 'I spent two days', no made-up "
    "projects) — the take is the opinion/judgement itself, stated directly. (5) No "
    "identity-badge openers ('as someone who builds X', 'people like us who...'); "
    "a good point needs no pedestal."
)


# ---- content extraction ----
class ContentExtractor:
    def extract(self, url):
        raise NotImplementedError


class YouTubeTranscriptExtractor(ContentExtractor):
    """Uses youtube-transcript-api if installed; returns '' otherwise (the angle
    builder then works from the title alone, fail-open)."""

    @staticmethod
    def _video_id(url):
        m = re.search(r"(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{11})", url)
        return m.group(1) if m else url.rsplit("/", 1)[-1].split("=")[-1]

    def extract(self, url):
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            vid = self._video_id(url)
            parts = YouTubeTranscriptApi.get_transcript(vid)
            return " ".join(p["text"] for p in parts).strip()
        except Exception:
            return ""


class ArticleExtractor(ContentExtractor):
    """Crude article text: fetch + strip tags. Good enough as a transcript stand-in
    for the angle prompt; swap in a readability lib if you want cleaner text."""

    def extract(self, url):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                html = r.read().decode("utf-8", "replace")
            html = re.sub(r"(?is)<(script|style|nav|header|footer).*?</\1>", " ", html)
            text = re.sub(r"(?s)<[^>]+>", " ", html)
            return re.sub(r"\s+", " ", text).strip()
        except Exception:
            return ""


_EXTRACTORS = {"youtube": YouTubeTranscriptExtractor, "article": ArticleExtractor}


def get_extractor(cfg):
    name = cfg.get("source", {}).get("extractor")
    if not name:
        name = "youtube" if cfg.get("source", {}).get("adapter") == "youtube_rss" else "article"
    return _EXTRACTORS.get(name, ArticleExtractor)()


# ---- LLM ----
def _llm_text(system, prompt, cfg, max_tokens=4096):
    import anthropic
    model = cfg.get("angles", {}).get("model") or os.getenv("POSTALL_ANGLES_MODEL", "claude-sonnet-5-5")
    key = os.getenv("ANTHROPIC_API_KEY", "")
    client = anthropic.Anthropic(api_key=key)
    kwargs = {"model": model, "max_tokens": max_tokens,
              "messages": [{"role": "user", "content": prompt}]}
    if system:
        kwargs["system"] = system
    r = client.messages.create(**kwargs)
    texts = [b.text for b in r.content if getattr(b, "type", None) == "text"]
    if not texts:
        raise ValueError("no text block in model response")
    return texts[-1].strip()


def _profile(cfg):
    return cfg.get("channel", {}).get("profile", DEFAULT_PROFILE)


def substance_ok(title, transcript, cfg):
    """FAIL-OPEN substance pre-gate (for auto candidate pre-filtering only)."""
    text = (transcript or "").strip()
    if len(text) < 200:
        return True, None
    prompt = ("%s\n\nTitle: %s\nTranscript (excerpt):\n%s\n\nDoes this contain real, "
              "editorially-usable substance to write an original post about? Reply one "
              "line: `KEEP` or `PASS | <short reason>`."
              % (_profile(cfg), title, text[:TRANSCRIPT_CLIP]))
    try:
        ans = _llm_text(None, prompt, cfg, max_tokens=256)
        if ans.upper().startswith("PASS"):
            reason = ans.split("|", 1)[1].strip() if "|" in ans else "no substance"
            return False, reason
        return True, None
    except Exception as e:  # noqa: BLE001 — fail open
        print("substance gate error (fail-open): %s" % e)
        return True, None


def build_angles(title, transcript, cfg, n=4):
    system = ("%s\n\n%s\n\nYou read a transcript and propose %d mutually-distinct "
              "angles for the author — each an editorial take they could write into one "
              "post, grounded in a real point from the source. For each give: label (a "
              "short title), hook (one opening line / core tension), take (the author's "
              "distinct view in one line). Also give a top-level integer `rec` (1-based) "
              "for the single best angle. Output JSON only: "
              '{"angles":[{"label":..,"hook":..,"take":..}], "rec": 1}'
              % (_profile(cfg), ANGLE_HARD_RULES, n))
    prompt = "Title: %s\nTranscript (excerpt):\n%s\n\nGive %d distinct angles." % (
        title, (transcript or "")[:TRANSCRIPT_CLIP], n)
    txt = _llm_text(system, prompt, cfg, max_tokens=8192)
    m = re.search(r"\{.*\}", txt, re.S)
    raw = m.group(0) if m else txt
    try:
        d = json.loads(raw)
        return d.get("angles", []), int(d.get("rec", 1))
    except Exception:
        return [{"label": "parse failed", "hook": txt[:300], "take": "", "_raw": txt}], 1


def process(url, title="", cfg=None, n=4):
    """Build a menu-ready video dict for one picked item."""
    cfg = cfg or load_config()
    item_id = YouTubeTranscriptExtractor._video_id(url)
    transcript = get_extractor(cfg).extract(url)
    no_tx = len(transcript) < 80
    if no_tx:
        transcript = ("[No transcript available for this item; only the title is known] "
                      "Title: %s. Infer the likely topic from the title and propose "
                      "writable angles, but do NOT invent specific facts/numbers/quotes "
                      "from the source — ground angles in what the title makes certain." % title)
    angles, rec = build_angles(title, transcript, cfg, n)
    return {"id": item_id, "url": url, "title": title, "status": "ok",
            "transcript_chars": len(transcript), "no_transcript": no_tx,
            "angles": angles, "rec": rec, "transcript": transcript}
