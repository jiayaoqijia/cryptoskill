---
name: fere-momentum-buys
description: Use when the user wants to find trending or hot tokens on a chain, filter them by volume or liquidity, or buy a fixed dollar amount of the top few, for example "buy $50 of the top 2 trending coins on Base with over $10M volume".
---

# Trending tokens and momentum buys

`fere_trending_tokens` ranks tokens by recent trading activity. It needs Agent Builder access (see `fere-getting-started`). Every buy follows `fere-trade-safely`.

## Find

Call `fere_trending_tokens` with:

- `chain`: a chain name such as `base`, `solana`, `ethereum` or `arbitrum`. Omit it to search all chains.
- `min_volume_24h_usd` and `min_liquidity_usd` for the user's floor ("over $10M volume" is `min_volume_24h_usd: 10000000`)
- `score_interval`: the trending window, `5m` to `24h` (default `24h`). Use `1h` or `4h` for "right now"
- `limit`: how many rows to return

Each row has `symbol`, `name`, `chain`, `contract_address`, `price_usd`, `volume_24h_usd`, `liquidity_usd`, `fdv_usd`, `price_change_1h_pct` and `price_change_24h_pct`. Rows come ranked, best first. Fere already drops likely scams and thin tokens, but that is a filter, not a guarantee.

Show the user a short table of the top rows before buying anything: symbol, contract address, price, 24h volume, liquidity and 24h change.

## Buy

For "buy $X of the top N":

1. **Pick the top N rows** that pass the user's filters. If fewer than N pass, say so and offer only those.
2. **Choose what to pay with.** Prefer USDC on the same chain. Check `fere_holdings` for N × $X plus a little room for fees. Without enough, say what's missing.
3. **Convert dollars to an amount.** USDC has 6 decimals, so $50 is `"50000000"`. For another token, use its `decimals` from `fere_holdings` and its USD price.
4. **Confirm once.** List every buy: symbol, contract address, chain and dollar amount, plus any take-profit or stop-loss. One yes can cover the whole list. The confirmation must name every buy.
5. **Swap one at a time.** For each buy, call `fere_swap` with:
   - `chain_id_in` and `chain_id_out` both the chain's id
   - `token_in` the USDC address, `token_out` the row's `contract_address`
   - `amount`
   - `slippage_bps` 300, or 500 when liquidity is under about $1M
   - a new `idempotency_key` per buy

   Wait for each result before the next swap.
6. **Report each fill** with its explorer link, and anything still pending.

USDC addresses:

| Chain | USDC |
|---|---|
| Base (8453) | `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` |
| Ethereum (1) | `0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48` |
| Arbitrum (42161) | `0xaf88d065e77c8cC2239327C5EDb3A432268e5831` |
| Polygon (137) | `0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359` |
| Solana (7565164) | `EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v` |

## Exits

Offer a take-profit and stop-loss on each buy. Trending tokens move fast in both directions. Pass them inline on `fere_swap`:

```json
"take_profit": {"price_percentage": 1.0, "sell_percentage": 0.5},
"stop_loss":   {"price_percentage": 0.3, "sell_percentage": 1.0}
```

`price_percentage` is a fraction of Fere's price when the order is placed: 1.0 is +100%, 0.3 is −30%. `sell_percentage` is the share of the position to sell. They only attach to the swap that carries them. To protect a token the user already holds, use `fere_limit_order` instead.

Open exits show up as `outstanding_orders` on that token's row in `fere_holdings`.
