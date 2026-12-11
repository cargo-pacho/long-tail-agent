"""Command handling + autonomous monitor loop (pure, testable).

handle_command(text, chat_id, provider, store) -> reply text
run_monitor_cycle(provider, store, send) -> list of alert dicts sent
`send(chat_id, text)` is injected (Telegram client in production).
"""
from __future__ import annotations
from datetime import datetime, timezone
from .decision import decide
from .formatting import METHODOLOGY, esc, scan_summary, token_card

HELP = """🤖 <b>Long-Tail Agent</b> — autonomous Solana long-tail monitor
I scan new + trending pools on CoinGecko data, score them, apply risk gates, and only interrupt you when a pool passes. Every number is traceable; nothing is invented.

/scan — current board with agent decisions
/watch &lt;mint&gt; — add a token to your watchlist (no arg = show it)
/unwatch &lt;mint&gt; — remove from watchlist
/alerts — subscribe to push alerts (again to unsubscribe) + recent alerts
/token &lt;mint&gt; — full card: score, reasons, risk flags
/methodology — published rules and thresholds
/help — this message

No trading, no custody, no return promises. Not financial advice."""

def _sorted_rows(provider):
    rows = [(t, decide(t)) for t in provider.scan()]
    rows.sort(key=lambda r: r[1].score["total"], reverse=True)
    return rows

def handle_command(text: str, chat_id, provider, store) -> str:
    parts = (text or "").strip().split()
    if not parts:
        return HELP
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1] if len(parts) > 1 else ""
    demo = getattr(provider, "demo", False)

    if cmd in ("/start", "/help"):
        store.subscribe(chat_id)
        return HELP + "\n\n✅ You're subscribed to alerts. /alerts to toggle."
    if cmd == "/methodology":
        return METHODOLOGY
    if cmd == "/scan":
        try:
            return scan_summary(_sorted_rows(provider), demo=demo)
        except Exception as e:
            return f"⚠️ Scan failed: {esc(e)}. Try again shortly."
    if cmd == "/token":
        if not arg:
            return "Usage: /token &lt;Solana mint address&gt;"
        try:
            snap = provider.token(arg)
        except Exception as e:
            return f"⚠️ Lookup failed: {esc(e)}"
        if snap is None:
            return ("No CoinGecko pool found for that mint. Check the address "
                    "from the project's own channels — copycats exist.")
        return token_card(snap, decide(snap), demo=demo)
    if cmd == "/watch":
        if not arg:
            lst = store.watchlist(chat_id)
            if not lst:
                return "Your watchlist is empty. Add one: /watch &lt;mint&gt;"
            lines = ["👀 <b>Your watchlist</b>"]
            for mint in lst:
                try:
                    snap = provider.token(mint)
                except Exception:
                    snap = None
                if snap:
                    d = decide(snap)
                    lines.append(f"• <b>${esc(snap.symbol)}</b> {d.score['total']:.0f}/100 · {d.action} · <code>{esc(mint)}</code>")
                else:
                    lines.append(f"• <code>{esc(mint)}</code> — no pool data found")
            return "\n".join(lines)
        added = store.watch(chat_id, arg)
        return ("👀 Added to your watchlist. I'll include it in monitor cycles."
                if added else "Already on your watchlist.")
    if cmd == "/unwatch":
        if not arg:
            return "Usage: /unwatch &lt;mint&gt;"
        return "Removed." if store.unwatch(chat_id, arg) else "That mint wasn't on your watchlist."
    if cmd == "/alerts":
        if chat_id in store.subscribers():
            store.unsubscribe(chat_id)
            head = "🔕 Unsubscribed from push alerts. /alerts again to re-subscribe."
        else:
            store.subscribe(chat_id)
            head = "🔔 Subscribed — I'll push an alert only when a pool passes the gates."
        recent = store.recent_alerts()
        if recent:
            head += "\n\n<b>Recent alerts:</b>\n" + "\n".join(
                f"🚨 ${esc(a['symbol'])} {a['score']:.0f}/100 · {esc(a['at'])}"
                for a in recent)
        else:
            head += "\n\nNo alerts have fired yet."
        return head
    return "Unknown command. /help lists what I can do."

def run_monitor_cycle(provider, store, send) -> list[dict]:
    """One autonomous cycle: scan -> decide -> alert subscribers (once per
    pool) + notify watchers whose token hits ALERT. Returns alerts sent."""
    sent = []
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows = _sorted_rows(provider)
    demo = getattr(provider, "demo", False)
    for snap, decision in rows:
        if decision.action != "alert" or store.already_alerted(snap.key):
            continue
        card = token_card(snap, decision, demo=demo)
        for chat_id in store.subscribers():
            send(chat_id, card)
        store.mark_alerted(snap.key, snap.symbol, decision.score["total"], now)
        sent.append({"symbol": snap.symbol, "pool": snap.key,
                     "score": decision.score["total"]})
    return sent
