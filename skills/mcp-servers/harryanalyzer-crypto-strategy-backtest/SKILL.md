---
name: crypto-strategy-backtest
description: Replay a crypto trading rule on 1 day to 2 years of finalized Binance USDT-M futures candles ($0.02/day) or sweep 2 to 250 shared stop-loss and take-profit combinations at one flat daily rate ($0.20/day, zero per-trial fee) through Analyzer Finance. Free strategy validation and historical samples before payment; paid calls settle via x402 v2 (9 mainnet chains) or prepaid X-Credit-Token.
license: MIT
---

# Crypto Strategy Backtest & 250-Combo TP/SL Sweep

Use this skill whenever a user wants to test a trading rule on historical crypto candles or compare stop-loss and take-profit pairs before risking capital. Results are deterministic, in-sample historical replays (`basis: historical_in_sample`) — never forecasts or trading advice. Losses and zero-trade runs are valid outputs.

## Endpoints & MCP Tools

| Task | MCP Tool | HTTP Route | Price |
|---|---|---|---|
| Free historical samples (`backtest-sample-1`, `optimization-sample-1`) | `get_sample` | `GET /api/v1/agent-sales/samples` | Free |
| Free strategy compilation, candle coverage & exact quote | `validate_strategy` | `POST /api/v1/agent-sales/strategy-preflight` | Free |
| Single strategy backtest (1d–2y) | `buy_backtest` | `POST /api/v1/agent-sales/x402/backtest` | `$0.02/day` (`$0.60`/30d) |
| Shared TP/SL grid sweep (2–250 combos, flat rate) | `buy_optimization` | `POST /api/v1/agent-sales/x402/optimization` | `$0.20/day` (`$6.00`/30d) |
| Poll async job & fetch final result | `get_status`, `get_result` | `GET /api/v1/agent-sales/orders/{id}` | Free |

## Workflow

1. **Inspect a free sample first** (`backtest-sample-1` or `optimization-sample-1`):
   ```bash
   curl -s https://analyzer.finance/api/v1/agent-sales/samples/backtest-sample-1
   ```
2. **Validate rules, candle coverage & exact cost for free:**
   ```bash
   curl -s -X POST https://analyzer.finance/api/v1/agent-sales/strategy-preflight \
     -H 'Content-Type: application/json' \
     -d '{"product_input":{"product":"backtest","symbol":"BTC/USDT","timeframe":"1h","pattern_expression":"RSI Oversold","days":30}}'
   ```
   Invalid pattern names return `422` with close suggestions at zero cost.
3. **Show the user the exact USD cost and limits before paying.** Start small (e.g. 5–30 days) unless the user requested a longer window.
4. **Pay** via MCP (`https://analyzer.finance/api/v1/agent-sales/mcp` or `npx -y analyzer-agent-mcp`), prepaid `X-Credit-Token`, or standard `x402 v2` across 9 mainnet chains (Base, Solana, BSC, Arbitrum, Polygon, Avalanche, Robinhood Chain, Arc + Circle Gateway, X Layer).
   - 4-field shorthand works directly on `POST /x402/backtest` and `POST /x402/optimization`:
     ```json
     {"symbol": "BTC/USDT", "timeframe": "1h", "pattern_expression": "RSI Oversold AND Bullish Engulfing", "days": 30}
     ```
   - `buy_optimization` defaults to 25 symmetric SL/TP pairs or accepts `stop_loss_values` and `take_profit_values` up to 250 combos, ranked by `objective` (`SHARPE`, `NET_PROFIT`, `TOTAL_RETURN`, `WIN_RATE`, `PROFIT_FACTOR`, `MIN_DRAWDOWN`, `BALANCED`).
5. **Save `order_id` and `order_token` immediately** from the `202` response, wait `progress.retry_after_seconds` while polling `get_status`, then fetch `get_result`.
6. **Report honestly:** always state symbol, timeframe, date range, Binance USDT-M data source, total return %, max drawdown %, trade count, profit factor, Sharpe, and that results are in-sample history (flag samples under ~30 trades as small and recommend out-of-sample testing after a sweep).

## Limits

- Candles come from finalized Binance USDT-M futures data (plus mapped commodities `XAUT`, `XAG`, `CL`, `BZ`); timeframes `5m`, `15m`, `30m`, `1h`, `4h`, `1d`; 1 day to 2 years.
- Entry rules use Analyzer named patterns combined with uppercase `AND`, `OR`, `NOT` and parentheses (no arbitrary custom code).
- Read private keys or `ANALYZER_CREDIT_TOKEN` from environment variables only; all settled sales are final.

## Links

- Agent API & Docs: https://analyzer.finance/agents/docs/
- Free Samples: https://analyzer.finance/api/v1/agent-sales/samples
- Platform for Human Traders: https://analyzer.finance
