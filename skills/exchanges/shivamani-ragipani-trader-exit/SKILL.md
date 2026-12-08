---
name: trader-exit
description: Exit planning before entry: TP1/TP2, breakeven move, trailing stop, time exit, invalidation.
---

# trader-exit

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
Before any order. If exits aren't planned, there is no trade.

## Run
```bash
python3 skills/trader-exit/exit.py --entry 100 --stop 95 [--direction long] [--atr 2] [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- TP1 at 1.5R: close 50%, move stop to breakeven. TP2 at 2.5R or trail the rest.
- Trailing only on candle closes, behind swing points or 2x ATR.
- Time exit: setup expired if nothing happens within N candles.
- Invalidation is a close through the stop. Never widen a stop, never average down.
- Futures: count funding settlements (00:00/08:00/16:00 UTC) in the R.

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
