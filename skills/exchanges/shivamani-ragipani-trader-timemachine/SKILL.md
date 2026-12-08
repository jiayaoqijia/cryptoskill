---
name: trader-timemachine
description: Backtester on real Binance history: paginated klines, no lookahead, fees + slippage, win rate / average R / expectancy / max drawdown.
---

# trader-timemachine

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
Before trusting any setup with money, and when changing a rule.

## Run
```bash
python3 skills/trader-timemachine/timemachine.py BTCUSDT [--interval 4h] [--candles 1000] [--strategy ema_pullback|breakout20] [--json]
```
Public data needs no API key. Spot data comes from `data-api.binance.vision`
(works where `api.binance.com` returns HTTP 451); futures data from
`fapi.binance.com`. Crypto trades 24/7 — candle closes (15m/1h/4h/1d) anchor
the workflow, and funding settles 00:00/08:00/16:00 UTC.

## Rules
- Signal on candle i's close, fill at candle i+1's open. No lookahead, ever. --direction long|short|both (short/both model futures; funding not modelled). Built-in strategies are teaching examples with no proven edge — see README limitations.
- Fees (default 0.1%/side spot taker) and slippage are modelled. A strategy ignoring fees is fiction.
- If stop and target share one candle, the stop is assumed to fill first (conservative).
- Small samples are labelled: n=1 proves nothing, n<30 is a hint. Don't tune parameters on n=1.
- Zero trades in a hostile market is the system working, not failing.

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
