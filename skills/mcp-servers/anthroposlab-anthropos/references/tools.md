# Tools

27 tools. `*` marks a required argument. Tools marked **ACT** can move funds: they run only under the Guard ([guard-and-safety.md](guard-and-safety.md)). Everything else is read-only.

Argument names are exactly as the server advertises them; ask the client for `tools/list` if a version differs.



## At a glance

![All 27 tools](../../../assets/tools.svg)

**22 tools only read. 5 can act** (`swap_execute`, `bridge_execute`, `send_hype`, `send_token`, `confirm_action`) and each of those passes the [Guard](guard-and-safety.md) first. Perps are read-only in this server.

| Tool | Mode | What it does |
|---|---|---|
| [`anthropos_status`](#anthropos_status) | read | What ANTHROPOS can do right now and what is still planned |
| [`policy_show`](#policy_show) | read | The active spending policy and the built-in list of contracts that transactions may call |
| [`wallet_info`](#wallet_info) | read | The local ANTHROPOS wallet: |
| [`market_overview`](#market_overview) | read | One-call picture of the Elysium market right now: |
| [`launch_feed`](#launch_feed) | read | Montra launches from the indexer with their stage |
| [`montra_token`](#montra_token) | read | Montra pool state for a token: |
| [`montra_recent_launches`](#montra_recent_launches) | read | Most recent token launches through the Montra factory on Elysium, with live pool state for each |
| [`token_movement`](#token_movement) | read | How a Montra token has moved: |
| [`elysium_movers`](#elysium_movers) | read | Top gainers and losers (24h) among the most traded Montra tokens |
| [`protocol_stats`](#protocol_stats) | read | Montra totals and daily series: |
| [`v4_hooks`](#v4_hooks) | read | Which Uniswap v4 hooks created pools on Elysium in the last N blocks (Initialize events of the… |
| [`token_info`](#token_info) | read | ERC-20 basics for a token on Elysium: |
| [`token_scan`](#token_scan) | read | Full read-only risk scan of an Elysium token: |
| [`token_deep_check`](#token_deep_check) | read | The full read before buying: |
| [`check_address`](#check_address) | read | Look at an address before sending anything to it: |
| [`hype_balance`](#hype_balance) | read | HYPE balance of an address on Elysium mainnet, and whether it is a contract |
| [`perp_markets`](#perp_markets) | read | Hyperliquid perpetual markets (read-only public data): |
| [`perp_market`](#perp_market) | read | One Hyperliquid perpetual market in depth (read-only): |
| [`perp_account`](#perp_account) | read | Any Hyperliquid account's perp positions (read-only, public data): |
| [`x402_check`](#x402_check) | read | Before paying for an HTTP API that answers 402 Payment Required (x402): |
| [`swap_quote`](#swap_quote) | read | Quote a swap on Elysium without sending anything |
| [`bridge_quote`](#bridge_quote) | read | Quote a withdrawal of HYPE from Elysium to HyperEVM (the same address on chain 999) through the native… |
| [`swap_execute`](#swap_execute-act) | **acts** | Swap tokens from the local wallet on a Montra pool |
| [`bridge_execute`](#bridge_execute-act) | **acts** | Withdraw HYPE from Elysium to the same address on HyperEVM through the native bridge |
| [`send_hype`](#send_hype-act) | **acts** | Send HYPE from the local wallet |
| [`send_token`](#send_token-act) | **acts** | Send USDC or WHYPE from the local wallet |
| [`confirm_action`](#confirm_action-act) | **acts** | Run an action that was prepared and then approved by a human with `anthropos-mcp approve <id>` |

## Orientation

### `anthropos_status`

What ANTHROPOS can do right now and what is still planned. Call this first if unsure.

- Arguments: none

### `policy_show`

The active spending policy and the built-in list of contracts that transactions may call.

- Arguments: none

### `wallet_info`

The local ANTHROPOS wallet: address, HYPE balance on Elysium, spending limits and how much of today's limit is used. Never reveals the key.

- Arguments: none
- Note: Never reveals the key. Without a wallet it returns setup instructions instead of an error.


## Market and launches (Montra)

### `market_overview`

One-call picture of the Elysium market right now: Montra totals (launches, 24h volume, fees, swaps) with the week against the week before, the biggest gainers and losers among the most traded Montra tokens, which Uniswap v4 hooks created pools in the last day, and the Hyperliquid perp markets with the most volume. Start here when asked "what is happening on Elysium".

- Arguments: days:integer

### `launch_feed`

Montra launches from the indexer with their stage. stage: pre-graduation (early), near-graduation, graduated. Montra has no bonding curve: every token trades in a Uniswap v4 pool from its first block, and graduation is a market-cap line after which the LP fee switches on; graduationProgressPct is the way to that line. Sort by trending, new, volume, mcap, holders, progress or graduated.

- Arguments: stage:string(pre-graduation|near-graduation|graduated), sort:string(trending|new|volume|mcap|holders|progress|graduated), limit:integer, min_volume_usd:number, search:string
- Note: Montra has no bonding curve. "Graduation" is a market-cap line after which the LP fee switches on.

### `montra_token`

Montra pool state for a token: pool key and hook, price in its quote asset, fees (total, floor, protocol, creator), anti-snipe window, graduation progress, who receives the fees.

- Arguments: address*:string

### `montra_recent_launches`

Most recent token launches through the Montra factory on Elysium, with live pool state for each.

- Arguments: blocks:integer, limit:integer

### `token_movement`

How a Montra token has moved: price change over 1h / 6h / 24h and the window, high, low and distance from the high, volatility, volume trend, buy versus sell pressure in the last 100 trades, plus the price series. Use token_scan for tokens that are not Montra launches.

- Arguments: address*:string, interval:string(1m|5m|15m|1h|4h|1d), candles:integer

### `elysium_movers`

Top gainers and losers (24h) among the most traded Montra tokens. Montra sends no 24h change, so it is worked out from hourly candles; tokens with less than min_volume_usd traded are left out.

- Arguments: universe:integer, n:integer, min_volume_usd:number
- Note: The 24h change is computed from hourly candles. A very young token can show a huge number because the window starts at launch.

### `protocol_stats`

Montra totals and daily series: launches, swaps, volume, fees and protocol fees per day (USD at each quote asset's price now), the window against the one before it, and the split by quote asset.

- Arguments: days:integer

### `v4_hooks`

Which Uniswap v4 hooks created pools on Elysium in the last N blocks (Initialize events of the PoolManager), with the venue name where it is known (Montra and Boxa are verified from their own configuration; others are labels or bare addresses) and how many pools had no hook at all.

- Arguments: blocks:integer, top:integer


## Token and address safety

### `token_info`

ERC-20 basics for a token on Elysium: name, symbol, decimals, supply, bytecode size, EIP-1167 clone detection, canonical-token check (WHYPE, USDC, KNTQ).

- Arguments: address*:string

### `token_scan`

Full read-only risk scan of an Elysium token: look-alike check against the canonical WHYPE/USDC/KNTQ/MONTRA, ownership, pause, Montra pool terms (fees, anti-snipe window, graduation, registry and factory links). For other tokens it counts their Uniswap v4 pools and names the hooks it can place (Montra and Boxa from their own sources; others only by address). Returns flags and an explicit list of what was NOT checked.

- Arguments: address*:string
- Note: Works for any Elysium token. The `flags` list and the list of unchecked items both belong in your answer.

### `token_deep_check`

The full read before buying: the chain scan (look-alikes, tax and fee terms, pool and hook checks), holder concentration, graduation stage, 3-day movement, buy/sell pressure and one risk score with the reasons behind it. Read-only; slower than token_scan (about 10 seconds). Not a guarantee: source code and honeypot sells are not checked.

- Arguments: address*:string
- Note: Takes about 10 seconds. Show the score together with its reasons. It is not a guarantee: source code and honeypot sells are not checked.

### `check_address`

Look at an address before sending anything to it: externally owned account or contract, whether it is a token (symbol, decimals, clone of what), a known Elysium contract, its HYPE balance and history, and whether it is on your Guard recipient allowlist. Warns about token contracts (funds sent there are usually lost) and about addresses with no history.

- Arguments: address*:string

### `hype_balance`

HYPE balance of an address on Elysium mainnet, and whether it is a contract.

- Arguments: address*:string


## Hyperliquid perps (read-only)

### `perp_markets`

Hyperliquid perpetual markets (read-only public data): mark price, 24h change and volume, open interest in USD, hourly funding and funding APR, max leverage. Sorted by 24h volume. Hyperliquid, not Elysium: Elysium has no perps of its own. No orders can be placed.

- Arguments: limit:integer, sort:string(volume|open_interest|funding|change)

### `perp_market`

One Hyperliquid perpetual market in depth (read-only): the market row, the top of the order book with spread, and recent candles. Use perp_markets first to find the coin symbol (BTC, ETH, HYPE, ...).

- Arguments: coin*:string, interval:string(1m|5m|15m|1h|4h|1d), candles:integer, depth:integer

### `perp_account`

Any Hyperliquid account's perp positions (read-only, public data): equity, margin used, effective leverage, unrealized PnL, each position with side, size, entry, liquidation price and leverage, plus open orders. Takes any 0x address. Hyperliquid, not Elysium.

- Arguments: address*:string, fills:integer
- Note: Any 0x address; public data.


## x402

### `x402_check`

Before paying for an HTTP API that answers 402 Payment Required (x402): ask the URL what it wants, without paying. Reports price, asset, network and who gets paid; whether it can be paid on Elysium (chain 99901) and how (EIP-3009 gasless, or Permit2); and whether your Guard per-action limit would allow it. Refuses local and private addresses. Nothing is signed or sent.

- Arguments: url*:string
- Note: Never signs or sends. Refuses local and private addresses.


## Quotes

### `swap_quote`

Quote a swap on Elysium without sending anything. Routes through Montra pools (Uniswap v4): one side must be a Montra launch token and the other its quote asset (usually HYPE). Also runs the Guard checks and says what would be blocked.

- Arguments: tokenIn*:string, tokenOut*:string, amount*:string, slippageBps:integer
- Note: Needs one side to be a Montra launch token and the other its HYPE quote. Other pools are refused with a reason.

### `bridge_quote`

Quote a withdrawal of HYPE from Elysium to HyperEVM (the same address on chain 999) through the native bridge, without sending anything. It finalizes after about 24 hours.

- Arguments: amount*:string, toChain:string


## Actions (move funds, under Guard)

### `swap_execute` **ACT**

Swap tokens from the local wallet on a Montra pool. Guard limits apply: per-action and daily USD caps, slippage cap, allowed contracts only, exact approvals only, simulation first, dangerous-token check. Above the auto-approve amount a human must approve.

- Arguments: tokenIn*:string, tokenOut*:string, amount*:string, slippageBps:integer
- Note: Simulated before signing; approvals are for the exact amount only. Above the auto-approve amount it returns `approval_required` with an id.

### `bridge_execute` **ACT**

Withdraw HYPE from Elysium to the same address on HyperEVM through the native bridge. Same Guard rules as swaps. The funds arrive after the challenge period (about 24 hours) and must then be claimed on HyperEVM.

- Arguments: amount*:string, toChain:string
- Note: Arrives on HyperEVM after about 24 hours and must be claimed there.

### `send_hype` **ACT**

Send HYPE from the local wallet. Only to addresses listed in allowedRecipients in policy.json, and always needs human approval.

- Arguments: to*:string, amount*:string
- Note: Recipient must be in `allowedRecipients`. Always needs human approval.

### `send_token` **ACT**

Send USDC or WHYPE from the local wallet. Only to allowlisted recipients, always needs human approval. Other tokens cannot be valued, so they are refused.

- Arguments: token*:string, to*:string, amount*:string
- Note: USDC and WHYPE only. Always needs human approval.

### `confirm_action` **ACT**

Run an action that was prepared and then approved by a human with `anthropos-mcp approve <id>`. Does nothing if it was not approved.

- Arguments: id*:string
- Note: Only does something after a human ran `anthropos-mcp approve <id>`.
