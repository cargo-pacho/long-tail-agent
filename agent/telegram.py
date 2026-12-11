"""Minimal Telegram Bot API client (stdlib, long polling).
Token from TELEGRAM_BOT_TOKEN env only — never hardcoded or printed."""
from __future__ import annotations
import json, os, urllib.request

class TelegramError(Exception):
    pass

class TelegramClient:
    def __init__(self, token: str | None = None):
        self._token = token or os.environ.get("TELEGRAM_BOT_TOKEN") or ""
        if not self._token:
            raise TelegramError("TELEGRAM_BOT_TOKEN is not set")

    def _call(self, method: str, payload: dict, timeout: int = 35) -> dict:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{self._token}/{method}",
            data=json.dumps(payload).encode(),
            headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode())
        except Exception as e:
            raise TelegramError(f"Telegram {method} failed: {e}") from e
        if not data.get("ok"):
            raise TelegramError(f"Telegram {method} error: {data.get('description')}")
        return data["result"]

    def get_me(self) -> dict:
        return self._call("getMe", {})

    def send_message(self, chat_id, text: str) -> dict:
        return self._call("sendMessage", {
            "chat_id": chat_id, "text": text[:4096],
            "parse_mode": "HTML", "disable_web_page_preview": True})

    def get_updates(self, offset: int | None = None, timeout: int = 25) -> list:
        payload = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        return self._call("getUpdates", payload, timeout=timeout + 10)
