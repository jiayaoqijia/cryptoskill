---
name: trader-risk
description: Position sizing: quantity = risk budget / stop distance. 1% default risk, 1.5R gate, liquidation-distance check, exchangeInfo precision.
---

# trader-risk

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
After entry/exit levels exist, before sizing any order.

## Run
```bash
python3 skills/trader-risk/risk.py --account 1000 --entry 100 --stop 95 --target 110 --symbol BTCUSDT [--leverage 3] [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Risk is defined by the stop, never by leverage. Leverage only sets margin and liquidation.
- Default 1% risk per trade; above 2% is refused without an explicit --allow-high-risk override.
- R:R below 1.5R is refused. Skip the trade.
- Futures: liquidation must sit far beyond the stop (>=50% buffer) or the plan is refused. Default leverage guidance 2x-5x.
- Tick size, step size and minNotional are read from exchangeInfo — never hardcoded. Below minNotional = Binance rejects; on small accounts the honest answer is usually skip.
- Daily/weekly/monthly loss caps live in trader-budget and are stop-trading rules.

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
