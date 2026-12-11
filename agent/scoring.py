"""Transparent scoring + risk flags (published rules, no black box)."""
from __future__ import annotations
import math
from .models import TokenSnapshot

def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def momentum_score(t: TokenSnapshot) -> dict:
    """0-100 from four capped 25-pt components. Missing input = component
    reported as None and excluded from max_possible, never guessed."""
    parts: dict[str, float | None] = {}
    parts["turnover"] = (round(25*_clamp((t.volume_24h_usd/t.liquidity_usd)/3.0),1)
        if t.volume_24h_usd is not None and t.liquidity_usd else None)
    parts["price_move"] = (round(25*_clamp(abs(t.price_change_24h)/100.0),1)
        if t.price_change_24h is not None else None)
    parts["depth"] = (round(25*_clamp((math.log10(t.liquidity_usd)-3)/3.0),1)
        if t.liquidity_usd else None)
    parts["participation"] = (round(25*_clamp((math.log10(t.txns_24h)-1)/3.0),1)
        if t.txns_24h else None)
    return {"total": round(sum(v for v in parts.values() if v is not None),1),
            "components": parts,
            "max_possible": 25*sum(1 for v in parts.values() if v is not None)}

def risk_flags(t: TokenSnapshot) -> list[dict]:
    flags = []
    def add(sev, title, why): flags.append({"severity":sev,"title":title,"explanation":why})
    if t.liquidity_usd is None:
        add("medium","Liquidity unknown","CoinGecko did not report pool liquidity; exit depth cannot be judged.")
    elif t.liquidity_usd < 10_000:
        add("high","Very thin liquidity",f"Only about ${t.liquidity_usd:,.0f} in the pool; even a small sell can crash the price.")
    elif t.liquidity_usd < 50_000:
        add("medium","Thin liquidity",f"About ${t.liquidity_usd:,.0f} in the pool; prices can swing sharply.")
    if t.price_change_24h is not None and abs(t.price_change_24h) >= 50:
        add("high",f"Extreme 24h move ({t.price_change_24h:+.0f}%)","Moves this large often reverse just as fast.")
    elif t.price_change_24h is not None and abs(t.price_change_24h) >= 25:
        add("medium",f"Large 24h move ({t.price_change_24h:+.0f}%)","Well above normal daily volatility.")
    if t.volume_24h_usd is not None and t.liquidity_usd and t.volume_24h_usd/t.liquidity_usd >= 5:
        add("medium","Volume many times liquidity","24h volume is at least 5x pool size: frenzy, wash trading, or both.")
    cap = t.market_cap_usd or t.fdv_usd
    if cap is not None and cap < 100_000:
        add("high","Tiny market cap",f"Valued about ${cap:,.0f}; a handful of wallets can move or abandon it.")
    elif cap is not None and cap < 1_000_000:
        add("medium","Small market cap",f"Valued around ${cap:,.0f}; single traders can dominate.")
    if t.holders is not None and t.holders < 100:
        add("high","Very few holders",f"Only about {t.holders} holders.")
    elif t.holders is not None and t.holders < 500:
        add("medium","Few holders",f"About {t.holders} holders; ownership likely concentrated.")
    if t.pool_age_hours is not None and t.pool_age_hours < 24:
        add("high","Pool under a day old","Brand-new pools are where rug pulls and copycats live. Verify the mint from the project's own channels.")
    elif t.pool_age_hours is not None and t.pool_age_hours < 168:
        add("medium","Pool under a week old","No track record; early liquidity can vanish.")
    if not t.address:
        add("medium","No contract address listed","Cannot confirm this is the real token, not a copycat.")
    if not flags:
        add("info","No rule-based flags triggered","Not a safety guarantee — only that no published threshold was crossed.")
    return flags

def why_moving(t: TokenSnapshot) -> str:
    bits = []
    if t.price_change_24h is not None: bits.append(f"price is {t.price_change_24h:+.1f}% in 24h")
    if t.price_change_1h is not None and abs(t.price_change_1h) >= 5:
        bits.append(f"with {t.price_change_1h:+.1f}% in the last hour")
    if t.volume_24h_usd is not None: bits.append(f"on ${t.volume_24h_usd:,.0f} of 24h volume")
    if t.volume_24h_usd is not None and t.liquidity_usd:
        r = t.volume_24h_usd/t.liquidity_usd
        if r >= 2: bits.append(f"volume is {r:.1f}x pool liquidity (intense vs depth)")
        elif r <= 0.2: bits.append("volume is small vs liquidity (light trading)")
    if t.txns_24h: bits.append(f"across {t.txns_24h:,} transactions")
    if not bits: return "Not enough data reported to explain movement. Missing data is itself a risk signal."
    s = ", ".join(bits); return s[0].upper()+s[1:]+"."
