"""LLM access for the cards module — Gemini via REST (stdlib only).

Design choices (deliberate):
- One backend (Gemini). No silent fallback to another model: if the key is
  missing or the call fails, we RAISE so the caller exits loud rather than
  quietly degrading. No mock — a mock collision must never be mistaken for real.
- The key comes only from the environment (GEMINI_API_KEY); it is checked by
  NAME only and never printed or logged.
- The model is config-driven (llm.model); pick a stronger model there for better
  collisions if you like.
"""
import json
import os
import time
import urllib.error
import urllib.request

from .common import load_config, load_dotenv, log

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_KEY_NAME = "GEMINI_API_KEY"
USER_AGENT = "PostAll-cards/1.0"


def _post_json(url, payload, api_key, timeout=120):
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
        "User-Agent": USER_AGENT,
    }
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def require_gemini_key():
    """Return the key, or raise a loud, actionable error (never the value)."""
    load_dotenv()
    key = os.environ.get(GEMINI_KEY_NAME, "")
    if not key:
        raise RuntimeError(
            "missing %s in the environment (or project .env) — collision cannot "
            "run. Set it and retry." % GEMINI_KEY_NAME)
    return key


class LLM:
    """Gemini-only. complete() retries 3x on retryable errors, then raises."""

    def __init__(self, config=None):
        self.config = config or load_config()
        load_dotenv()
        self.last_usage = None

    def _model(self):
        return self.config.get("llm", {}).get("model", "gemini-flash-latest")

    def _call_gemini(self, prompt, json_mode, max_tokens, json_schema):
        llm_cfg = self.config.get("llm", {})
        model = self._model()
        thinking_level = (llm_cfg.get("thinking_level") or "MEDIUM").upper()
        if thinking_level not in ("LOW", "MEDIUM", "HIGH", "XHIGH"):
            thinking_level = "MEDIUM"
        key = require_gemini_key()
        gen_config = {
            "maxOutputTokens": max(max_tokens, 32768),
            "thinkingConfig": {"thinkingLevel": thinking_level},
        }
        if json_mode:
            gen_config["responseMimeType"] = "application/json"
            if json_schema:
                gen_config["responseSchema"] = json_schema
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen_config,
        }
        url = "%s/%s:generateContent" % (GEMINI_API_BASE, model)
        data = _post_json(url, payload, key)
        usage = data.get("usageMetadata") or {}
        self.last_usage = {
            "model": model,
            "input_tokens": usage.get("promptTokenCount"),
            "output_tokens": usage.get("candidatesTokenCount"),
        }
        cands = data.get("candidates") or []
        if not cands:
            raise RuntimeError("gemini: no candidates (%s)"
                               % (data.get("promptFeedback") or "unknown"))
        parts = ((cands[0].get("content") or {}).get("parts") or [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise RuntimeError("gemini: empty response (finishReason=%s)"
                               % cands[0].get("finishReason"))
        return text

    def complete(self, prompt, json_mode=False, max_tokens=2000, json_schema=None):
        """One backend, up to 3 attempts. Raises RuntimeError if all fail."""
        require_gemini_key()
        last_err = None
        for attempt in range(3):
            try:
                return self._call_gemini(prompt, json_mode, max_tokens, json_schema)
            except urllib.error.HTTPError as e:
                last_err = e
                if e.code in (400, 401, 403, 404):
                    break  # auth / bad request / missing model never heal
                time.sleep(2 * (attempt + 1))
            except Exception as e:  # noqa: BLE001 — retry then raise
                last_err = e
                time.sleep(2 * (attempt + 1))
        raise RuntimeError("LLM call failed on gemini: %s" % (last_err,))
