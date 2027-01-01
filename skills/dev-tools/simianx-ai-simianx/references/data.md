# Market data and Pulse

Crypto exchange data is sold; US stock quotes and candles are not exposed (they appear inside analyses only).

| Call | Points | Notes |
|---|---|---|
| `GET /v1/instruments/search?q=sol&asset=all&limit=20` | 0 (heavy limit) | stocks and coins, best match first; each item has `asset`, `symbol` (pass it to start an autopilot or a live run on the default instrument: the USDT perpetual for a coin, the ticker for a stock) and `start_with` (this exact pair / ticker); a broker's name (`ADAUSDm`) is searched by its code; an empty result that reads as forex, an index, a commodity or an A-share carries `not_covered` |
| `GET /v1/market/status` | 0 | US equity session window: `status` (pre_market, regular, post_market, overnight, closed, holiday), `is_open`, `is_regular`, `is_early_close`, `next_transition_et`, `next_status`. `overnight` (21:00-04:00 ET into a trading day) is shown for information: `is_open` stays false, and stock agents and autopilots wait for the pre-market open |
| `GET /v1/quotes?symbols=BTC,ETH,SOL` | 0.1 (≤ 20 symbols), 0.5 (≤ 120) | crypto only; `missing[]` lists symbols without a quote |
| `GET /v1/market/{symbol}/candles?timeframe=1H&limit=200&before=<ms>` | 0.2 | `columns` names the array positions; `before` pages back |
| `GET /v1/market/{symbol}/indicators?timeframe=1H` | 0.3 (0 when 202 pending) | SMA/EMA/RSI/MACD/ATR… snapshot |

Candles and indicators are crypto only: a stock ticker (or `asset=stock`) answers 400 `market_crypto_only`, with `data.use` naming what works for a stock (`POST /v1/analysis/quick`, `POST /v1/live/sessions`).
| `GET /v1/pulse/events?asset=crypto&min_severity=2&symbol=BTC&since=<iso>` | 0.3 (0.05 when `since` finds nothing) | price, level, indicator, volume and news events with an AI summary; delayed 15 min on delayed plans |
| `GET /v1/pulse/summary` | 0.2 | 24h counts, highlights, breadth |

`symbol` for crypto accepts `BTC`, `BTC-USDT`, `BTC-USDT-SWAP`, `BTCUSDT`; the perpetual on the first exchange that lists it is used.
