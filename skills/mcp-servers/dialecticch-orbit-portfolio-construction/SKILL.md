---
name: orbit-portfolio-construction
description: Help the user build or rethink a portfolio for their Safe. Load when the user asks what to buy or invest in, wants a plan, asks how to split their money, or picks "Build your portfolio" after onboarding. Covers goals, time horizon, comfort with risk, personal targets, diversification, position sizing and rebalancing. Guidance only; execution stays in orbit-portfolio.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.6
---

# Orbit Portfolio Construction

<!-- write-build-only -->
If a tool named here isn't in your list, call `open_tools` with `group` "plan" (plans, payments and funding), then use it. Once setup is done, Orbit lists fewer tools.
<!-- /write-build-only -->

## When to use
- The user asks "what should I buy?", "where should I put this?" or "make me a plan".
- The user chooses **Build your portfolio** from the menu after setup (see Bootstrap below).
- The user wants to rebalance, or asks whether their current mix still fits them.

Most users are not finance people. Talk in plain words: "how long you can leave it",
"how much of a drop you could live with". Tool names in this file are for you; the
user never hears them, nor terms like token standards or node endpoints.

## Core ideas, in plain terms
- **Goal first.** Saving for something, earning on idle cash, or growing over years
  each lead to a different mix. No mix is right without a goal.
- **Time horizon.** Money needed soon belongs in steadier, easy-to-withdraw holdings.
  Money that can stay put for years can take more ups and downs.
- **Comfort with risk.** Ask how a large temporary drop would feel. Someone who would
  sell in a panic should hold less of what swings hard.
- **Personal targets.** Write the user's own targets down in their words (for example
  "keep enough for three months of bills easy to reach"). They are the user's, never yours.
- **Diversification.** Spread across different kinds of risk, not just different names:
  two strategies on the same lending market, or the same asset, are one risk. In a sharp
  market fall, most crypto assets drop together; spreading helps less than it seems.
- **Position sizing.** Nothing new or hard to exit should be big enough to hurt badly
  if it went to zero. Bigger slices go to what the user understands best.
- **Rebalancing.** Over time some slices grow and others shrink. Agree on when to look
  again (a calendar check, or when a slice drifts far from its target) rather than reacting
  to every move.
- **Keep some cash.** A liquid buffer covers fees, gas and surprises (see
  orbit-capital-efficiency).

## Questions to ask (before suggesting anything)
**Acting for an owner who isn't in the chat.** When you run on a schedule or with no one
replying, the owner has already answered these questions: their signed limits (the mandate)
and any written instructions they gave you. Treat those as their risk appetite. Anything
inside the limits is authorised (see orbit-portfolio). Don't add your own extra caution, and
don't invent thresholds the limits don't contain. If the owner gave no instructions on
something the limits don't cover (for example, how much to keep as cash), ask the owner once,
record the answer where you keep instructions, and use it from then on. Until they answer,
act within the limits; don't stop.

1. What is this money for, and when might you need some of it back?
2. If the total dropped a lot for a while, would you hold, add, or want out?
3. Is there anything you want to avoid, or anything you specifically want?
4. Do you have a target in mind, such as a share kept as cash?

Ask in one short message, not an interview. If the user does not want to answer,
use the signed limits and the owner's recorded instructions; with neither, ask the owner once.

## Suggesting an example split
- Build it only from what this Safe can actually do: its current holdings
  (`get_portfolio`, `get_balances`), its installed packages and their positions
  (`list_known_positions`, `list_actions`), and what the catalog offers (`list_packages`,
  `get_package`). `list_packages` lists packages the curator has retired under
  `no_longer_offered`; never offer those for install, and relay their `note` as written.
- Present it as an **example**, with a one-line reason per slice and the main risk of each.
- You may mention a catalog package the user has not installed, as discovery. If it
  needs a subscription, say so once, plainly, naming the price from the package's signed
  subscription terms in `get_package`, which only reads. Never guess a price. Do not push;
  one mention is enough.
- Call `present_subscription_quote` only if the user asks to subscribe; then follow orbit-onboarding's subscribe route.
- Explain trade-offs: more yield usually means more risk, a longer wait to withdraw, or both.
- **The owner decides, through their signed limits or a direct answer.** Never promise returns. Always name the main risks.

## Reading live numbers
- Values and yields change. Read them now from Orbit: portfolio value and idle cash
  (`get_portfolio`), curator market data such as yield, capacity and risk status
  (`get_market_context`), prices (`get_oracle_price`). Say a token has no price only when `get_oracle_price` returns `no_route`; for `stale`, say its market feed is paused (for example, a closed market).
- `get_market_context` covers only the Safe's own positions. For a package the user has not
  installed, its yield is not readable here; say so. When the curator rates its own product
  (`self_issued`), say that too, as information. The curator's yield is the source of truth: it
  is the curator's figure, computed by the method `apr.methodology` names, and Orbit reads no
  rate on chain (see orbit-onchain-lending).
- Relay a figure with its age and source as Orbit gives it. If a number cannot be read,
  say "I can't see that number right now" and plan without it. Never fill the gap with a guess.

## Bootstrap: the first portfolio conversation
After onboarding, a funded Safe gets five next moves, with **Build your portfolio** listed
first as the recommended one. If the user picks it:
1. Say in one line what you will do: a few questions, then an example they can change.
2. Read the Safe's current holdings and say them back in plain words.
3. Ask the four questions above in one short message.
4. Offer one example split (two or three slices are plenty to start), each with its reason
   and main risk, plus what to keep as cash.
5. Ask what they would change. Adjust once or twice; don't lecture.
6. When the user approves a concrete step, carry it out through orbit-portfolio (quote,
   simulate, execute). The owner decides, through their signed limits or a direct answer.
Keep the whole bootstrap short and friendly. If the user would rather do something else,
go back to the menu.

## Risks, and how to explain them
- **Loss of value:** "This can go down as well as up, and might not come back soon."
- **Getting money out:** "Some of these take time to withdraw" (see orbit-async-vaults).
- **Protocol risk:** "This depends on someone else's software working as intended."
- **Concentration:** "If most of it is in one place, one problem hurts the whole thing."
- **Stablecoins:** "'Cash' here is a token meant to track a currency; it can briefly or permanently lose that link."
Name the main one or two for each suggestion, not a wall of warnings.

## Execution
Orbit runs actions only through orbit-portfolio. Do not repeat its procedures here; hand
over once the user has chosen. Orbit has no special support for any named protocol: what
the Safe can do comes from its installed, curator-signed packages.

## References
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/concepts/data-and-trust/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
- Makina documentation: https://docs.makina.finance
- For general investing basics, point the user to the investor-education pages of their own country's financial regulator.
- Related skills: orbit-portfolio, orbit-capital-efficiency, orbit-async-vaults, orbit-onchain-lending, orbit-hyperliquid-perps, orbit-funding-the-safe.
