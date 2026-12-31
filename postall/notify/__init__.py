"""
PostAll Notify — optional human-in-the-loop notifier.

Some pipelines (the daily content stream, the weekly story prompt) want to push
a message to a human and sometimes wait for a reply (e.g. "pick an angle: 1/2/3").
This module abstracts that behind a tiny interface so the engine never hardcodes
a chat transport.

Opt-in + graceful degradation: if nothing is configured, ``get_notifier()``
returns a ``NullNotifier`` — ``notify()`` is a no-op and ``await_reply()`` returns
``None`` immediately, so a pipeline falls back to its non-interactive path
(auto-pick / manual file) and still runs with no chat integration at all.

Configure via env:
  POSTALL_NOTIFIER              = none | console | webhook   (default: console)
  POSTALL_NOTIFIER_WEBHOOK_URL  = https://...                (for the webhook kind)

To integrate a real chat (Telegram / Slack / Discord), subclass ``Notifier`` and
register it with ``set_notifier()``. A worked template lives in
``postall/notify/examples/telegram_notifier.py``.
"""
from .base import (
    Notifier,
    NullNotifier,
    ConsoleNotifier,
    WebhookNotifier,
    get_notifier,
    set_notifier,
)

__all__ = [
    "Notifier",
    "NullNotifier",
    "ConsoleNotifier",
    "WebhookNotifier",
    "get_notifier",
    "set_notifier",
]
