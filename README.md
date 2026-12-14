# Long-Tail Agent 🤖

**▶ Live bot:** [@LongTailAgentBot](https://t.me/LongTailAgentBot) · https://long-tail-agent.onrender.com (free tier, first load may take 30-60s to wake)

An autonomous Telegram agent that monitors new + trending Solana long-tail
pools on **CoinGecko onchain data**, scores them with published rules,
applies risk gates, and only interrupts you when a pool is worth it —
with the reasons and risk flags attached. Every number is traceable to
CoinGecko data; missing fields are shown as "not reported", never invented.

Built for the Superteam × CoinGecko **Long Tail AI Agents** track.
It is a distinct project from Long-Tail Scout (the Analytics-track
dashboard): Scout is a human-driven board, this is an agent that runs a
monitor → decide → alert loop on its own. Zero dependencies — Python 3.10+
standard library only.

**Safety stance:** no trading, no custody, no keys, no return promises.
Not financial advice. Long-tail tokens can go to zero.

## Try it in 10 seconds (no keys)

```bash
python3 main.py --demo
```

Demo mode uses clearly-labelled fictional pools and prints a scan, full
token cards, and a monitor cycle. Tests: `python3 -m unittest discover -s tests`

## Go live

1. **Create the bot (2 min):** open Telegram → message **@BotFather** →
   `/newbot` → pick a name (e.g. `Long-Tail Agent`) and a username ending
   in `bot` (e.g. `LongTailAgentBot`). BotFather replies with a token.
   Treat it like a password — never paste it in chat or commit it.
2. **Set env vars** (see `.env.example`):
   - `TELEGRAM_BOT_TOKEN` — from BotFather
   - `COINGECKO_API_KEY` — your CoinGecko key (Analyst/paid or demo)
   - `COINGECKO_KEY_TYPE` — `pro` (default) or `demo`
3. **Run:** `python3 main.py`
4. Open your bot in Telegram and send `/start`.

## Commands

| Command | What it does |
|---|---|
| `/start`, `/help` | Intro + subscribe to alerts |
| `/scan` | Current new + trending board with agent decisions |
| `/token <mint>` | Full card: score, why-moving, decision reasons, risk flags |
| `/watch <mint>` | Add to your watchlist (no arg = show it, live-scored) |
| `/unwatch <mint>` | Remove from watchlist |
| `/alerts` | Toggle push alerts + see recent alerts |
| `/methodology` | Published scoring/decision rules |

## How the agent decides

Every `MONITOR_INTERVAL_SECONDS` (default 900) the loop scans CoinGecko
new + trending Solana pools, enriches holder counts, scores each pool
0–100 (turnover, price move, depth, participation — 25 pts each, capped),
then decides:

- 🚨 **ALERT** — score ≥ 55, liquidity ≥ $10k gate, ≤ 2 high risk flags.
  Pushed to subscribers **once per pool**, reasons + flags attached.
- 👀 **WATCH** — score 35–55, or too risky to alert.
- **IGNORE** — below watch threshold or under the liquidity gate
  (a hot token you can't exit is not an opportunity).

Risk flags fire on published thresholds: thin liquidity, extreme 24h
moves, volume ≫ liquidity, tiny cap, few holders, brand-new pool,
missing mint. Full rules in `agent/decision.py` / `agent/scoring.py`
and via `/methodology` in the bot.

## Architecture

```
main.py            entry: --demo / --once / bot (polling + monitor thread)
agent/coingecko.py CoinGecko onchain client (cache, stale-on-error) + demo provider
agent/scoring.py   momentum score, risk flags, why-moving explainer
agent/decision.py  ALERT/WATCH/IGNORE gates with reasons
agent/bot.py       command handler + autonomous monitor cycle (pure, tested)
agent/telegram.py  minimal Bot API client (long polling, stdlib)
agent/store.py     JSON state: subscribers, watchlists, alerted pools
agent/formatting.py Telegram HTML cards (escaped)
tests/             16 unit tests, no network
```

## Deploy (Render free tier)

`render.yaml` is included. Create a **Web Service** from this repo
(free plan), start command `python3 main.py`, and set
`TELEGRAM_BOT_TOKEN`, `COINGECKO_API_KEY`, `COINGECKO_KEY_TYPE=pro` in
the Render dashboard yourself. The bot binds a tiny health page on
`$PORT`. Note: free instances sleep when idle — long polling keeps it
busy, but a sleeping instance can miss/queue updates; for a hackathon
demo that's acceptable, and state (subscribers/alerted) is on ephemeral
disk, so a restart may re-alert. A paid worker + persistent disk fixes
both if this becomes a product.

Data attribution: CoinGecko. Licence: MIT.
