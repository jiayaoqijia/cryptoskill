---
name: trader-news
description: Crypto market context: Fear & Greed, BTC dominance, funding extremes, macro-event and listing/delisting rules.
---

# trader-news

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
Start of day and before entries. Replaces earnings/sector rotation from the stock pack.

## Run
```bash
python3 skills/trader-news/news.py [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Stay out around CPI/FOMC prints: no new entries in the hour either side.
- Funding extremes = crowded positioning; combine with trader-entry's veto.
- BTC dominance rising while alts bleed = risk-off. Trade BTC or nothing.
- Delisting announcement on a held coin = exit plan now. New listings = volatility traps.
- Unavailable sources are reported as missing, never invented.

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
