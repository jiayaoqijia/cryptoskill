---
name: market-map
description: >-
  Shows where money moved in the last day across stock tokens and crypto: the most traded assets, each one's share of
  every dollar traded and its price change. Two views: Chord's own trade tape on the chains it indexes, with buy or sell
  pressure per token, and for crypto also the whole market (CoinMarketCap's 200 busiest coins), marking which coins Chord
  can trade. Use when the user asks where money went today, which stock tokens or coins lead, what the market is rotating
  into, or for a heatmap. Not for the whole US stock market or its sectors, one token's safety, a wallet, news or price
  predictions. Read only; never signs or moves funds.
license: MIT
compatibility: Needs python3 and HTTPS to api.getchord.xyz. Set CHORD_API_KEY (free at chordsi.xyz/me).
metadata:
  author: Chord (getchord.xyz)
  homepage: https://chordsi.xyz/s/market-map
  version: "1.1.0"
---

# Market Map

Where the dollars went today, asset by asset. The Chord view covers the trades Chord indexed in the last 24 hours:
stock tokens on Robinhood Chain, and coins on Robinhood Chain, Arc, Monad, Solana, Base, BNB Chain, Ethereum, Arbitrum
and Avalanche. The world view is crypto only: the 200 coins with the most volume on CoinMarketCap (stablecoins and
wrapped copies left out). Stocks have the Chord view alone; there is no map of the whole US stock market. Maps are
rebuilt every few minutes.

## Run it

```bash
python3 scripts/market_map.py [MARKET] [--view world|chord|both] [--limit N]
```

- `MARKET`: `stocks`, `crypto` or `all` (default `all`).
- `--view`, for crypto: `world` (default) is the whole market; `chord` is Chord's own tape with buy share and signals;
  `both` is the two. Stocks always read the Chord view.
- `--limit`: assets listed per map, default 12, max 40.

Example: `python3 scripts/market_map.py stocks`

## Read the answer

`maps` holds one entry per market and view.

- `totalUsd`: dollars traded in the market (world) or on Chord's chains (chord). `up` / `down`: how many assets rose or fell.
- `top`: the most traded assets. `sharePct` is the asset's share of every dollar traded, in percent. `change24hPct` is
  in percent. World view only: `onChord` names the token Chord trades for the coin, or null.
- `rest`: everything past the listed assets, as one figure.
- Chord view only: `buySharePct` is the share of the dollars that were buys, in percent (null where the chain does not
  split them, as on Monad). `signals` lists tokens where one side led clearly: `lead` is `buyers` or `sellers`.
- `asOf`: when the map was built, UTC.

## How to answer the user

1. Lead with where the money went: the two or three assets with the largest share, with their share and price change,
   for example "NVDA took 22% of the dollars in stock tokens, up 2.7%".
2. Give dollar figures with units ($36.5B, $44M) and say the time they are from (`asOf`, UTC).
3. Stock figures are trades of stock tokens on Robinhood Chain, not of shares on an exchange: say so. Say "on Chord" only
   for the Chord view, and say which chains it covers. Never mix its totals with the world view's.
4. Describe; do not advise. No buy or sell calls and no price targets.

## Cost

One call per map: the default (`all`) is 2 calls, `crypto --view both` is 2, `stocks` is 1. 300 calls a
month are free; then $0.006 a call from your ChordSI credit. If the script exits with code 4, show the person the
message: their credit is empty or a limit was reached, and chordsi.xyz/me is where they top up.
