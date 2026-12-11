import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.bot import handle_command, run_monitor_cycle
from agent.coingecko import DemoProvider, parse_pool
from agent.decision import decide
from agent.formatting import token_card
from agent.models import TokenSnapshot
from agent.scoring import momentum_score, risk_flags
from agent.store import Store

def snap(**kw):
    base = dict(name="Test", symbol="TST", address="Mint111", pool_address="Pool111",
                price_usd=0.1, price_change_24h=40.0, price_change_1h=5.0,
                volume_24h_usd=300_000, liquidity_usd=200_000,
                market_cap_usd=5_000_000, holders=2_000, txns_24h=5_000,
                pool_age_hours=24*30)
    base.update(kw); return TokenSnapshot(**base)

class TestScoring(unittest.TestCase):
    def test_score_bounds(self):
        s = momentum_score(snap())
        self.assertTrue(0 <= s["total"] <= 100)
        self.assertEqual(s["max_possible"], 100)
    def test_missing_data_not_invented(self):
        s = momentum_score(TokenSnapshot(name="X", symbol="X"))
        self.assertEqual(s["total"], 0)
        self.assertEqual(s["max_possible"], 0)
        self.assertTrue(all(v is None for v in s["components"].values()))
    def test_risk_flags_thin_new(self):
        titles = [f["title"] for f in risk_flags(snap(
            liquidity_usd=5_000, pool_age_hours=3, holders=40))]
        self.assertIn("Very thin liquidity", titles)
        self.assertIn("Pool under a day old", titles)
        self.assertIn("Very few holders", titles)

class TestDecision(unittest.TestCase):
    def test_strong_token_alerts(self):
        d = decide(snap())
        self.assertEqual(d.action, "alert")
        self.assertTrue(d.reasons)
    def test_liquidity_gate_blocks_alert(self):
        d = decide(snap(liquidity_usd=5_000, volume_24h_usd=500_000))
        self.assertEqual(d.action, "ignore")
        self.assertIn("gate", d.reasons[0])
    def test_quiet_token_ignored(self):
        d = decide(snap(price_change_24h=0.1, volume_24h_usd=100,
                        liquidity_usd=50_000, txns_24h=12))
        self.assertEqual(d.action, "ignore")
    def test_too_many_high_flags_no_alert(self):
        d = decide(snap(liquidity_usd=20_000, pool_age_hours=2, holders=30,
                        market_cap_usd=50_000, price_change_24h=90))
        self.assertNotEqual(d.action, "alert")

class TestBot(unittest.TestCase):
    def setUp(self):
        self.provider, self.store = DemoProvider(), Store(path="")
    def test_start_subscribes(self):
        reply = handle_command("/start", 42, self.provider, self.store)
        self.assertIn("Long-Tail Agent", reply)
        self.assertIn(42, self.store.subscribers())
    def test_scan_demo_labelled(self):
        reply = handle_command("/scan", 42, self.provider, self.store)
        self.assertIn("DEMO MODE", reply)
        self.assertIn("SCAT", reply)
    def test_methodology(self):
        self.assertIn("traceable", handle_command("/methodology", 1, self.provider, self.store))
    def test_token_found_and_missing(self):
        mint = self.provider.scan()[0].address
        self.assertIn("DEMO MODE", handle_command(f"/token {mint}", 1, self.provider, self.store))
        self.assertIn("No CoinGecko pool", handle_command("/token Nope111", 1, self.provider, self.store))
        self.assertIn("Usage", handle_command("/token", 1, self.provider, self.store))
    def test_watch_flow(self):
        self.assertIn("empty", handle_command("/watch", 7, self.provider, self.store))
        handle_command("/watch MintABC", 7, self.provider, self.store)
        self.assertIn("MintABC", handle_command("/watch", 7, self.provider, self.store))
        handle_command("/unwatch MintABC", 7, self.provider, self.store)
        self.assertEqual(self.store.watchlist(7), [])
    def test_alerts_toggle(self):
        handle_command("/alerts", 9, self.provider, self.store)
        self.assertIn(9, self.store.subscribers())
        handle_command("/alerts", 9, self.provider, self.store)
        self.assertNotIn(9, self.store.subscribers())
    def test_monitor_alerts_once_only(self):
        self.store.subscribe(1)
        sent = []
        first = run_monitor_cycle(self.provider, self.store,
                                  lambda c, t: sent.append(t))
        second = run_monitor_cycle(self.provider, self.store,
                                   lambda c, t: sent.append(t))
        self.assertGreaterEqual(len(first), 1)
        self.assertEqual(second, [])          # dedupe: once per pool
        self.assertTrue(all("DEMO MODE" in t for t in sent))
    def test_html_escaping(self):
        evil = snap(name="<script>alert(1)</script>", symbol="<b>X")
        card = token_card(evil, decide(evil))
        self.assertNotIn("<script>", card)
        self.assertIn("&lt;script&gt;", card)

class TestParsing(unittest.TestCase):
    def test_parse_pool(self):
        item = {"attributes": {"name": "ABC / SOL", "address": "PoolX",
                "base_token_price_usd": "0.5", "reserve_in_usd": "123456",
                "price_change_percentage": {"h24": "12.5", "h1": "1.0"},
                "volume_usd": {"h24": "9999"},
                "transactions": {"h24": {"buys": 10, "sells": 5}},
                "pool_created_at": "2026-12-01T00:00:00Z"},
                "relationships": {"base_token": {"data": {"id": "solana_MintABC"}}}}
        included = {"solana_MintABC": {"attributes": {"name": "ABC Coin",
                    "symbol": "ABC", "address": "MintABC"}}}
        s = parse_pool(item, included)
        self.assertEqual((s.symbol, s.address, s.txns_24h), ("ABC", "MintABC", 15))
        self.assertEqual(s.liquidity_usd, 123456.0)

if __name__ == "__main__":
    unittest.main()
