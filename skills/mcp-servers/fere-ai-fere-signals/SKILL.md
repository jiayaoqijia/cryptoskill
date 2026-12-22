---
name: fere-signals
description: Use when the user asks for RSI, MACD, moving averages, Bollinger Bands, ATR, ADX, support and resistance, or whether a token looks overbought, oversold or due for a pullback, or wants an indicator check before deciding on a trade.
---

# Technical signals with Fere

`fere_technical_analysis` calculates indicators from recent candles. It needs Agent Builder access (see `fere-getting-started`).

## Calling it

- **Native coins (BTC, ETH, SOL):** pass `token_name`.
- **Any other token:** pass `contract_address`, the token's address, not a pool's.
- **`interval`:** `15m`, `1hr`, `4hr` (the default) or `1day`. Match it to the user's horizon: `15m` or `1hr` for an intraday trade, `4hr` or `1day` for a swing.
- **`indicators`:** omit it to get all of them. They are RSI, MACD, EMAs, Bollinger Band width, ATR, ADX, stochastics, OBV, VWAP, and support and resistance levels.

## Reading the numbers

State the values and the conventional reading, not a prediction.

| Indicator | Usual reading |
|---|---|
| RSI | Above 70 overbought, below 30 oversold. Turning down from above 70 is a common sign of a pullback. |
| MACD | MACD crossing below its signal line is bearish momentum; crossing above is bullish. A shrinking histogram means momentum is fading. |
| EMAs | Price below a falling EMA is a downtrend. Short EMAs crossing below long ones confirm it. |
| ADX | Above 25 is a strong trend, either way. Below 20 is a range, where RSI extremes matter more. |
| Bollinger Band width | Narrow bands mean low volatility, which often comes before a large move. |
| ATR | The typical move per candle. Use it to set a stop-loss outside normal noise. |
| Support and resistance | Levels where price has turned before. They make natural take-profit and stop-loss levels. |

Several indicators agreeing is a stronger signal than one.

## Signal, then trade

When the user sets a condition, such as "if ETH shows signs of a correction, open a 2x short":

1. Name the condition you will test. For example: 4h RSI above 70 and turning down, or MACD crossing below its signal line.
2. Show the values and say plainly whether the condition is met.
3. If it is met, hand off to the trading skill (`fere-perps` for a short, `fere-momentum-buys` or a plain `fere_swap` for a buy). The trade still needs the user's yes under `fere-trade-safely`.
4. If it isn't met, say so and place nothing.

Indicators describe the past. Say so when the user asks for certainty.
