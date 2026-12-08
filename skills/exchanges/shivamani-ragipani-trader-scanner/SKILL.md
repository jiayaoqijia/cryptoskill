---
name: trader-scanner
description: Crypto scanner for Binance USDT pairs: liquidity-filtered breakouts, EMA alignment, volume expansion, ranked watchlist with trigger levels.
---

# trader-scanner

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
Start of a trading day, or at a 4h/1d close, to build a watchlist instead of flipping charts.

## Run
```bash
python3 skills/trader-scanner/scan.py [--interval 4h] [--min-quote-volume 10000000] [--candidates 25] [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Liquidity first: minimum 24h quote volume (default 10M USDT). Thin pairs are where stops go to die.
- Stablecoin pairs and leveraged tokens (UP/DOWN/BULL/BEAR) are excluded automatically.
- Pairs with huge volume but very few trades are flagged as possible wash trading. Falling knives (24h <= -8%) are penalised -2 so trailing EMA alignment doesn't top the list; distance-to-trigger is shown and used in ranking.
- Every watchlist row carries an exact trigger (a candle CLOSE above/below a level) and an invalidation.
- A scan is a list to analyse, not a list to buy. Hand candidates to trader-analyst, then trader-entry.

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
