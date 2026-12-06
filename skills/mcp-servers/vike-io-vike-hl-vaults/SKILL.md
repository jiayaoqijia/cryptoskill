---
name: vike-hl-vaults
description: Which Hyperliquid vaults make money, how deep are their drawdowns, and who has money in them? Returns over 7 days to all time, leaders, depositors and where vault money is flowing - every vault ranked by TVL, APR, PnL, return or net flow, platform vault totals, deposits and withdrawals across vaults (optionally only by top-PnL wallets), one vault's profile, depositors, own ledger and daily equity and share-price series, HLP included, and the vaults one wallet put money in. Use when the user asks "best Hyperliquid vaults" / "is HLP making money" / "which vaults are smart wallets depositing into" / "who are the depositors of vault 0x..." / "what was this vault's drawdown" / "is money leaving Hyperliquid vaults" / "which vaults is 0x... in".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-vaults

Two commands: `hl vaults` (all vaults: `list`, `stats`, `flows`) and `hl vault <address>` (one vault: `profile`, `depositors`, `flows`, `series`). HLP is `0xdfc24b077bc1425ad1dea75bcb6f8158e10df303`; a family (HLP and its sub-vaults) is one row.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_vaults` tool (`view` `list`, `stats`, `flows`) and the `hl_vault` tool (`vault` plus `view` `profile`, `depositors`, `flows`, `series`), parameters named as the CLI flags in snake case.
2. **CLI:**
   ```bash
   vike-data hl vaults --view list --sort pnl --window 30d --min-tvl 1000000 --limit 10 --json   # vaults of $1M+ by 30-day PnL
   vike-data hl vaults --view list --q hyperliquidity --json        # find a vault by part of its name, or 0x address prefix
   vike-data hl vaults --view stats --window 30d --json             # platform TVL, deposits, withdrawals, net flow, vaults per month
   vike-data hl vaults --view flows --min-usd 100000 --json         # deposits/withdrawals of $100k+ across vaults, last 7 days
   vike-data hl vaults --view flows --smart-only true --json        # only depositors in the top 1,000 by all-time PnL
   V=0xb1505ad1a4c7755e0eb236aa2f4327bfc3474768
   vike-data hl vault $V --json                                     # profile: TVL, APR, leverage, shares, all five windows
   vike-data hl vault $V --view depositors --limit 20 --json        # current depositors, largest share first
   vike-data hl vault $V --view series --bucket 1d --start 2026-11-01 --json   # equity, share price, net flow, PnL per day
   vike-data hl vault $V --view flows --type withdraw --json        # its own ledger rows
   vike-data hl wallet 0x... --view vaults --json                   # the vaults one wallet put money in, from its ledger
   ```
3. **curl:** send `X-API-KEY: $TOKEN` (the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json`; `vike-core` says how to get an anonymous token).
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/vaults?sort=pnl&window=30d&min_tvl=1000000&limit=10" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/vaults/$V/series?bucket=1d&start=2026-11-01" -H "X-API-KEY: $TOKEN"
   ```
   Also `/vaults/stats`, `/vaults/flows`, `/vaults/{vault}`, `/vaults/{vault}/depositors`, `/vaults/{vault}/flows`.

## Example questions

| Ask | Run |
|---|---|
| "Best Hyperliquid vaults this month" | `hl vaults --view list --sort pnl --window 30d --min-tvl 1000000` (and `--sort return`) |
| "Is HLP making money?" | `hl vault 0xdfc24b077bc1425ad1dea75bcb6f8158e10df303` (its `windows`) |
| "Which vaults are smart wallets putting money into?" | `hl vaults --view flows --smart-only true --type deposit` |
| "Drawdown of vault 0x... since November" | `hl vault 0x... --view series --bucket 1d --start 2026-11-01` |
| "Who has money in vault 0x...?" | `hl vault 0x... --view depositors` |
| "Which vaults is wallet 0x... in?" | `hl wallet 0x... --view vaults`, then `hl vault <vault> --view depositors` for its share now |

## Reading

- **`list`** (`vaults`): `vault`, `name`, `leader`, `created_at`, `is_closed`, `allow_deposits`, `leader_commission` (a fraction: 0.1 = 10 %), `lockup_seconds`, `tvl_usd`, `apr_pct`, the window's `pnl_usd`, `return_pct`, `net_flow_usd`, `volume_usd`, `fills`, `coverage`, `start`, `partial`, plus `leverage` (gross notional / equity), `leader_share_pct`, `top5_share_pct`, `child_vaults`. `--sort` `tvl` (default), `apr`, `pnl`, `return`, `net_flow`, `volume`, `age`, `leverage`, `top5_share`; `--status open|closed|all`, `--deposits any|open|closed`, `--window 7d|30d|90d|365d|all`.
- **`apr_pct` is the 30-day share-price return compounded to a year**, so one good month gives a huge figure: on 2026-12-02 a vault with a 30-day return of 30.4 % showed `apr_pct` 2,420 while its all-time return was -22.7 %. Quote the window returns, not APR alone.
- **`return_pct` is the share-price (time-weighted) return**: deposits and withdrawals do not move it; `pnl_usd` is dollars. Both are `null` below 95 % `coverage` (days we could measure), and a `partial` window is shorter than asked (the vault is younger, `start` says from when).
- **`profile`** (`vault`): `name`, `description`, `leader`, `leader_commission`, `lockup_seconds`, `tvl_usd`, `apr_pct`, `leverage`, `leader_share_pct`, `top5_share_pct`, `active_depositors`, `parent`, `relationship`, `child_vaults`, `as_of` and `windows` keyed `7d`, `30d`, `90d`, `365d`, `all`, each with `start`, `end`, `partial`, `pnl_usd`, `return_pct`, `net_flow_usd`, `volume_usd`, `fills`, `coverage`.
- **`depositors`**: `equity_usd` and `as_of` for the vault, then per depositor `share_pct`, `equity_usd`, `pnl_usd` (on its current position), `all_time_pnl_usd` (since its first deposit), `entered_at`, `lockup_until`, `pnl_rank` (its rank on the all-time PnL board; `null` = not ranked). `--sort share|pnl|all_time_pnl|entered`, `--smart-only true`, `--min-equity-usd`.
- **`series`**: `points` oldest first, `ts`, `equity_usd`, `nav` (the chained share price, 1 at the first point), `net_flow_usd`, `pnl_usd`; `--bucket 1h|1d`. **Drawdown comes from `nav`, not equity** (equity moves with deposits): the largest fall of `nav` from its running peak. A parent vault's series is its whole family.
- **`stats`**: `tvl_usd`, `user_vault_tvl_usd`, `vaults`, `open_vaults`, `deposits_usd`, `withdrawals_usd`, `net_flow_usd`, `hlp_net_flow_usd`, `new_vaults_by_month`.
- **`flows`** (all vaults, default the last 7 days, `--min-usd` default 10000): `flows` of `ts`, `vault`, `vault_name`, `depositor`, `event_type` (`vaultDeposit`, `vaultWithdraw`, ...), `direction` (`in` | `out`), `amount_usd`, `fee_usd`, `pnl_rank`, `hash`. `--type all|deposit|withdraw|distribution|commission`. One vault's `flows` takes `--type` and `--window` (default 30d).
- **One wallet's vaults** (`hl wallet <address> --view vaults`, MCP `hl_wallet` view `vaults`): per vault it touched, largest deposit first, `vault`, `deposited_usd` (the creation deposit included), `withdrawn_usd` (withdrawals and distributions), `commission_usd` (leader commission), `last_event`, `last_ts`. These are ledger sums, not its equity in the vault now.
- Windows end on the newest recorded day. Money is USD, `*_pct` are percents.
- `--limit`: list 50 (max 500), flows and depositors 100 (max 1000), series 500 (max 5000); page with `--cursor <nextCursor>`.

## Errors

- "... does not take [...]": the flag belongs to another view (`--min-tvl` is `list` only, `--bucket` is `series` only).
- `--q` takes 2 to 64 characters.
- A vault address we do not hold is an error, not an empty profile: check it with `hl vaults --view list --q 0x<prefix>`.
- Exit code 3 or HTTP 429: the day's request limit; show the message, do not retry.

## Anti-patterns

- Don't rank vaults by `apr_pct`: sort by `pnl` or `return` over 30d or 90d with a `--min-tvl` floor.
- Don't call a vault safe from a smooth equity line: read `nav` drawdown, `leverage` and `top5_share_pct` (a few depositors can leave at once).

## See also

- `vike-hl-trader-profile`: a vault's own positions, fills and trades (`hl wallet <vault address>`)
- `vike-hl-money-flows`: vault deposits and withdrawals among every other ledger event
- `vike-hl-top-traders`: the leaderboard behind `pnl_rank`
