#!/usr/bin/env python3
"""Long-Tail Agent entry point.

  python3 main.py --demo     # no keys: print a demo scan + decisions + cards
  python3 main.py --once     # one monitor cycle (needs keys for live/send)
  python3 main.py            # run bot: long polling + monitor loop

Env: TELEGRAM_BOT_TOKEN, COINGECKO_API_KEY, COINGECKO_KEY_TYPE (pro|demo),
     MONITOR_INTERVAL_SECONDS (default 900), AGENT_STATE_PATH, PORT (health).
Without a CoinGecko key the agent runs in clearly-labelled DEMO mode.
"""
from __future__ import annotations
import argparse, html, os, re, sys, threading, time

from agent.bot import handle_command, run_monitor_cycle
from agent.coingecko import make_provider
from agent.decision import decide
from agent.formatting import scan_summary, token_card
from agent.store import Store

def _plain(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))

def demo() -> int:
    provider, store = make_provider(), Store(path="")
    rows = [(t, decide(t)) for t in provider.scan()]
    rows.sort(key=lambda r: r[1].score["total"], reverse=True)
    print(_plain(scan_summary(rows, demo=provider.demo)))
    for snap, decision in rows[:2]:
        print("\n" + "-" * 60)
        print(_plain(token_card(snap, decision, demo=provider.demo)))
    sent = []
    store.subscribe(1)
    alerts = run_monitor_cycle(provider, store,
                               lambda cid, txt: sent.append((cid, txt)))
    print(f"\nMonitor cycle: {len(alerts)} alert(s) would be pushed: "
          f"{[a['symbol'] for a in alerts]}")
    print("Demo OK. Set TELEGRAM_BOT_TOKEN + COINGECKO_API_KEY to go live.")
    return 0

def _health_server(port: int):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"Long-Tail Agent running"
            self.send_response(200)
            self.send_header("content-type", "text/plain")
            self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    HTTPServer(("0.0.0.0", port), H).serve_forever()

def run() -> int:
    from agent.telegram import TelegramClient, TelegramError
    try:
        tg = TelegramClient()
    except TelegramError as e:
        print(f"{e}. Create a bot with @BotFather, then set the env var. "
              "Running demo instead:\n")
        return demo()
    provider, store = make_provider(), Store()
    me = tg.get_me()
    print(f"Long-Tail Agent live as @{me.get('username')} "
          f"({'DEMO data' if provider.demo else 'live CoinGecko data'})")
    if os.environ.get("PORT"):
        threading.Thread(target=_health_server,
                         args=(int(os.environ["PORT"]),), daemon=True).start()
    interval = int(os.environ.get("MONITOR_INTERVAL_SECONDS", "900"))

    def monitor():
        while True:
            try:
                alerts = run_monitor_cycle(provider, store, tg.send_message)
                print(f"monitor cycle: {len(alerts)} alert(s)")
            except Exception as e:
                print(f"monitor cycle error: {e}")
            time.sleep(interval)
    threading.Thread(target=monitor, daemon=True).start()

    offset = None
    while True:
        try:
            for update in tg.get_updates(offset=offset):
                offset = update["update_id"] + 1
                msg = update.get("message") or {}
                chat_id = (msg.get("chat") or {}).get("id")
                if chat_id is None or not msg.get("text"):
                    continue
                reply = handle_command(msg["text"], chat_id, provider, store)
                tg.send_message(chat_id, reply)
        except KeyboardInterrupt:
            return 0
        except Exception as e:
            print(f"poll error: {e}; retrying in 5s")
            time.sleep(5)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    if args.demo:
        sys.exit(demo())
    if args.once:
        provider, store = make_provider(), Store()
        alerts = run_monitor_cycle(provider, store,
                                   lambda cid, txt: print(_plain(txt)))
        print(f"{len(alerts)} alert(s)")
        sys.exit(0)
    sys.exit(run())
