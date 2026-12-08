---
name: trader-analyst
description: Multi-timeframe technical analysis on Binance klines: EMA 20/50/200, RSI, MACD, ATR, VWAP, market structure, bias with numbers.
---

# trader-analyst

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
After scanning, before planning any entry. 4h = trend, 1h = setup, 15m = timing.

## Run
```bash
python3 skills/trader-analyst/analyst.py BTCUSDT [--futures] [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Closed candles only — the still-forming candle is dropped.
- Bias is long-only / short-only / neutral from 4h+1h EMA alignment. Disagreement = neutral = wait.
- ATR sizes stops (trader-risk); structure gives logical stop/target levels (trader-exit).
- RSI extremes are context, not signals. Overbought in an uptrend can stay overbought.

## Workflow position
scanner -> analyst -> entry -> exit -> risk -> budget -> broker, with news,
alerts, timemachine and whale as context/verification. A failure at any gate
means no trade.

## Example output
Real, dated sample runs live in `../../examples/` (captured from live Binance
public data, never invented). Re-run the command above for current numbers —
markets move, examples age.

## Edge cases
- Stablecoin depeg, exchange downtime/maintenance, websocket disconnects,
  symbol delisting, new-listing volatility, funding spikes and flash wicks
  that hunt stops are all reasons to stand aside, not to improvise.
- HTTP 429: back off. HTTP 418: stop completely (IP ban). HTTP 451:
  geo-restricted (public futures data then falls back to www.binance.com paths); Binance.US is a separate exchange with different pairs/keys.
- If an endpoint needs a key or is geo-blocked, say so and use the
  public-data fallback. Never pretend a call ran.
