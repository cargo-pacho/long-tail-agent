"""Tiny JSON state: subscribers, per-chat watchlists, alerted pools.
Path from AGENT_STATE_PATH (default data/state.json). Tests use in-memory."""
from __future__ import annotations
import json, os, threading

class Store:
    def __init__(self, path: str | None = None):
        self.path = path if path is not None else os.environ.get(
            "AGENT_STATE_PATH", "data/state.json")
        self._lock = threading.Lock()
        self.data = {"subscribers": [], "watchlists": {}, "alerted": {},
                     "alert_log": []}
        if self.path and os.path.exists(self.path):
            try:
                with open(self.path) as fh:
                    self.data.update(json.load(fh))
            except Exception:
                pass

    def _save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(self.data, fh)
        os.replace(tmp, self.path)

    def subscribe(self, chat_id) -> bool:
        with self._lock:
            if chat_id in self.data["subscribers"]:
                return False
            self.data["subscribers"].append(chat_id); self._save(); return True

    def unsubscribe(self, chat_id) -> bool:
        with self._lock:
            if chat_id not in self.data["subscribers"]:
                return False
            self.data["subscribers"].remove(chat_id); self._save(); return True

    def subscribers(self):
        return list(self.data["subscribers"])

    def watch(self, chat_id, mint: str) -> bool:
        with self._lock:
            lst = self.data["watchlists"].setdefault(str(chat_id), [])
            if mint in lst: return False
            lst.append(mint); self._save(); return True

    def unwatch(self, chat_id, mint: str) -> bool:
        with self._lock:
            lst = self.data["watchlists"].get(str(chat_id), [])
            if mint not in lst: return False
            lst.remove(mint); self._save(); return True

    def watchlist(self, chat_id):
        return list(self.data["watchlists"].get(str(chat_id), []))

    def already_alerted(self, pool_key: str) -> bool:
        return pool_key in self.data["alerted"]

    def mark_alerted(self, pool_key: str, symbol: str, score: float, when: str):
        with self._lock:
            self.data["alerted"][pool_key] = when
            self.data["alert_log"].append(
                {"pool": pool_key, "symbol": symbol, "score": score, "at": when})
            self.data["alert_log"] = self.data["alert_log"][-50:]
            self._save()

    def recent_alerts(self, n: int = 10):
        return list(reversed(self.data["alert_log"][-n:]))
