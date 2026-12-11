---
name: orbit-onchain-lending
description: Explain lending and borrowing on onchain markets. Load when the user asks about supplying assets to earn interest, borrowing against what they hold, supply or borrow rates, why rates change, collateral, loan-to-value, liquidation and its fees, or whether there is enough available to withdraw. Guidance only; execution stays in orbit-portfolio.
metadata:
  version: 0.1.15-rc.1
  reviewed_against: 0.1.8
---

# Orbit Onchain Lending

## When to use
- The user asks "can I earn interest on this?" or "can I borrow against this?"
- The user holds a lending position and asks what it earns, owes, or risks.
- The user asks what liquidation means, or whether they are close to it.
- A withdrawal from a lending market is smaller or slower than expected.

Plain words: "lending it out", "borrowing against it", "how much you borrowed compared with
what you put up", "a forced sale". Tool names below are for you only.

## Core ideas, in plain terms
- **Supplying.** You deposit an asset into a shared pool. Borrowers pay interest, which goes
  to suppliers. You can usually withdraw, as long as the pool has the money on hand.
- **Borrowing.** You put up collateral and borrow a different asset against it. You pay
  interest on what you borrow.
- **Variable rates.** On most markets the supply and borrow rates move with demand. When
  much of the pool is borrowed, rates rise to attract suppliers and discourage borrowers;
  when little is borrowed, they fall. Today's rate is not a promise.
- **Loan-to-value (LTV).** What you borrowed divided by what your collateral is worth. Many
  markets set a borrowing maximum below the liquidation point; some have only the
  liquidation point.
- **Collateral exposure.** Your collateral still moves with its own price. If it falls, your
  loan-to-value rises even though you did nothing.
- **Liquidation.** When loan-to-value crosses the market's threshold, others may repay part or
  all of your loan and take some or all of your collateral, plus a liquidation fee (a bonus paid to them out
  of your collateral). You keep the borrowed asset, but you lose more collateral than the
  debt repaid. Rules and fees differ per market.
- **Available liquidity.** Suppliers can only withdraw what is not lent out. In a busy pool,
  a full withdrawal may have to wait until borrowers repay or rates draw in new supply.
- **Who sets prices.** Markets value collateral with price feeds (oracles). A wrong or late
  price can trigger or delay a liquidation.

## Questions to ask
With no one in the chat, the owner's signed limits and recorded instructions answer these; ask the owner once for anything they don't cover, and act within the limits meanwhile (see orbit-portfolio-construction).
1. Do you want to earn on what you hold, borrow against it, or both?
2. If borrowing: what for, and how big a price drop in your collateral could you cover?
3. Would you rather keep a wide safety gap from liquidation, even if you borrow less?
4. How quickly might you need to withdraw what you supply?

## Reading live numbers
- Positions, what is supplied and what is owed: `list_known_positions`, `get_position_value`,
  and `get_portfolio`, whose `exposure_groups` count debt as negative. Relay the summary as given.
- Curator market data (yield with its method, capacity, how much can leave soon, risk status):
  `get_market_context`, a signed claim with a source and an age.
- The curator's market data (`get_market_context`) is the source of truth for yields and
  rates. Orbit has no on-chain rate read and none is needed. Its yield is the curator's figure,
  computed by the method `apr.methodology` names (for example a spot rate). A protocol's own app
  may show a different number for the same moment. That is expected, not an error: say which
  number is which, and never swap one for the other.
- Collateral prices from the Safe's price feeds: `get_oracle_price`.
- What the Safe may do in a market: `list_actions`; package terms: `get_package`.
- Loan-to-value maximums, liquidation thresholds and fees are set per market by the protocol.
  If Orbit does not show them, say so and point to the protocol's documentation. Never quote
  a rate, threshold or fee from memory.

## Risks, and how to explain them
- **Liquidation:** "If what you put up loses value, part or all of it can be sold to repay the loan,
  and you pay a penalty on top."
- **Rate changes:** "What you earn or pay can change at any time."
- **Withdrawal waits:** "If many people have borrowed from the pool, you may need to wait to
  take everything out."
- **Price feed risk:** "The market relies on a price source; if that is wrong, things can go
  wrong quickly."
- **Protocol risk:** "This runs on someone else's software."

## Execution
To supply, withdraw, borrow or repay, hand over to orbit-portfolio, which simulates within the
owners' limits first. Do not repeat its steps here. Orbit has no special support for any named
lending protocol; what the Safe can do comes from its installed, curator-signed packages.

## Looped positions
A loop borrows against collateral, buys more of the collateral, and repeats. Say it in plain words: "borrowed against what you hold, to hold more of it".
- Equity, leverage, loan-to-value and liquidation price come only from Orbit's reads (`get_portfolio`, `get_position_value`, `list_known_positions`). Never work them out from memory or by hand, and quote no threshold Orbit or the protocol does not show.
- To lower leverage to a target the owner names: withdraw collateral, then get a fresh quote, simulate, swap it into the borrowed asset, then repay. The quote comes after the withdraw, so it is priced on what is actually in the Safe.
- To raise leverage: borrow, quote, simulate, swap into the collateral, supply it. Re-read the position and show the new numbers before another step.
- Each step is its own simulate then execute within the owners' limits (orbit-portfolio). Read the position again after each one.
- If the swap cannot run (no route, a failed simulation, an expired quote, a held action), stop there. Say what is done and what is not: collateral may be withdrawn and the debt still open. Re-quote once; if it still cannot run, give the owner the position as it is now and the choice to wait or to repay from other funds. Do not improvise another route.

## References
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.15/concepts/data-and-trust/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
- Aave documentation: https://docs.aave.com
- Morpho documentation: https://docs.morpho.org
- Chainlink documentation (data feeds): https://docs.chain.link
- Makina documentation: https://docs.makina.finance
- Related skills: orbit-portfolio, orbit-capital-efficiency, orbit-portfolio-construction.
