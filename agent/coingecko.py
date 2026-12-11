"""CoinGecko onchain client (Solana). Key from env only, never printed.

Endpoints (GeckoTerminal-powered onchain API):
  GET /onchain/networks/solana/new_pools?include=base_token
  GET /onchain/networks/solana/trending_pools?include=base_token
  GET /onchain/networks/solana/tokens/{mint}/info        (holders)
  GET /onchain/networks/solana/tokens/{mint}/pools       (token lookup)
Analyst/paid: pro-api.coingecko.com + x-cg-pro-api-key.
Demo key:     api.coingecko.com + x-cg-demo-api-key (COINGECKO_KEY_TYPE=demo).
"""
from __future__ import annotations
import json, os, time, urllib.error, urllib.request
from datetime import datetime, timezone
from .models import TokenSnapshot

CACHE_TTL = int(os.environ.get("CACHE_TTL_SECONDS", "300"))
_cache: dict[str, tuple[float, dict]] = {}

class CoinGeckoError(Exception):
    pass

def api_key() -> str | None:
    return os.environ.get("COINGECKO_API_KEY") or None

def _base_headers():
    key_type = os.environ.get("COINGECKO_KEY_TYPE", "pro").lower()
    base = os.environ.get("COINGECKO_API_BASE") or (
        "https://api.coingecko.com/api/v3" if key_type == "demo"
        else "https://pro-api.coingecko.com/api/v3")
    header = "x-cg-demo-api-key" if key_type == "demo" else "x-cg-pro-api-key"
    return base.rstrip("/"), {header: api_key() or "", "accept": "application/json"}

def _get(path: str) -> dict:
    now = time.time()
    if path in _cache and now - _cache[path][0] < CACHE_TTL:
        return _cache[path][1]
    base, headers = _base_headers()
    req = urllib.request.Request(base + path, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        if path in _cache:
            return _cache[path][1]          # stale beats blank on rate limits
        code = getattr(e, "code", None)
        raise CoinGeckoError(f"CoinGecko request failed for {path}"
                             + (f" (HTTP {code})" if code else f": {e}")) from e
    _cache[path] = (now, data)
    return data

def _f(v):
    try: return float(v) if v is not None else None
    except (TypeError, ValueError): return None

def _age_hours(created):
    if not created: return None
    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).total_seconds() / 3600
    except ValueError:
        return None

def parse_pool(item: dict, included: dict) -> TokenSnapshot:
    attr, rel = item.get("attributes", {}), item.get("relationships", {})
    base_id = (rel.get("base_token", {}).get("data", {}) or {}).get("id", "")
    token = included.get(base_id, {}).get("attributes", {})
    mint = base_id.split("_", 1)[1] if "_" in base_id else token.get("address", "")
    name = attr.get("name", "Unknown pool")
    txns = (attr.get("transactions", {}) or {}).get("h24", {}) or {}
    changes = attr.get("price_change_percentage", {}) or {}
    volumes = attr.get("volume_usd", {}) or {}
    return TokenSnapshot(
        name=token.get("name") or name,
        symbol=token.get("symbol") or name.split("/")[0].strip(),
        address=mint or "", pool_address=attr.get("address", ""),
        price_usd=_f(attr.get("base_token_price_usd")),
        price_change_24h=_f(changes.get("h24")), price_change_1h=_f(changes.get("h1")),
        volume_24h_usd=_f(volumes.get("h24")),
        liquidity_usd=_f(attr.get("reserve_in_usd")),
        market_cap_usd=_f(attr.get("market_cap_usd")), fdv_usd=_f(attr.get("fdv_usd")),
        txns_24h=(int(txns.get("buys", 0)) + int(txns.get("sells", 0))) if txns else None,
        pool_age_hours=_age_hours(attr.get("pool_created_at")))

def _enrich_holders(snap: TokenSnapshot) -> TokenSnapshot:
    if snap.address:
        try:
            info = _get(f"/onchain/networks/solana/tokens/{snap.address}/info")
            holders = (info.get("data", {}).get("attributes", {}).get("holders") or {})
            if holders.get("count") is not None:
                snap.holders = int(holders["count"])
        except Exception:
            pass  # gap stays a gap
    return snap

class CoinGeckoProvider:
    """Live provider. `demo=False`."""
    demo = False
    def scan(self, limit: int = 20) -> list[TokenSnapshot]:
        pools: dict[str, TokenSnapshot] = {}
        for path in ("/onchain/networks/solana/new_pools?page=1&include=base_token",
                     "/onchain/networks/solana/trending_pools?page=1&include=base_token"):
            data = _get(path)
            included = {i["id"]: i for i in data.get("included", []) if "id" in i}
            for item in data.get("data", []):
                snap = parse_pool(item, included)
                if snap.pool_address and snap.pool_address not in pools:
                    pools[snap.pool_address] = snap
        board = list(pools.values())[:limit]
        if os.environ.get("COINGECKO_ENRICH", "1") != "0":
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=8) as pool:
                board = list(pool.map(_enrich_holders, board))
        return board

    def token(self, mint: str) -> TokenSnapshot | None:
        try:
            data = _get(f"/onchain/networks/solana/tokens/{mint}/pools"
                        "?page=1&include=base_token")
        except CoinGeckoError:
            data = None
        if data and data.get("data"):
            included = {i["id"]: i for i in data.get("included", []) if "id" in i}
            snaps = [parse_pool(i, included) for i in data["data"]]
            snaps.sort(key=lambda s: s.liquidity_usd or 0, reverse=True)
            return _enrich_holders(snaps[0])
        for snap in self.scan():            # fallback: match on current board
            if snap.address == mint:
                return snap
        return None

class DemoProvider:
    demo = True
    def scan(self, limit: int = 20):
        from .demo_data import SAMPLE_TOKENS
        return list(SAMPLE_TOKENS)[:limit]
    def token(self, mint: str):
        return next((t for t in self.scan() if t.address == mint), None)

def make_provider():
    """Live if a CoinGecko key is configured, else clearly-labelled demo."""
    return CoinGeckoProvider() if api_key() else DemoProvider()
