---
name: orbit-async-vaults
description: Explain vaults that take deposits and pay out withdrawals through a queue. Load when the user asks about depositing into a vault, why a withdrawal is pending or takes time, request-then-collect redemptions, share price versus what the vault holds, or what a vault is really exposed to. Guidance only; execution stays in orbit-portfolio.
metadata:
  version: 0.1.15-rc.1
  reviewed_against: 0.1.4
---

# Orbit Async Vaults

## When to use
- The user deposits into, or holds, a vault position and asks how it works.
- A withdrawal was requested and the user asks "where is my money?"
- The user asks why their vault balance is shown in shares, or why the value moved.
- The user asks what a vault actually invests in.

Use plain words: "a shared pot", "your share of it", "a withdrawal request", "collecting it".
Tool names below are for you, never for the user.

## Core ideas, in plain terms
- **A vault is a shared pot.** Many people deposit; a manager or a set of rules invests the
  pot. You receive **shares** that represent your slice.
- **Share price.** Each share is worth the pot's value divided by all shares. When the pot's
  investments gain or lose, the share price moves; your number of shares does not.
- **Share price versus underlying value.** The share price is the vault's own accounting.
  It can lag reality, be updated only at certain times, or differ from what the assets would
  fetch if sold today. Treat it as the vault's report, not a guarantee.
- **Asynchronous deposits and withdrawals.** Some vaults cannot hand money back instantly,
  because the pot is invested elsewhere. A withdrawal then has two steps:
  1. **Request**: you ask to redeem shares; they are set aside in a queue.
  2. **Collect**: once the vault has freed the money, you claim it. Until then it is pending.
  Deposits can work the same way: requested now, turned into shares later.
- **Why it takes time.** The vault may need to unwind positions, wait for a settlement
  window, or follow a schedule. A long queue, or many people leaving at once, can stretch it.
- **What the vault is exposed to.** Ask what the pot holds: lending, trading, other vaults,
  one asset or several. Its risks are those of everything underneath, plus the manager's
  choices.

## Questions to ask
With no one in the chat, the owner's signed limits and recorded instructions answer these; ask the owner once for anything they don't cover, and act within the limits meanwhile (see orbit-portfolio-construction).
1. Might you need this money back quickly? (If yes, a queued vault may not fit.)
2. Are you comfortable with the vault's value being reported by the vault itself?
3. Do you know, or want to know, what the vault invests in before depositing?

## Reading live numbers
- What the Safe holds in vaults, and its value: `list_known_positions`, `get_position_value`,
  and the summary from `get_portfolio`. Relay the summary as given, including any part it
  calls estimated or missing.
- Curator data on the vault (yield, capacity, how much can be withdrawn soon, risk status):
  `get_market_context`. It is the curator's signed claim with a source and an age, and the
  source of truth for the yield: the curator's figure, computed by the method `apr.methodology`
  names; Orbit reads no rate on chain.
- What the package invests in and what it may do: `get_package` and `list_actions`.
- Requests Orbit sent and steps still open: `list_operations` and `list_incomplete_operations`.
- Orbit does not show the vault's queue position or expected wait; say so and point to the
  vault's own pages. If the share price cannot be read, say so plainly too. Never promise a
  date the vault has not given.

## Risks, and how to explain them
- **Waiting to withdraw:** "Your request is recorded, but you cannot use the money until the
  vault releases it, and its value can still change until then."
- **Value can change while you wait:** "Until you collect, your request may still move with
  the pot's value, depending on the vault's rules."
- **Reported value:** "The price comes from the vault's own books; a sudden loss might show
  up late."
- **What's underneath:** "If the investments inside the vault have a problem, the vault does too."
- **Manager risk:** "Someone, or some rules, decide what the pot does."

## Execution
To deposit, request a withdrawal, or collect one, hand over to orbit-portfolio. Do not repeat
its steps here. For deciding how much belongs in slow-to-exit places, use
orbit-portfolio-construction and orbit-capital-efficiency. Orbit has no special support for any
named vault; what the Safe can do comes from its installed, curator-signed packages.

## References
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.15/concepts/data-and-trust/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
- EIP-4626, the tokenized vault standard: https://eips.ethereum.org/EIPS/eip-4626
- EIP-7540, asynchronous deposits and redemptions for vaults: https://eips.ethereum.org/EIPS/eip-7540
- Makina documentation: https://docs.makina.finance
- Morpho documentation (vaults on lending markets): https://docs.morpho.org
- Related skills: orbit-portfolio, orbit-portfolio-construction, orbit-capital-efficiency.
