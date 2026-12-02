---
name: vike-hl-money-flows
description: Who moved big money into, out of or around Hyperliquid? The largest deposits and withdrawals, transfers between wallets, USDC moved to HyperEVM, vault deposits and withdrawals, across all wallets over the last 24 hours (up to 31 days at a time) with a USD floor, or one wallet's whole ledger. Use when the user asks "who deposited the most on Hyperliquid today" / "any big withdrawals from Hyperliquid" / "is money leaving Hyperliquid" / "where did this whale send its USDC" / "deposits over $1M this week".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-money-flows

`hl ledger` is the cross-wallet feed of Hyperliquid ledger events (everything that moves money other than trading), newest first, each with its wallet and a USD amount.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_ledger` tool with the optional `wallet`, `event_type`, `min_usd`, `start`, `end`, `order`, `limit`, `cursor`.
2. **CLI:**
   ```bash
   vike-data hl ledger --min-usd 1000000 --limit 100 --json                       # every event of $1M+ in the last 24 h
   vike-data hl ledger --event-type withdraw --min-usd 1000000 --json             # big withdrawals off Hyperliquid
   vike-data hl ledger --event-type deposit --min-usd 1000000 --json              # big deposits
   vike-data hl ledger --wallet 0x024294c53a69c1e6b39810b3fac87385752fffa1 --json # one wallet, all time
   vike-data hl ledger --event-type deposit --min-usd 1000000 --start 2026-11-01T00:00:00Z --end 2026-12-01T00:00:00Z --json   # a month
   ```
3. **curl:** send `X-API-KEY: $TOKEN` (the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json`; `vike-core` says how to get an anonymous token).
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/ledger?event_type=withdraw&min_usd=1000000" -H "X-API-KEY: $TOKEN"
   ```

## Example questions

| Ask | Run |
|---|---|
| "Biggest deposits to Hyperliquid today" | `hl ledger --event-type deposit --min-usd 1000000` |
| "Is money leaving Hyperliquid this week?" | `deposit` and `withdraw` over `--start` 7 days ago, each with `--min-usd`, compared |
| "Where did 0x... move its money?" | `hl ledger --wallet 0x...` |
| "Any $1M+ moves at all in the last day?" | `hl ledger --min-usd 1000000` |

## Reading

Each row: `ts`, `wallet`, `event_type`, `amount_usd`, `fee`, `token`, `counterparty`, `hash`.

- **Event types**: `deposit` and `withdraw` are money entering or leaving Hyperliquid. `send`, `spotTransfer`, `internalTransfer` and `subAccountTransfer` move it between Hyperliquid wallets, `accountClassTransfer` between one wallet's own perp and spot accounts (not a flow at all), `vaultDeposit`, `vaultWithdraw`, `vaultCreate`, `vaultDistribution`, `vaultLeaderCommission` are vault events, plus `borrowLend` and `rewardsClaim`. An unknown type is refused.
- **Signs**: on `deposit` and `withdraw` `amount_usd` is positive either way: the type says the direction. On transfers it is signed from that row's wallet: negative = it left this wallet.
- **A transfer between two wallets is two rows** (one per wallet, the same `hash`, opposite signs): count it once.
- **`counterparty` `0x2000000000000000000000000000000000000000` is USDC's HyperCore system address**: a `send` or `spotTransfer` to it moves USDC to HyperEVM, not to a person. On 2026-12-02, 63 of the newest 100 rows of $1M+ were `spotTransfer`s and only 1 a `deposit`. For "money in and out" use `--event-type deposit` and `--event-type withdraw`.
- Always pass `--min-usd`: the default 0 returns mostly small transfers.
- Net flow = the sum of `deposit` minus the sum of `withdraw` over the same window. Don't net `send` rows: they are one-sided per wallet.

## Window and paging

- Without `--wallet` the window defaults to the 24 hours before `--end` (default now) and is at most 31 days; with `--wallet` there is no default and no cap.
- `--limit` up to 5000 (default 100). A page can hold fewer rows than `--limit` and still carry a cursor (duplicates are dropped after the read): page with `--cursor <nextCursor>` and the SAME filters until it is null.
- To follow the feed: `--order asc`, pass each `nextCursor` back, stop on an empty page.

## Errors

- "without wallet= the window is at most 31 days; page through it with start/end ...": split the span into 31-day `--start`/`--end` pieces.
- An unknown `--event-type` is refused (not answered with an empty list): use a type listed above.
- Exit code 3 or HTTP 429: the day's request limit; show the message, do not retry.

## Anti-patterns

- Don't report `spotTransfer` or `accountClassTransfer` volume as money entering Hyperliquid.
- Don't name a wallet "a whale" from one deposit: profile it first (`vike-hl-trader-profile`).

## See also

- `vike-hl-trader-profile`: one wallet's ledger beside its equity and PnL (`hl wallet-activity <a> --view ledger`, the same events)
- `vike-hl-vaults`: deposits and withdrawals across vaults, from the vault side
- `vike-stream`: ledger events as they happen, the `hl.ledger` channel of `vike-data stream hl`
- `vike-wallet-who-is`: who is behind an address on-chain
