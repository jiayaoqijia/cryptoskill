---
name: spectra-yields
description: Find, compare and explain Spectra fixed-rate yields, liquidity pools and MetaVaults across chains, and read a wallet's Spectra positions. Use when the user asks about fixed rates, Principal Tokens (PT), Yield Tokens (YT), "best yield on USDC/ETH/XRP", stablecoin yields, Spectra markets or MetaVaults, what they hold on Spectra, or what is happening on Spectra (recent trades, limit-order usage, MetaVault flows).
---

# Spectra yields

Spectra splits interest-bearing tokens into a **Principal Token (PT)**, which trades at a discount and locks a fixed rate when held to maturity, barring negative yield in its yield source, and a **Yield Token (YT)**, which collects the variable yield until maturity. PT/IBT pools pay LPs; **MetaVaults** are curated vaults that allocate across pools and roll maturities.

## Get the data (in order of preference)

1. **Spectra MCP tools**, if connected: `spectra_find_yields`, `spectra_get_market`, `spectra_get_market_history`, `spectra_get_metavault`, `spectra_get_portfolio`, `spectra_get_activity`, `spectra_protocol_info`. The server is `https://mcp.spectra.finance/mcp` (no account or key).
2. **REST API** directly, see [references/api.md](references/api.md).

## Workflow for "where should I earn yield on X?"

1. `spectra_find_yields` with `asset` (and `chain` / `product` if the user said so). Default ranking is by APY and hides thin or anomalous markets.
2. For the top 2–3 candidates call `spectra_get_market` (or `spectra_get_metavault`) to check liquidity, maturity, the APY breakdown and flags. Its `order_book`, when present, gives the best fixed APY open limit orders offer a PT buyer now.
3. If the user names an amount and `spectra_prepare_pt_trade` is available (the trade endpoint), quote it without a receiver (quote only): the fixed APY for size can be lower than the headline rate. Without that tool, say so and link the market in the app.
4. Answer with a compact table: product, asset, network, APY (fixed or variable), maturity, liquidity, link. State the `as_of` time.

## How to present numbers

- APYs are **percent** (4.8 = 4.8%). Say which kind: *fixed* (PT held to maturity), *variable* (LP, vault, underlying), *implied* (market-priced).
- A fixed rate is only fixed if the PT is **held to maturity**; selling early realises the market price.
- Always include the app link from the result so the user can verify, and the timestamp.
- Liquidity counts the AMM pool and the notional of open limit orders, the PT or YT they can still trade at each order's rate (on Stellar, the order book only); TVL counts assets deposited in the market. A limit order adds to liquidity, not TVL: its funds stay in the maker's wallet until it fills.
- Surface flags in plain words: `low_liquidity` → price impact on size; `near_maturity` → little time left; `apy_outlier` → data looks wrong, do not recommend; `expired` → redeem, do not buy.
- Mention the main risks briefly (smart contract, underlying protocol, liquidity, curator for MetaVaults). Never call returns guaranteed; this is information, not financial advice.
- Tokenized-equity markets are not offered to persons in the US, UK, Canada, Australia or Singapore; the tools hide them.

## Comparing with variable rates

Fixed APY vs the market's `variable_apy_pct` tells the user what the market expects: fixed above variable means they lock in more than the current floating yield (as long as it stays below). Use `spectra_get_market_history` with `implied_apy` to show the market's trend, and with `variable_apy` to show what the yield source actually paid: its realized APY, each point annualizing about the week before it. Past yield does not predict future yield.

## Portfolio questions

`spectra_get_portfolio` returns PT, YT (with claimable yield) and LP positions with USD values and suggested actions, and the wallet's open limit orders. Highlight matured PTs to redeem, claimable YT yield and positions maturing soon. Open orders keep their funds in the wallet until they fill and are not part of the total; an `issue` such as `insufficient_balance` means an order cannot fill as it stands.

When the user asks what they locked in or paid, call it with `include_entry` (a few seconds more per network). A PT's `entry.apy_pct` is the fixed APY of its buys, held only if the PT is kept to maturity; `untracked` positions were minted, taken from liquidity or transferred in, and `partly_tracked` figures cover the part bought (`covers`). For any action, hand off to the `spectra-transactions` skill if it is installed; otherwise give the app link from the result.

## Protocol activity

`spectra_get_activity` answers "what is happening on Spectra". `view: "trades"` (default) covers the last 7 days of PT and YT trades on the pools and through limit-order fills, liquidity added and removed, and PT minted or redeemed, with totals by action, venue, network and market; `sort: "largest"` and `min_usd` find the big ones. `view: "limit_orders"` shows each book's open orders and best rates and how many orders were posted, filled and cancelled. `view: "metavaults"` shows deposits, withdrawals and net flows. Filter by `chain`, `market` or `metavault`. Rows carry transaction hashes and explorer links, never wallets: do not try to identify who traded. A row whose `market` is null is on a market the catalog no longer lists (usually matured). State the window and the `as_of` time, and repeat the `notes`.

See [references/concepts.md](references/concepts.md) for definitions and edge cases.
