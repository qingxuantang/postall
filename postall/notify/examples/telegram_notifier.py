"""EXAMPLE: a Telegram-backed Notifier (copy + adapt; not imported by default).

Shows how to implement the interactive ``await_reply`` so a pipeline can push an
"angle menu" to a human and read back their pick. Nothing here is specific to any
deployment — the bot token and chat id come from env, and there are no hardcoded
accounts, paths, or credentials.

Usage:
    export POSTALL_TELEGRAM_BOT_TOKEN=123456:abc...
    export POSTALL_TELEGRAM_CHAT_ID=987654321
    from postall.notify import set_notifier
    from postall.notify.examples.telegram_notifier import TelegramNotifier
    set_notifier(TelegramNotifier())

Then any pipeline calling get_notifier().await_reply(...) will prompt that chat
and wait for the next message from it. If the token/chat is unset, it degrades to
printing (so the pipeline still runs its non-interactive fallback).

Requires: requests (already a PostAll dependency).
"""
import os
import time
from typing import Optional

from postall.notify.base import Notifier


class TelegramNotifier(Notifier):
    API = "https://api.telegram.org"

    def __init__(self, token: Optional[str] = None, chat_id: Optional[str] = None):
        self.token = token or os.getenv("POSTALL_TELEGRAM_BOT_TOKEN", "")
        self.chat_id = chat_id or os.getenv("POSTALL_TELEGRAM_CHAT_ID", "")
        self._offset = None  # getUpdates cursor, so we only read messages after the prompt

    def _enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    def notify(self, message: str, **kwargs) -> bool:
        if not self._enabled():
            print(f"[notify] Telegram not configured; message:\n{message}")
            return False
        try:
            import requests
            r = requests.post(
                f"{self.API}/bot{self.token}/sendMessage",
                data={"chat_id": self.chat_id, "text": message},
                timeout=15,
            )
            return r.status_code == 200
        except Exception as e:  # noqa: BLE001 — best-effort
            print(f"[notify] Telegram send failed: {e}")
            return False

    def await_reply(self, prompt: str, timeout: float = 0.0) -> Optional[str]:
        """Send ``prompt`` then poll getUpdates until a message arrives from the
        configured chat, or ``timeout`` seconds pass. Returns the reply text or
        None (None => caller runs its non-interactive fallback)."""
        if not self._enabled():
            print(f"[notify] Telegram not configured; cannot await reply:\n{prompt}")
            return None
        if not self.notify(prompt):
            return None
        import requests
        deadline = time.time() + (timeout if timeout > 0 else 0)
        while True:
            try:
                params = {"timeout": 10}
                if self._offset is not None:
                    params["offset"] = self._offset
                r = requests.get(f"{self.API}/bot{self.token}/getUpdates", params=params, timeout=20)
                for upd in r.json().get("result", []):
                    self._offset = upd["update_id"] + 1
                    msg = upd.get("message") or {}
                    if str((msg.get("chat") or {}).get("id")) == str(self.chat_id):
                        text = msg.get("text")
                        if text:
                            return text
            except Exception as e:  # noqa: BLE001
                print(f"[notify] Telegram poll error: {e}")
            if timeout <= 0 or time.time() >= deadline:
                return None
            time.sleep(2)
