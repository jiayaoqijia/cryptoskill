---
name: trader-broker
description: Binance API integration: HMAC-signed requests, testnet by default, mainnet only behind typed CONFIRM, spot orderList OCO and futures reduce-only algoOrder SL/TP (Algo Service, triggerPrice — conditional orders left /fapi/v1/order in Dec 2025, error -4120).
---

# trader-broker

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
Only after scanner/analyst/entry/exit/risk/budget all pass. Paper/testnet first, always.

## Run
```bash
python3 skills/trader-broker/broker.py ping | account | order --symbol BTCUSDT --side BUY --quantity 0.001 [--price P] [--confirm CONFIRM]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Default environment is Spot Testnet. Mainnet needs BINANCE_ENV=mainnet AND --confirm CONFIRM per order, full order shown first.
- Keys from environment variables only (.env is gitignored). Read-only key first, trading second.
- WITHDRAWAL permission must never be requested, enabled or used. No withdrawal code exists in this repo.
- Quantity/price are rounded to step/tick size from exchangeInfo; minNotional checked before sending.
- Rate limits: backoff on 429, full stop on 418. HTTP 451 = geo-restriction; public data uses data-api.binance.vision.
- Futures: isolated margin default, leverage set explicitly, reduce-only/closePosition SL/TP, check one-way vs hedge position mode on your account.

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
