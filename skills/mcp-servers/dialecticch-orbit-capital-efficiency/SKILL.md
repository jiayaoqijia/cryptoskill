---
name: orbit-capital-efficiency
description: Explain how to put idle money in the Safe to work while keeping enough easy to reach. Load when the user asks how to earn on cash or idle tokens, where yield comes from, about carry trades, about planning cash flow, or how much to keep easy to reach. Guidance only; execution stays in orbit-portfolio.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.8
---

# Orbit Capital Efficiency

## When to use
- The Safe holds idle tokens and the user asks "can this earn something?"
- The user asks where a yield comes from, or whether a yield is "too good".
- The user mentions borrowing cheaply to earn more elsewhere (a carry trade).
- The user has bills, subscriptions or planned withdrawals and wants to plan around them.

Speak plainly. Tool names below are for you; the user hears "your cash", "what it earns",
"how fast you can get it back".

## Core ideas, in plain terms
- **Idle money has a cost.** Cash sitting still earns nothing. Putting it to work earns
  something, but adds some risk and may slow down getting it back.
- **Every yield is paid by someone.** Ask who pays and why:
  - borrowers paying interest (lending markets, see orbit-onchain-lending);
  - traders paying fees or funding (trading venues, see orbit-hyperliquid-perps);
  - a strategy's own trading or rewards (vaults, see orbit-async-vaults);
  - temporary incentives, which can stop.
  If nobody obvious pays, the risk is hidden somewhere.
- **Carry trade.** Borrow one thing at a lower cost and put it where it earns more. It works
  only while the gap stays positive. Costs can rise suddenly, and the borrowed side can be
  liquidated if prices move. Treat it as an advanced idea, not a default.
- **Cash flow.** Know what must go out and when: gas for the agent, subscription
  renewals, the user's own withdrawals. Plan the next few of them before putting money to work.
- **Liquidity buffer.** Keep enough in plain, instantly usable form to cover those outflows
  plus a margin for surprises. The rest can work harder.
- **Layers.** A simple shape: an instant layer (cash), a short-notice layer (positions
  that can be exited quickly), and a patient layer (positions that may take time to exit).

## Questions to ask
With no one in the chat, the owner's signed limits and recorded instructions answer these; ask the owner once for anything they don't cover, and act within the limits meanwhile (see orbit-portfolio-construction).
1. What do you expect to need from the Safe soon, and roughly when?
2. How quickly would you want money back if something came up?
3. Are you comfortable with borrowing, or should we leave that out?
4. Is earning a little more worth waiting longer to withdraw?

## Reading live numbers
- Idle balances and total value: `get_portfolio` (relay its summary as given) or
  `get_balances` with fresh=true when you need an up-to-date read.
- What existing positions are and are worth: `list_known_positions`, `get_position_value`.
- Yield, capacity, exit capacity and risk status from the curator: `get_market_context`.
  These are the curator's signed claims, with source and age; say so. A missing exit-capacity
  figure is a gap in the feed, not a sign that the venue is illiquid. When `exit_words` is there,
  it says how the position is left instead (a withdrawal queue, several coins at once, or repaying a loan): relay it
  before the user deposits.
- The curator's market data (`get_market_context`) is the source of truth for yields and
  rates. Orbit has no on-chain rate read and none is needed. Its yield is the curator's figure,
  computed by the method `apr.methodology` names (for example a spot rate). A protocol's own app
  may show a different number for the same moment. That is expected, not an error: say which
  number is which, and never swap one for the other.
- What the Safe may do: `list_actions`, and installed packages from `list_packages` and
  `get_package`.
- If any figure cannot be read, say plainly that you cannot see it right now. Never estimate
  a yield or a cost yourself, and never carry a number from memory or an old conversation.

## Risks, and how to explain them
- **Yield changes:** "What it earns today can go down, or up, tomorrow."
- **Slower exits:** "Some places return your money only after a wait, or in parts."
- **Borrowing risk:** "If prices move against a loan, it can be closed for you at a cost."
- **Protocol risk:** "This relies on other people's software and its safety checks."
- **Incentives end:** "Part of this reward is temporary and may stop."
For each suggestion, name the one or two that matter most.

## Execution
To act (deposit, withdraw, swap), hand over to orbit-portfolio, which quotes, simulates
and executes within the owners' limits. Do not repeat its steps here. For an overall plan,
use orbit-portfolio-construction. Orbit has no special support for any named protocol; what
the Safe can do comes from its installed, curator-signed packages.

## References
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/concepts/data-and-trust/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
- Makina documentation: https://docs.makina.finance
- Aave documentation (lending): https://docs.aave.com
- Morpho documentation (lending): https://docs.morpho.org
- Hyperliquid documentation (funding and fees): https://hyperliquid.gitbook.io/hyperliquid-docs
- Related skills: orbit-portfolio, orbit-portfolio-construction, orbit-onchain-lending,
  orbit-async-vaults, orbit-hyperliquid-perps.
