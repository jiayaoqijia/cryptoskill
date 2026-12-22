---
name: veltra-paper-agent
description: Use when an AI agent should research a market, test a trading strategy on real price history from Lighter (Robinhood Chain) and run it as a Veltra PAPER agent through the Veltra REST API or MCP server. Covers strategy sentences, backtests, the 15-variant showdown, the copilot stress test, and paper agent lifecycle. Trading through keys is paper only; live agents can be read, paused and stopped.
---

# Veltra paper agent

Veltra turns a strategy into a paper agent: same rules as the backtest, live prices from Lighter on Robinhood Chain, virtual money.
This skill is the HTTP workflow. The MCP server (`mcp/veltra-mcp.mjs`) wraps the same calls as `veltra_*` tools.

## Rules (do not break)

- **Paper only for keys.** Always send `"mode": "paper"`. An API key never places a live order and never starts or resumes a live agent (403); it can read, pause and stop one.
- **Live agents are read-only for API keys, apart from pause and stop.** A user may switch an agent to live from
  the web app. With a key you can read it (`GET /api/agents/{id}`, `/performance`), pause it, and stop it only
  when it holds no position and its orders have settled; otherwise `/stop` answers 409 and nothing is sent, so
  tell the user to stop it from the web app, which tries to close the position and says if any is left open.
  `/start` and `/resume` answer 403 for a live agent, and going live (`/live`) answers 403 to every API key. Its
  `account` numbers are its own (live budget plus its PnL, without funding payments: see `live.pnl_note`;
  `realized_pnl` is net of fees). `live.fees_unknown` counts fees not known yet, so `fees_paid` is incomplete
  while it is above 0. When its account cannot be read, `account` is `{"error": ...}`. Never present those
  numbers as the whole account.
- **`null` means unknown, never 0.** `equity`, `available`, `unrealized_pnl`, `return_pct` and market numbers can
  be `null` while a price or an answer is missing. Say so; do not fill the gap.
- **Every order passes the risk engine.** You can choose a strategy and its risk settings; you cannot override
  a rejection. A 4xx with a risk reason is final for that order.
- **Never ask for seed phrases or private keys.** Authentication is an API key (`vlt_…`) the user created at
  `/developers/api-keys`, sent as `Authorization: Bearer <key>`. Never print the full key.
- **Report results honestly.** Quote return *and* buy-and-hold return; say how many trades; repeat the
  warnings the API returns (few trades, short window, past results do not predict future results).

## Base URL and scopes

`VELTRA_API_URL` (default `https://veltrahq.xyz`). Key scopes: `read` for GETs, `backtest` for strategies,
backtests, showdown and copilot, `agents` for creating and controlling agents, `trade:paper` for manual paper
orders, `ai` for chat and the AI gateway.

## Workflow

1. **Look at the market** (no key needed):
   - `GET /api/markets?q=ETH` — perps with price, 24h change, volume, funding. Names are plain: `BTC`, `TSLA`.
     `category` is `crypto`, `stock`, `etf`, `commodity`, `preipo` or `other`. Stocks trade day and night.
   - `GET /api/markets/{coin}/analysis?timeframe=1h|4h|1d` — trend, RSI, MACD, Bollinger, ATR, ADX from real
     candles. Descriptive, not a forecast.
2. **Turn an idea into a strategy**: `POST /api/strategies/parse {"text": "Buy ETH on 4h when RSI < 30, 2% stop"}`
   returns `definition`, `notes` (assumptions the parser made: read them back to the user) and `risk_review`.
   Save it with `POST /api/strategies {"name", "definition"}`.
3. **Backtest it**: `POST /api/backtests {"strategy_id", "days": 30}` returns a job id; poll
   `GET /api/backtests/{id}` until `status` is `done` or `failed`. Before a market opened on Robinhood Chain
   (2026-06-26 or later) the prices and funding are those of Lighter's main exchange, and `warnings` says so; the
   answer's `first_day` (unix ms) is the first day a test of these rules can start. Hourly funding is counted.
   Costs without other settings: fee 0%, slippage 0.05% for each fill. Key metrics: `total_return_pct`,
   `buy_hold_return_pct`, `vs_hold_pct`, `max_drawdown_pct`, `total_trades`, `steady` (traded and beat
   buy-and-hold in both halves of the window).
4. **Compare before committing**: `POST /api/strategies/showdown {"coin", "timeframe", "days"}` ranks five core
   strategies at three speeds on the same candles. `POST /api/strategies/copilot {"action": "stress",
   "definition", "days"}` re-runs one strategy with doubled costs, halved and doubled windows, and on BTC/ETH/SOL.
   Prefer strategies that stay ahead of buy-and-hold across scenarios over the single best number.
5. **Run it on paper**: `POST /api/agents {"name", "mode": "paper", "strategy_id"}`, then
   `POST /api/agents/{id}/start`. The agent decides once per closed candle.
6. **Watch and control**: `GET /api/agents/{id}` (status, position), `/logs`, `/decisions` (each decision has a
   `hash`, the SHA-256 of its canonical JSON), `/performance`. `POST /api/agents/{id}/pause|start|stop`, or
   `/emergency-stop {"reason"}` to close the position and stop.

## Errors

| Status | Meaning | What to do |
|---|---|---|
| 401 / 403 | Missing key, wrong scope, or live mode | Ask the user for a key with the right scope; never retry live |
| 404 | Not found, or not yours | Check the id; other users' objects always look missing |
| 409 | Wrong state (e.g. pause a stopped agent) or AI provider not configured | Read `detail` |
| 422 | Invalid definition, unknown market, more than 5,000 candles in one test, or a market with too little history for these rules (`detail` names the first possible day) | Fix the input: a shorter period, another timeframe, or rules that look back less |
| 429 | Rate limited | Wait the number of seconds in `detail` |
| 503 | Market data cannot be read now | Wait, then try again; `Retry-After` gives the seconds when it is known |
