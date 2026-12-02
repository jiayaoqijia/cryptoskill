---
name: vike-hl-hype-holders
description: Who holds the most HYPE? Wallets ranked by spot HYPE plus staked HYPE on Hyperliquid, each amount in coins and in USD at the current HYPE price, with the wallet's perp account value and PnL cohort. Use when the user asks "biggest HYPE holders" / "who holds the most staked HYPE" / "HYPE whale wallets" / "is 0x... a big HYPE holder" / "how concentrated is HYPE".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-hype-holders

One ranked list, largest first: spot HYPE plus staked HYPE per wallet. A snapshot of now; there is no history.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_hype_holders` tool with the optional `order`, `limit`, `cursor`.
2. **CLI:**
   ```bash
   vike-data hl hype-holders --limit 50 --json                        # the top 50
   vike-data hl hype-holders --limit 500 --cursor <nextCursor> --json # the next page
   ```
3. **curl:** send `X-API-KEY: $TOKEN` (the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json`; `vike-core` says how to get an anonymous token).
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/hype/holders?limit=50" -H "X-API-KEY: $TOKEN"
   ```

## Example questions

| Ask | Run |
|---|---|
| "Top HYPE holders" | `hl hype-holders --limit 50` |
| "Who stakes the most HYPE?" | the same, sorted by `staked_amount` yourself |
| "Is 0x... a big HYPE holder?" | page through `hl hype-holders --limit 500` and look for it; not found in the pages read = not among them |
| "Do the biggest holders also trade perps?" | `account_value` and `pnl_cohort` on each row |

## Reading

Envelope: `hype_price_usd` (the one price every row is valued at), `label_basis` (`current`), `nextCursor`. Each row: `rank`, `wallet`, `spot_amount`, `spot_amount_usd`, `staked_amount`, `staked_amount_usd`, `total_amount`, `total_amount_usd`, `account_value` (the wallet's perp account in USD; `null` = no perp account on record, not 0), `size_cohort`, `pnl_cohort` (resolved now; `unknown` for a wallet that never traded perps).

- **The top rows are protocol and team addresses, not traders**: on 2026-12-02 rank 1 held 238.4M HYPE, almost all staked, and `0x2222222222222222222222222222222222222222` (HyperCore's HYPE system address, the bridge to HyperEVM) was rank 3. Run `vike-data search <address>` before calling one a whale.
- **Balances are last-known**: each wallet carries its latest poll, so a stale balance can sit beside a fresh label.
- The ranking is by `total_amount` (spot + staked). Sort by `staked_amount` yourself for stakers.
- `--limit` up to 500 (default 100); page with `--cursor <nextCursor>`; `--order asc` lists the smallest first.

## Errors

- "limit must be at most 500 ... (page with `cursor`)": page instead.
- Exit code 3 or HTTP 429: the day's request limit; show the message, do not retry.

## See also

- `vike-hl-trader-profile`: what a big holder does on the perp side (`hl wallet <address>`)
- `vike-hl-money-flows`: a holder's transfers and withdrawals (`hl ledger --wallet <address>`)
- `vike-wallet-balances`: a wallet's HyperEVM token balances (`vike-data wallet balances <address> --chains hyperevm`)
- `vike-candles`: the HYPE price (`vike-data candles hl HYPE`)
