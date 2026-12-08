---
name: trader-entry
description: Entry signals with closes-only discipline, funding-crowding veto and a pre-trade checklist.
---

# trader-entry

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
When a watchlist trigger is near. Decides ARMED vs NO TRADE.

## Run
```bash
python3 skills/trader-entry/entry.py BTCUSDT --direction long [--interval 1h] [--trigger LEVEL] [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Trigger = candle CLOSE confirming the setup, never a wick.
- Funding veto: don't long into euphoric funding (+0.05%/8h) at highs; don't short into deeply negative funding at lows.
- A trigger firing deep inside a flush candle (>2% past the level) is a trap, not an entry.
- Checklist: 4h trend, trigger close, not a flush trap, volume expansion, funding, RSI not extreme.
- Still confirm separately: logical stop, R:R >= 1.5 (trader-risk), no CPI/FOMC print (trader-news).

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
