"""Data model. Every field maps to a CoinGecko onchain API field;
missing data stays None and is reported as missing, never invented."""
from __future__ import annotations
from dataclasses import dataclass, field

@dataclass
class TokenSnapshot:
    name: str
    symbol: str
    address: str = ""            # Solana mint
    pool_address: str = ""
    price_usd: float | None = None
    price_change_24h: float | None = None
    price_change_1h: float | None = None
    volume_24h_usd: float | None = None
    liquidity_usd: float | None = None
    market_cap_usd: float | None = None
    fdv_usd: float | None = None
    holders: int | None = None
    txns_24h: int | None = None
    pool_age_hours: float | None = None
    source: str = "coingecko"    # or "demo"
    sparkline: list[float] = field(default_factory=list)

    @property
    def key(self) -> str:
        return self.pool_address or self.address or self.symbol
