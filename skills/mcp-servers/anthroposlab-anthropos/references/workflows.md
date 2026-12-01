# Workflows

Run read tools in parallel when they do not depend on each other. Keep every answer tied to the tool output it came from.

## "What is happening on Elysium?"

1. `market_overview` (default window). It returns Montra totals with the week against the week before, gainers and losers, which v4 hooks made pools today, and the busiest Hyperliquid perps.
2. Only if the user wants more: `elysium_movers` (movers), `protocol_stats` (daily series), `v4_hooks` (hook activity).
3. Report four things: volume and launches against the previous period, the top two movers, which hook is busiest, and one caveat (movers computed from hourly candles can overstate very young tokens).

## "Is this token safe to buy?"

1. `token_deep_check` with the address. Keep the whole result.
2. If it is not a Montra launch, the deep check says so; run `token_scan` for the on-chain flags.
3. If the user names a creator or a recipient, run `check_address` on it.
4. Answer in this order: the score, the reasons behind it, what was **not** checked, what the user can verify (source code on an explorer, holders, who receives the fees). Do not write "safe". Write what was and was not found.

Things worth calling out when they appear: a look-alike of WHYPE, USDC, KNTQ or MONTRA; an owner that can pause or change fees; a creator-fee recipient that can lower the pool fee; a heavily concentrated holder list; an open anti-snipe window (buys pay a higher fee until it ends).

## "How is this launch moving?"

1. `token_movement` for 1h, 6h and 24h change, high and low, volatility, and buy versus sell pressure in the last 100 trades.
2. `montra_token` for pool terms, graduation progress and who receives the fees.
3. State the stage: pre-graduation, near graduation or graduated, and what graduation means here (a market-cap line, not a migration).

## "Find me something worth looking at"

1. `launch_feed` with `sort: "trending"` or `"volume"`, a `min_volume_usd` floor, and `stage: "near-graduation"` if the user cares about that.
2. Pick at most three. Run `token_deep_check` on each. Present them side by side with the reasons, not just the ranking. Say that a trending token is not a vetted token.

## Swap, step by step

1. `wallet_info`: is there a wallet, how much HYPE, how much of today's limit is left. If there is no wallet, stop and tell the user to run `npx anthropos-mcp init` themselves.
2. `token_deep_check` on the token being bought.
3. `swap_quote` with `tokenIn`, `tokenOut` and `amount`. Show output, minimum after slippage, pool fee, value in USD, and anything the Guard says would be blocked.
4. Ask the user. Do not execute on a vague "ok" to an earlier, different question.
5. `swap_execute` with the same arguments. Results:
   - `sent`: show the transaction link and the day's spend.
   - `blocked`: show every reason. Do not retry around it.
   - `approval_required`: give the user the exact command from `how_to_approve`; after they confirm they ran it, call `confirm_action` with the id.
   - `failed`: show the error and any transaction hashes.

## Withdraw HYPE to HyperEVM

`bridge_quote` first. Say clearly that the funds arrive after about 24 hours and must then be claimed on HyperEVM. Then `bridge_execute` under the same rules as a swap.

## Before sending to an address

`check_address`. If it is a token contract, a contract with no history, or not on the allowlist, say so before anything else. `send_hype` and `send_token` always need the human to approve in their terminal.

## Before paying a paid API (x402)

`x402_check` with the URL. Report price, asset, network, payee, whether it can be paid on Elysium and how, and whether the Guard per-action limit would allow it. This tool pays nothing.

## Watching a perp account

`perp_account` with any address for equity, positions, liquidation prices and open orders. `perp_market` for depth. Remind the user that orders cannot be placed through this server.
