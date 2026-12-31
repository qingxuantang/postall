"""Notifier interface + built-in implementations + factory.

The interface is deliberately two methods:

  notify(message)            -> push a one-way message (alerts, status).
  await_reply(prompt, timeout)-> push a prompt and optionally wait for a human
                                 reply; return the reply text, or None if there
                                 is no interactive channel / it times out.

``await_reply`` returning None is the graceful-degradation contract: a caller
that needs a human pick must have a non-interactive fallback (auto-pick after a
timeout, or read a manually-edited file) and treat None as "nobody answered".
"""
import abc
import json
import os
from typing import Optional


class Notifier(abc.ABC):
    """Base notifier. Subclass and implement ``notify``; override ``await_reply``
    only if your transport can actually receive a reply."""

    @abc.abstractmethod
    def notify(self, message: str, **kwargs) -> bool:
        """Push a one-way message. Return True on success."""
        raise NotImplementedError

    def await_reply(self, prompt: str, timeout: float = 0.0) -> Optional[str]:
        """Push ``prompt`` and wait up to ``timeout`` seconds for a reply.

        Default implementation has no interactive channel: it pushes the prompt
        and returns None immediately, so the caller falls back to its
        non-interactive path. Override in a chat-backed subclass.
        """
        self.notify(prompt)
        return None


class NullNotifier(Notifier):
    """Does nothing. Used when notifications are disabled; keeps callers simple
    (no None-checks) while guaranteeing the non-interactive fallback path."""

    def notify(self, message: str, **kwargs) -> bool:
        return True


class ConsoleNotifier(Notifier):
    """Prints to stdout. The default — always works, zero config, no reply."""

    def notify(self, message: str, **kwargs) -> bool:
        print(f"[notify] {message}")
        return True


class WebhookNotifier(Notifier):
    """POSTs the message as JSON to a configured webhook URL (Slack/Discord/own
    endpoint). One-way only: ``await_reply`` stays the default (returns None)."""

    def __init__(self, url: Optional[str] = None):
        self.url = url or os.getenv("POSTALL_NOTIFIER_WEBHOOK_URL", "")

    def notify(self, message: str, **kwargs) -> bool:
        if not self.url:
            print("[notify] POSTALL_NOTIFIER_WEBHOOK_URL not set; message dropped")
            return False
        try:
            import requests
            payload = {"text": message}
            payload.update(kwargs)
            resp = requests.post(self.url, json=payload, timeout=15)
            if resp.status_code < 300:
                return True
            print(f"[notify] webhook returned {resp.status_code}: {resp.text[:160]}")
            return False
        except Exception as e:  # noqa: BLE001 — best-effort, never raise into a pipeline
            print(f"[notify] webhook failed: {e}")
            return False


_OVERRIDE: Optional[Notifier] = None


def set_notifier(notifier: Optional[Notifier]) -> None:
    """Install a custom notifier (e.g. a chat-backed subclass). Pass None to
    clear and fall back to the env-configured default."""
    global _OVERRIDE
    _OVERRIDE = notifier


def get_notifier() -> Notifier:
    """Return the active notifier: an explicit override if set, else the one
    named by POSTALL_NOTIFIER (console default; none -> NullNotifier)."""
    if _OVERRIDE is not None:
        return _OVERRIDE
    kind = os.getenv("POSTALL_NOTIFIER", "console").strip().lower()
    if kind in ("none", "null", ""):
        return NullNotifier()
    if kind == "webhook":
        return WebhookNotifier()
    return ConsoleNotifier()
