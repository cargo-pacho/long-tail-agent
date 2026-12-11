"""The agent's decision layer: ALERT / WATCH / IGNORE, with reasons.

This is what makes it an agent rather than a feed: on every scan cycle it
researches (CoinGecko data), scores, checks risk gates, and decides whether
a pool is worth interrupting a human for — and can explain either way.
It never trades, never holds keys, and never promises returns.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from .models import TokenSnapshot
from .scoring import momentum_score, risk_flags

ALERT_SCORE = 55.0        # minimum momentum score to alert
WATCH_SCORE = 35.0        # minimum to keep on the watch list
MIN_LIQUIDITY_USD = 10_000  # hard gate: below this, never alert (exit risk)
MAX_HIGH_FLAGS = 2        # more than this many high-severity flags = no alert

@dataclass
class Decision:
    action: str                      # "alert" | "watch" | "ignore"
    score: dict
    flags: list[dict]
    reasons: list[str] = field(default_factory=list)

def decide(t: TokenSnapshot) -> Decision:
    score, flags = momentum_score(t), risk_flags(t)
    total, reasons = score["total"], []
    high = [f for f in flags if f["severity"] == "high"]

    if t.liquidity_usd is not None and t.liquidity_usd < MIN_LIQUIDITY_USD:
        reasons.append(f"Liquidity ${t.liquidity_usd:,.0f} is below the "
                       f"${MIN_LIQUIDITY_USD:,} alert gate — exit risk too high.")
        return Decision("ignore", score, flags, reasons)
    if len(high) > MAX_HIGH_FLAGS:
        reasons.append(f"{len(high)} high-severity risk flags "
                       f"({', '.join(f['title'] for f in high)}) — too risky to alert.")
        return Decision("watch" if total >= WATCH_SCORE else "ignore", score, flags, reasons)
    if total >= ALERT_SCORE:
        reasons.append(f"Momentum score {total:.0f}/100 ≥ {ALERT_SCORE:.0f} alert threshold.")
        if t.liquidity_usd: reasons.append(f"Liquidity ${t.liquidity_usd:,.0f} passes the gate.")
        if high: reasons.append(f"Alerting WITH {len(high)} high flag(s) attached — read them first.")
        return Decision("alert", score, flags, reasons)
    if total >= WATCH_SCORE:
        reasons.append(f"Score {total:.0f}/100 is in watch range ({WATCH_SCORE:.0f}–{ALERT_SCORE:.0f}); "
                       "not worth interrupting you yet.")
        return Decision("watch", score, flags, reasons)
    reasons.append(f"Score {total:.0f}/100 below watch threshold {WATCH_SCORE:.0f}.")
    return Decision("ignore", score, flags, reasons)
