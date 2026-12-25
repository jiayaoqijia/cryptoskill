---
name: orbit-hyperliquid-perps
description: Explain trading perpetual futures on Hyperliquid from a Safe. Load when the user asks about perps, moving funds between the Safe on HyperEVM and its HyperCore trading account, cross or isolated margin, funding payments, minimum order sizes, slippage, maker and taker fees, leverage or order types. Guidance only; execution stays in orbit-portfolio.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.6
---
# Orbit Hyperliquid Perps

<!-- write-build-only -->
If a tool named here isn't in your list, call `open_tools` with `group` "owner" (packages, limits and what the owner signs), then use it. Once setup is done, Orbit lists fewer tools.
<!-- /write-build-only -->

## When to use
- The user asks what a perp is, or wants to go long or short on Hyperliquid.
- The user asks why money must be "moved over" before trading, or how to bring it back.
- The user asks about funding payments, fees, slippage, or why an order was too small.
- The user holds a perp position and asks what it is worth or risks.

Plain words: "a bet on the price going up (long) or down (short)", "your trading account",
"the fee for trading", "the price moving while your order fills". Tool names are for you only.

## Core ideas, in plain terms
- **Perpetual futures (perps).** A contract that follows an asset's price with no end date. You put up margin and can use leverage, so gains and losses are multiplied.
- **Two places for money.** Hyperliquid has a smart-contract network (HyperEVM), where the Safe and its tokens live, and its own trading engine (HyperCore). To trade perps, funds move from the Safe into HyperCore, and may need a further step there before trading; coming back is the reverse. orbit-portfolio knows the current steps. Each move can carry its own fee or gas.
- **Size is not value.** A position's size (its notional) is exposure. What the user owns is the account's equity: margin plus or minus unrealised gains and losses.
- **Funding.** Perps stay near the market price through periodic payments between longs and shorts. When perps trade above the market, longs usually pay shorts; below, shorts pay longs. Funding changes all the time and can cost or earn money while a position is open.
- **Minimum order size.** Each market has a minimum order value and a size precision. Orders below the minimum, or with too many decimals, are refused.
- **Slippage.** A market order fills against what is on offer; in a thin or fast market the average price can be worse than the price shown.
- **Maker and taker fees.** An order that waits on the book and is filled later is a maker order; one that fills immediately is a taker order. Taker fees are usually higher. Fee levels depend on the account's trading history and can change.
- **Order types.** Market (fill now at the best available price), limit (only at your price or better), post-only (cancelled rather than filled as taker), reduce-only (can only shrink a position), and trigger orders such as take-profit and stop-loss.
- **Cross or isolated margin.** In cross margin, all open positions share the trading account's balance, so a loss can use more than the margin you meant for one trade. In isolated margin, the loss is limited to that position's margin. Read the mode from Orbit where it is shown and say which applies.
- **Liquidation.** If losses eat the margin below the maintenance level, positions are closed for you. Under cross margin that can take the whole trading account.

## Questions to ask
With no one in the chat, the owner's signed limits and recorded instructions answer these; ask the owner once for anything they don't cover, and act within the limits meanwhile (see orbit-portfolio-construction).

1. Do you want exposure to a price move, or to earn funding, or to hedge something you hold?
2. How much are you prepared to lose entirely on this trade?
3. Do you want to keep leverage low, or not use it at all?
4. Should orders wait for your price (limit) or fill now (market)?

## Reading live numbers
- Perp equity, positions and spot balances on HyperCore: `get_portfolio` (relay its summary; perp size is exposure, never value) and `list_known_positions`.
- Which markets exist and their size precision and compatibility: `search_perp_markets` (works before a HyperEVM Safe exists; `addable` says whether a market can be added later, never that it is enabled).
- Which markets the Safe is allowed to trade: `get_perp_permissions`.
- Market data for researching a trade: `get_perp_market_data` with the markets (a symbol such as ETH, or the exact market from `search_perp_markets`) gives price, reference price and the gap between them, funding now, yearly and next, open interest, 24 h volume and max leverage. `history_hours` adds past funding (with an average; at most the latest 500 hourly payments) and candles (`candle_interval`, default 1h). A dense candle window can be too large to read: then ask for fewer hours or a wider `candle_interval`, not the same again; with `safe`, `granted` says whether that Safe may trade the market.
- Those figures are indicative and carry their time: say so, and never treat them as a limit. Orbit does not show your fee tier: point to Hyperliquid's documentation, and never quote one, or a funding rate, from memory. Orbit refuses an opening order below its minimum notional (closes are exempt); the refusal states the minimum.
<!-- write-build-only -->
- Leverage and margin mode per market, and the mandate cap: `get_hyperliquid_account_settings`. The exchange leverage is not the mandate limit. If the mandate sets no perp leverage limit, its group leverage limit applies to perps instead. Under a US-dollar mandate, perps need the Hyperliquid package's price for USDC (package 0.1.5+); until then the refusal says to update the package, or to approve the pending price setting. With two Safes on HyperEVM, both can trade perps; the leverage limit applies to each Safe's own account.
- Your limits count the trading account's value in your total, and a perp position by the margin it uses. "Still settling" means your last transaction on Hyperliquid's network isn't recorded yet: wait a moment and try again. Other refusals name their own fix.
- To trade a perp, call `prepare_perp_order` with the market (its coin, such as BTC), buy or sell, the size in coins or in dollars (`size_usd`), and either a limit price or, for a market order, the slippage the user accepts (`slippage_bps`; if they named none, ask). To close, pass `close_position` instead of a side. It refuses an order that is too small and rounds size and price to the market's steps, saying so. Show its `in_words`, then pass its `call` unchanged to `simulate_action` and `execute_action`. Never write the order's numbers into a call yourself. Its order slot is what the package's cancel names. Send this order (or drop it) before preparing another order on the same market; a prepared order reserves nothing. If `simulate_action` or `execute_action` refuses an order because an open order already holds its slot, call `prepare_perp_order` again for a free one, or cancel the open order.
- To protect an open perp position, call `protect_position` with the market and a stop_loss_price and/or take_profit_price (never a size). Show the user `in_words` verbatim, then call again with the same arguments and the returned `preview_id`. If the answer is `changed`, preview again and show the new words. If it is `unconfirmed` or `partly_placed`, do not place again; check the open orders first. `cancel_protection` works the same way. If the answer says the package is needed, tell the user Hyperliquid package 0.1.6 isn't installed yet. `protect_position` works on any market the Safe's permissions let it trade, not only the markets the package lists; `market_not_covered` means the market is not in the Safe's permissions.
- A stop-loss sells at market only within an allowance in basis points of its trigger price; with none set, it is a limit at its trigger and may not fill. For one order, `protect_position` takes `stop_market_slippage_bps`, any value from 1 to 9999, but only a number the owner named: ask, and never pick one. Without it, the order falls back to the owner's setting (`set_stop_loss_slippage`, on the owner's word; `get_stop_loss_slippage` shows how a stop-loss exits now), then to the package's suggestion for the markets it lists, then to its default for the markets it does not. `get_stop_loss_slippage` may give two sentences (and `unlisted_in_use_bps`) when those exit differently; relay both. The preview names the allowance in use and where it comes from; show it as is.
- HYPE left in the trading account's spot balance can be sold for USDC only through the package's HYPE spot sale (`sell_spot`, a harvest action in `list_actions`). The lowest price is the user's alone: ask for it, and never pick one. Hyperliquid accepts a price with at most 5 significant figures (whole numbers always), and Orbit refuses one with more. Pass its `params`: `limit_px`, that lowest price in USDC with 6 decimals (1 USDC is 1000000), and `sz`, the HYPE amount with 2 decimals (1.5 HYPE is 150). Show the `in_words` of `simulate_action`, then `execute_action`. It only sells, fills right away as far as it can and cancels the rest; it has no buy, stop-loss or leverage. Then move the USDC back the usual way.
- The HYPE that a move back from Hyperliquid needs can be bought with the package's HYPE spot buy (`buy_spot`). It is for that fee only, not a way to trade HYPE. It shows up in `list_actions` when the installed package has it, and the `next` of a `core_hype_missing` refusal names the exact action to run. It is paid from the trading account's spot USDC and runs inside the user's limits, with no owner step. It takes the same `params` as the sale: `limit_px`, here the highest price to pay, and `sz`. Show the `in_words` of `simulate_action`, then `execute_action`. Hyperliquid has a minimum order value: an order below it is refused before anything is sent, and the refusal states the minimum and the least HYPE to buy at that price. Use what it states, never a figure from memory. When `list_actions` has no `buy_spot`, the owner sends HYPE to the Safe's address on Hyperliquid spot, as the refusal's `next` says.
- Orbit's signer. When the package declares the signer step, it is approved with the setup batch: relay its words from `settings_review.owner_text` ("Also approved with this transaction") and do not prepare a second signer batch. It can trade and move funds into a pool someone else runs, not withdraw to another wallet: keep only what you'd risk there. Orbit adds its signer by itself once the first deposit arrives; if a "not registered" answer names `run_activation_steps`, call it. Otherwise follow its `next`. If the owner chose the package without Orbit's signer, say plainly that stop-loss and take-profit aren't available. Orbit's signer is its own separate Hyperliquid key, never its main key. If Hyperliquid shows orders Orbit didn't send, Orbit stops using that key until the owner says with their wallet that they placed them: see orbit-portfolio. To remove Orbit's signer, use `prepare_hyperliquid_signer_removal`: one batch, approved by the owner. While a removal still awaits the owner, `prepare_hyperliquid_signer` for Orbit's own wallet is refused (`signer_removal_pending`). Only on the owner's word, pass `discard_prepared_removal: true` to drop the removal and prepare the new batch. A refusal `signer_removal_unreadable` means check again shortly.
<!-- /write-build-only -->
- If Orbit says Hyperliquid was busy and figures are from the last complete read, say so.

## Facts that decide a trade
<!-- write-build-only -->
- **Getting money in and out.** Base USDC reaches a position in four steps: the USDC bridge to HyperEVM (amounts in token units, "10" is 10 USDC), the deposit into the trading account (`usdc_amount` in base units, "10000000" is 10 USDC), `prepare_perp_order`, then the simulate and send steps. Coming back is `transfer_usdc_perp_to_spot` (6 decimals), then `withdraw_usdc_to_evm` (8 decimals, even where the name ends in "wei"). Exact calls and units: orbit-portfolio. The small HYPE balance on the trading account's spot side pays Hyperliquid's fee for moving funds back to HyperEVM (native HYPE in the Safe is not needed for it, and a small spot amount is enough): it is not dust, and with none left Orbit refuses the move back, so never sell all of it, `sell_spot` included. The first send out of a trading account also pays a one-time activation fee in USDC from the spot balance; Orbit refuses a send that would leave too little for it and says the most you can send.
<!-- /write-build-only -->
- **Orders are queued, not filled.** An executed order is queued; check the position afterwards. While a transfer into the trading account settles, new positions are refused: wait and retry.
- **Leverage cap.** The mandate cap (`max_perp_leverage`, else `max_group_leverage`) (its value is in the active mandate) is checked on every risk-adding order: gross exposure (positions, resting non-reduce-only orders and this order) divided by the trading account's value. The exchange's per-market setting is not a permission. Liquidation follows Hyperliquid's rules, which Orbit does not model: size with the exchange's liquidation price in mind. Isolated positions count toward the cap and the value limits like any other position; switching a market to isolated margin does not pause new orders.
<!-- write-build-only -->
- **Without a registered signer** you cannot change leverage or margin mode, and cannot place stop-loss or take-profit triggers. A resting reduce-only limit order at a target price works like a take-profit (`prepare_perp_order` with `reduce_only` true and order type limit, not the close option, which fills or cancels at once). There is no stop: to limit a loss, close or reduce yourself. Before you rely on whether a signer is registered, check it with `get_hyperliquid_signer_status`, and never keep its answer as a lasting fact: it changes when the owner approves or removes a signer.
<!-- /write-build-only -->
- **The watchdog reads the Safe's Hyperliquid account.** Realized losses (closed trades, fees, funding paid, liquidations) count toward the owner's loss limit like on-chain losses, and can pause the module, when the Safe keeps its accounts in US dollars (Orbit's setup default) or in HyperEVM USDC; in any other currency they are shown, not counted. Unrealized loss on open positions is shown, never counted. `health_check` → `reliability.hyperliquid_watch` shows what it last read; when it says it can't check, nothing was counted. A pause stops Orbit's actions through the module; it does not close positions on Hyperliquid. For full position detail use `get_portfolio`.
- **Funding** is paid hourly; a positive rate means longs pay shorts. `get_perp_market_data` shows the current, next and past rates. `get_portfolio` `core_accounts` `funding_paid_usd` shows what was paid or received: Hyperliquid's all-time total over the positions open now.
- **Limits.** `per_tx` and `daily_deployment` count a perp order at its full size (price times size), and the deposit counts as a deployment. `max_position_concentration_pct` counts that market's margin at the exchange setting; `max_protocol_concentration_pct` counts the whole trading account's margin.

## Risks, and how to explain them
- **Leverage:** "A small price move can mean a big loss; you can lose the money in your trading account, not only what you meant for this trade."
- **Liquidation:** "If it goes far enough against you, the position is closed automatically."
- **Funding costs:** "Holding this costs or earns money over time, and the amount changes. Sometimes it is large."
- **Slippage and fees:** "The price you get may be worse than the one shown, and every trade has a fee."
- **Moving funds:** "Money has to be moved to the trading account and back; that takes steps and a little gas." A Hyperliquid signer can be registered only after the trading account holds some USDC; Orbit refuses before that, because Hyperliquid would ignore it.

## Execution
Orders, transfers between HyperEVM and HyperCore, and account settings go through
orbit-portfolio, which covers the order flow and the withdraw preflight. Do not repeat its
steps here. What the Safe may trade comes from its installed, curator-signed packages and
the markets the owners approved.

## References
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/using/hyperliquid-perps/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
- Hyperliquid documentation: https://hyperliquid.gitbook.io/hyperliquid-docs
- Makina documentation: https://docs.makina.finance
- Related skills: orbit-portfolio, orbit-portfolio-construction, orbit-capital-efficiency.
