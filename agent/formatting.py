"""Telegram HTML formatting. All external strings escaped."""
from __future__ import annotations
import html
from .models import TokenSnapshot
from .decision import Decision
from .scoring import why_moving

def esc(s) -> str:
    return html.escape(str(s), quote=False)

def money(v) -> str:
    if v is None: return "not reported"
    if abs(v) >= 1_000_000: return f"${v/1e6:.2f}M"
    if abs(v) >= 1_000: return f"${v/1e3:.1f}k"
    return f"${v:,.2f}"

def pct(v) -> str:
    return "not reported" if v is None else f"{v:+.1f}%"

def price(v) -> str:
    if v is None: return "not reported"
    return f"${v:.8f}".rstrip("0").rstrip(".") if v < 0.01 else f"${v:,.4f}"

ICON = {"alert": "🚨", "watch": "👀", "ignore": "·"}
SEV = {"high": "🔴", "medium": "🟠", "info": "ℹ️"}

def token_card(t: TokenSnapshot, d: Decision, demo: bool = False) -> str:
    lines = []
    if demo or t.source == "demo":
        lines.append("⚠️ <b>DEMO MODE — fictional sample data</b>")
    lines.append(f"{ICON[d.action]} <b>{esc(t.name)} (${esc(t.symbol)})</b> — "
                 f"agent decision: <b>{d.action.upper()}</b>")
    lines.append(f"Score <b>{d.score['total']:.0f}/100</b> "
                 f"(max possible {d.score['max_possible']} with reported data)")
    lines.append(f"Price {price(t.price_usd)} · 24h {pct(t.price_change_24h)} · "
                 f"1h {pct(t.price_change_1h)}")
    lines.append(f"Liquidity {money(t.liquidity_usd)} · Volume 24h {money(t.volume_24h_usd)} · "
                 f"Txns 24h {t.txns_24h:,}" if t.txns_24h else
                 f"Liquidity {money(t.liquidity_usd)} · Volume 24h {money(t.volume_24h_usd)} · Txns 24h not reported")
    cap = t.market_cap_usd or t.fdv_usd
    lines.append(f"Market cap/FDV {money(cap)} · Holders "
                 f"{t.holders:,}" if t.holders else
                 f"Market cap/FDV {money(cap)} · Holders not reported")
    if t.pool_age_hours is not None:
        lines.append(f"Pool age {t.pool_age_hours:.0f}h")
    lines.append(f"<i>{esc(why_moving(t))}</i>")
    lines.append("<b>Why this decision:</b>")
    lines += [f"• {esc(r)}" for r in d.reasons]
    lines.append("<b>Risk flags:</b>")
    lines += [f"{SEV[f['severity']]} <b>{esc(f['title'])}</b> — {esc(f['explanation'])}"
              for f in d.flags]
    if t.address:
        lines.append(f"Mint: <code>{esc(t.address)}</code>")
        lines.append(f'<a href="https://solscan.io/token/{esc(t.address)}">Solscan</a> · '
                     "verify the mint from the project's own channels")
    lines.append("Data: CoinGecko onchain API. Not financial advice. "
                 "No return is promised; long-tail tokens can go to zero.")
    return "\n".join(lines)

def scan_summary(rows, demo: bool = False) -> str:
    """rows: list[(TokenSnapshot, Decision)] sorted by score desc."""
    head = "⚠️ <b>DEMO MODE — fictional sample data</b>\n" if demo else ""
    lines = [head + "🔭 <b>Long-Tail Agent scan</b> — new + trending Solana pools"]
    for t, d in rows:
        lines.append(f"{ICON[d.action]} <b>${esc(t.symbol)}</b> {d.score['total']:.0f}/100 · "
                     f"24h {pct(t.price_change_24h)} · liq {money(t.liquidity_usd)} · "
                     f"{d.action}")
    lines.append("\nUse /token &lt;mint&gt; for the full card. "
                 "Alerts only fire above the published thresholds — /methodology.")
    return "\n".join(lines)

METHODOLOGY = """🧭 <b>Methodology — every number traceable</b>
Data: CoinGecko onchain API (new + trending Solana pools, token info for holders). Missing fields are shown as "not reported", never estimated.

<b>Momentum score /100</b> — four capped 25-pt components:
• Turnover: 24h volume ÷ liquidity (3x = full points)
• Price move: |24h change| capped at 100%
• Depth: log liquidity ($1k→0, $1M→full)
• Participation: log 24h txns (10→0, 10k→full)

<b>Agent decision</b>
🚨 ALERT: score ≥55, liquidity ≥$10k, ≤2 high risk flags
👀 WATCH: score 35–55 (or too risky to alert)
· IGNORE: below that, or liquidity under the $10k gate
Each pool alerts at most once. Every alert lists its reasons and risk flags.

<b>Risk flags</b> fire on published thresholds: thin liquidity, extreme moves, volume ≫ liquidity, tiny cap, few holders, brand-new pool, missing mint.

This agent never trades, never holds keys, and never promises returns. Not financial advice."""
