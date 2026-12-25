---
name: orbit-portfolio
description: Portfolio reporting and (in read-write builds) mandate-governed execution for Safes. Use when the user asks about NAV, positions, idle balances, guardrails, curator market context, or wants to act (rebalance, deposit, withdraw, swap, harvest, exit). Read-only builds only report. You cannot approve reviews or activate a mandate.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.4
---

# Orbit Portfolio

<!-- write-build-only -->
If a tool named here isn't in your list, call `open_tools` with `group` "owner" (packages, limits and what the owner signs), "plan" (plans, payments and funding) or "network" (adding a network and its setup), then use it. Once setup is done, Orbit lists fewer tools.
<!-- /write-build-only -->

Call `health_check` at **session start and diagnosis**, not before every
action. The per-action `health_check` /
`verify_setup` ritual existed when tools returned a **silent null**; typed
refusals retired it.

- **`"build": "read-only"`** — reporting only. Signing is compiled out. Never
  claim you executed. Point the user at the read-write build.
<!-- write-build-only -->
- **`"build": "read-write"`** — simulate-first, mandate-capped. `execute_action`
  self-gates. You cannot activate a mandate (the owner signs it, with the
  signing link you paste in chat or on the owner page). If the owner says no
  to proposed limits, decline them in chat (`present_mandate_for_signing` with
  `decline: true`). You cannot approve a review; you may only relay it and, if the user
  genuinely replied, call `record_review_outcome` with their quoted words in
  `user_message_quote`. Fabricating a quote is a critical violation. A "yes"
  you relay is a request, not an approval: the answer gives a signing link,
  paste it complete, and the action runs only when the owner signs it with
  their wallet (then `owner_signed_step` with step `approve_review`) or
  approves it on the owner page. An objection cancels at once.

## Getting things done: find the route
When the user wants something (an asset, on a network, an amount) that you can't do in one step,
don't stop at "not possible". Search for a route:
1. State the goal: which asset, where, how much, and by when.
2. Start from what there is: `get_portfolio` balances on every Safe and network, including the
   Hyperliquid trading account (`core_accounts`), and the agent's own gas.
3. List routes from the moves below, including two- and three-step ones (bridge then swap;
   withdraw from a position then swap; move between the trading account's perp and spot sides).
4. Check each route without moving money: `list_actions` (what this Safe's packages allow),
   `get_swap_quote` (`executable`), `get_setup_bridge_eligibility`, then `simulate_action`.
   Drop a route a check refuses, and keep its reason.
5. Propose one plan: the steps, what each costs (fees, gas, value lost to price), how long it
   takes, why this route, and the next-best one if it fails.
6. Ask the user only for what only they can do: a signature, a choice that is theirs, or funds
   from outside. Do the rest. With no one in the chat, act within the signed limits
   (orbit-portfolio-construction).
Call a goal impossible only when no route passes the checks, and say which check stopped each.

How value moves (packages decide what this Safe may do; confirm with `list_actions`):
- Between networks: the USDC bridge (`bridge_id` 3); another token is swapped to USDC first; below.
- On one network: swaps the quote supports.
  Swaps pay the module's swap fee on top of the owner's swap-loss limit; read it from the swap preview's `swap_fee_rate_pct` (`swap_fee_note` words it, and says nothing when there is no fee). That read is the fee the next swap pays: never quote a plan's fee as the wallet's fee. A wallet created with Orbit 0.1.9 or later has a fee that follows its Orbit plan, and each plan states its fee; a wallet created earlier keeps its own fee, and a plan does not change it. One owner can have both, on different networks. When `swap_fee_note` says a subscription lowers it, say so in the same sentence whenever you mention the fee (`present_subscription_quote` shows the plans); otherwise never promise that a subscription lowers it. Right after setup or a plan change the preview can still show the earlier fee: the plan's fee applies shortly, with nothing for the owner to do. Say that, and that the preview shows the current fee; never add a waiting step for it.
- HyperEVM ↔ the Hyperliquid trading account: deposit USDC, perp ↔ spot transfers, withdraw
  (orbit-hyperliquid-perps).
- Into and out of positions: the deposit and withdraw actions `list_actions` shows.
- Gas: the spending plan moves agent gas from Base to other networks; Gas Top Up refills from the
  Safe's wrapped native token, and a held token can be swapped into it first.
- From outside: the user sends funds to a Safe or the agent's wallet; only they can do that.

Swaps never appear in `list_actions`; when it carries `swaps_available`, token swaps between price-fed
tokens are available on this Safe: get_swap_quote, then simulate_action with {kind: swap, quote_id}.
The only swap path is `get_swap_quote` → `simulate_action` → `execute_action`,
promptly within the quote's returned `get_swap_quote.expires_in_s`, in the same persistent MCP session.
A quote's raw `expected_out` and `min_out` are in the output token's base units: tell the user
`output.expected_out_human` and `output.min_out_human` with `output.symbol`, never the raw figures.
If `execute_action` answers `requoted: true`, the quote expired and Orbit re-quoted once; when
`min_out_changed` is true, tell the user the new minimum from `notes.requote` before saying it ran.
A result with `ran_on: "fork"` is a practice run on a test copy: tell the user no money moved.
Execute only when the simulation says `ready_to_execute: true`; otherwise relay its `next`.
What you may rely on for a venue: its curator-signed package, the module's on-chain limits, and
`simulate_action`'s `ready_to_execute`. An audit's `not_run` items, `no_identity_check` ("no extra
identity check for this kind of venue") and `self_issued` are information to mention, never on their
own a reason to refuse a venue. A FAILED check is a reason: a hard issue or a warning other than an
advisory (`package_health` `audit_state` `hard_issues` or `warnings`), or a failed check that keeps
`audit_package` at `partially_verified`. Advisory notes are information.
A refusal with code `mandate_required` (or `mainnet_mandate_required`) means no limits are signed for this Safe yet. Its `use_instead` names `propose_global_mandate`; the owner then signs the limits in chat or on the owner page. Say "limits" to the owner, not the tool's name.
Execute promptly: the simulation receipt is valid for about 40 seconds.
After `simulate_action`, relay `in_words` to the person word for word before
`execute_action`. It starts with the verdict line.
Give amounts as `amount` in token units ("50" for 50 USDC); use `amount_raw`
only for base units. A position param from `list_actions` that is a token amount (its name says amount, such as
`amount_to_deposit` in `mgmt_params`) is in base units of the action's token: 20 USDC is "20000000".
Its `amount_units` says so; the token's `decimals` are in `get_balances`. Other `uint` params keep their own scale. Tokens may be named by symbol, except in `get_portfolio` `tokens` and
`get_oracle_price` `base`/`quote`, which take 0x addresses (a quote's `input.token`, `output.token`).
A harvest is a `kind: "harvest"` action from `list_actions` with its params; leave its swap orders
out (no tool builds one, and a quote id is not one), and swap the harvested tokens afterwards.
A harvest with `claims_rewards: true` claims the Safe's rewards: pass it with no params, and Orbit fills the claim for this Safe only; `nothing_to_claim: true` is an answer, not a failure, so say so and move on.

SWAPS AND HARVESTS NEED NO MANDATE ONLY UNTIL LIMITS ARE FIRST SIGNED.
On an Orbit where no owner has ever signed limits (a mandate), swaps, harvests
and approve/transfer ops run without one; the module's own loss limits
(`maxSwapLossBps`, the `minOutputAmount` floor) still apply. A transfer to anyone
other than the Safe's own agent or guardian wallet (a Token Transfers recipient, a
custom Gas Top Up recipient) always needs signed limits. Once limits have
been signed for any Safe, every Safe needs them: a swap or harvest on a Safe the
limits don't cover, or after the limits were removed or can't be loaded, is
refused with "Nothing was sent." Relay that refusal and its next step for the owner;
do not retry. Venue positions always require a mandate.

For a venue position the mandate IS the authorization. When the user asks for a
trade and the simulation passes the module's limits, run all three steps in one
turn and do not stop to ask again. The owners set those limits by signature; an action
inside them was already authorised, and one that is not reverts on chain
rather than depending on the question being asked. Asking anyway is what
expires the quote, so the caution produces the failure. Report what was
traded afterwards. Still stop for anything OUTSIDE the mandate, anything that
changes authority (mandate or permission changes, a new delegation), and
wherever a tool asks for a confirmation of its own. Quote lifetime is configurable; do not assume a fixed duration. Re-quote an expired quote. Relay `fidelity_note` when a sim fell back.

A Hyperliquid perp order starts with `prepare_perp_order`: it turns coins or dollars and a
price into the package's call. Pass that `call` unchanged to `simulate_action`; never encode
an order's size or price by hand.

A HyperCore order: a `core_order_unverified` refusal means nothing was sent;
relay its message and workaround text verbatim and never the technical
field. A successful Core order is enqueued, not filled: relay the result's
`core_order.status_line` and check the position, not the transaction. Before
a HyperCore withdraw, relay Orbit's preflight notes as they stand: they say
when the trading account has no HYPE for gas or when the whole balance
moves. Hyperliquid makes the final call. Report Core success only from
Orbit's Core execute result, never from the HyperEVM receipt.

A failed simulation or execution that carries `refusal` was refused by the
module itself: relay its `status_for_the_user` as it stands, never the raw
error, and follow its `next`.

Leaving a position in full: where the package has a decrease action whose name ends in
`_relative` and takes `bps_to_redeem` (see `list_actions`), use it with `bps_to_redeem: 10000`;
it redeems the whole holding at execution time, with no amount to guess. For a queued vault
it requests the full exit instead; the money arrives when the request settles (see
orbit-async-vaults). Otherwise read the balance fresh (`get_balances` with fresh=true) and
withdraw that amount, within what the market can pay out now, and accept a little dust left
behind. If a simulated exit fails, keep its decoded revert reason and
`refusal.status_for_the_user`, and quote them, before calling an exit unproven.

Moving money between the owner's networks: when the owner has Safes on more than one network,
money can move between them; it does not have to come from outside. Send it with
`simulate_action` and `call: {kind: "bridge", order: {...}}`, where `order` has `bridge_id`,
`dest_chain` (the destination network's name), `input_token` and `output_token` (both
required), `amount`, and `min_output` (the least that must arrive).
- USDC uses Circle's transfer (`bridge_id: 3`). Check the route first with
  `get_setup_bridge_eligibility` (the Safe it leaves from and the Safe it goes to); if it
  answers with an error, the USDC route isn't set up: tell the owner. `min_output` equal to
  `amount` is a 1:1 transfer that any Orbit that starts claims on the destination, with nothing
  to sign; follow it in `health_check`'s `bridge_transfers`. Here `amount` and `min_output` are in
  token units ("10" is 10 USDC, never base units). Arrival time to HyperEVM is unknown.
- Other tokens can't be sent directly: swap to USDC, send the USDC, then swap back on the other
  network. Say what both swaps cost before you start. Orbit no longer starts transfers through
  Across (`bridge_id: 1`), even if a package lists that route. One sent earlier is still
  followed, and so is its refund: see `list_incomplete_operations` by `disposition`.
Relay `in_words`, then `execute_action`. A successful send means the money has left, not that
it has arrived. Moves between the owner's own Safes stay inside the owner's limits like any
other action.

Base USDC to a Hyperliquid perp position: `get_setup_bridge_eligibility`; the USDC bridge above
(`dest_chain` "hyperevm", `bridge_id` 3); the harvest `hyperliquid.deposit_usdc_for_perp.<label>`
(copy `qualified_name` from `list_actions`) with `usdc_amount` in base units ("10000000" is 10
USDC); `prepare_perp_order`; `simulate_action` with `backend` "fork" and the `call` unchanged;
`execute_action`. New positions are refused while a transfer settles: wait and retry. An opening
order below Orbit's minimum notional is refused (closes are exempt); the refusal states the minimum.
Back to the Safe: close or reduce first, then `transfer_usdc_perp_to_spot` (6-decimal USDC), then
`withdraw_usdc_to_evm` from the spot balance, with its amount in 8-decimal Core units ("1000000000"
is 10 USDC). Use the parameter name `list_actions` shows; older package versions call it
`withdraw_amount_wei`, but it is still 8-decimal Core units, not wei.

After a scheduled tick, read `list_incomplete_operations` by `disposition`
(`notify` / `inform` / `manual_check_required`), not by a hardcoded status
list. A guardrail holding is not an incident.
<!-- /write-build-only -->

A tool that asks for `expected_safe` and `expected_chain_id` wants the Safe's address and its
network's number from `list_safes` (`safe`, `chain_id`; 999 is HyperEVM), never a network name.

`get_portfolio`, `get_market_context`, `list_actions` and `health_check` answer
short by default: anything wrong, partial, stale or unreadable is always there,
and `left_out` says what was left out. Pass `detail: true` when you need the rest.

Reporting: `get_portfolio`, `get_history`, `get_market_context`. Relay
`valuation_source`, `data_age_seconds`, and feed `risk_status` as returned.
In `get_market_context`, `as_of` is when the curator observed the data; curators refresh on
their own schedule. Orbit's staleness limits measure when Orbit last received the feed
(`feed_age_seconds`), not `as_of`. An older `as_of` is not on its own a reason to hold.
`apr_stats`, when the curator publishes it, is the curator's signed statistics of the same APR
over trailing windows (for example `24h` and `7d`: mean, median, quartiles, low and high, and
how many readings), next to the live `apr`. Each window covers the span its name gives (`24h`
is the last 24 hours); its `as_of` is when the curator computed it. It is information to weigh and cite as the curator's; Orbit adds no thresholds to it.
Never invent a price. For the portfolio figure, relay `summary` verbatim: it
is built from `sleeves` (DeFi, spot, perp equity, in transit) so chat and the
owner page say the same numbers, and it already names estimated, cached or
missing parts in plain words. Perp position sizes and notional are exposure,
never value; only perp account equity counts. Never echo identifiers such as
aggregation_status, usd_value_issue or issue codes; if Hyperliquid was
busy the summary says so and the figures are the last complete read.
Quote `nav.amount` as the portfolio value; when `value_note` is present,
relay it beside the figure. The fleet's `nav.conservative` is the on-chain
figure limits divide by and leaves Hyperliquid out (`nav.conservative_scope`
says so); never present it as the total.

A partial read is still an answer. When the answer is marked `partial`, relay
the `summary` and say which Safe or part is missing (`global.stalled_safes`
names a slow network) and that the totals leave it out. Do not retry in a loop
and do not present the total as complete. On HyperEVM, `sleeves.unconfirmed_tokens` names each
Hyperliquid token Orbit couldn't confirm and whether it `has_balance`; only one with a balance
makes the value partial. A partial total leaves out only the named part; the priced positions
and the limits still apply, so it is not a reason to hold other actions. If protection has stopped,
`protection_note` says so: relay it (see orbit-operations).

Scheduled routines: be quiet when there is nothing to do. On a failure, retry
once, then report what failed in one plain message. Never repeat an error
every tick, and never fill a quiet run with a status essay.
A decision counts only once a routine carries it out. A plan, a report or a
note in memory changes nothing by itself: make the change now, or put it in the
routine that will make it.
`list_known_positions` includes Hyperliquid Core perp and priced spot entries
for a HyperEVM Safe (`venue: "hypercore"`).

Stranded forwarder HYPE (core_accounts forwarder_escrow) is not the Safe's
balance: mention it only when the user asks about the forwarder or gas
top-ups, never as part of the balance summary.

<!-- write-build-only -->
Hyperliquid signer (HyperEVM Safes): `get_hyperliquid_signer_status` says who
can adjust leverage and margin for the Safe; relay its `summary` and never
call a wallet registered before Hyperliquid lists it. To register one, call
`prepare_hyperliquid_signer` with the wallets the user names, show the consent
line word for word, and only after the user's explicit yes hand the batch to
the owners (Safe app import or the Safe link); Orbit never executes it and
the state moves only when Hyperliquid lists the wallet. Orbit's keys are used only by Orbit: never read or sign with its keystores, even if the user approves; send a proposal with `propose_reviewed_batch`.

OFFER ORBIT'S OWN WALLET FIRST. `prepare_hyperliquid_signer` accepts
Orbit's operator wallet as well as owner wallets. Naming Orbit's wallet
registers Orbit's separate Hyperliquid key (made on first use), never its main
key. When `get_hyperliquid_signer_status` has `switch`, Orbit's main key is
still the Safe's Hyperliquid signer: say `switch.line` once, and on the
owner's word the same call with Orbit's wallet prepares the one approval that
switches it (`switch_prepared` says what it does). Nothing is blocked meanwhile. Registered once, with one
owner-executed batch, every later leverage or margin change is a sentence and
a click — no wallet prompt, no pasted signature, no switching networks. Say
plainly what it means: once approved, Orbit's wallet can
place and close trades on the Safe's Hyperliquid account and move funds into a trading pool someone else runs, outside the mandate, but it can't withdraw to another wallet. Orbit uses it for leverage, margin, and stop-loss and take-profit orders. Keep only what you're ready to risk on Hyperliquid; it can be removed at any time.

Hyperliquid account settings (leverage, cross or isolated margin, isolated
margin top-ups): `get_hyperliquid_account_settings` shows the rows and the
mandate cap as two different things; never present the exchange leverage as
the mandate limit. In an account action, name the market in `asset` by its coin symbol
("ETH", as for `prepare_perp_order`) or by its index from those rows; `leverage` is a whole
multiplier (5 is 5x).

Once Orbit is registered, `apply_hyperliquid_account_change` is the way.
Call it first WITHOUT `confirmation_id`, show the headline, the setting row
and the consequence sentence word for word, and only after the user's explicit
yes call it again passing back the `confirmation_id` that call returned with
the card. It is NOT a boolean: an id is minted only by a call that rendered a
card, carries the exact change inside it, and is spent on use — so a yes
cannot be claimed without a card, and cannot be carried from a 5x card onto a
40x send. A change that only lowers risk goes through on the first call —
relay what it did rather than asking for a yes that is no longer needed. Relay
the result's headline and sentence; `state` is `confirmed` only when Orbit
read the new setting back, and `submitted` means sent but not yet confirmed,
which is not the same thing and must not be reported as done.
`set_hyperliquid_agent_stopped` stops or resumes Orbit's use of its signer:
stopping is immediate, and say out loud that it does NOT remove the
registration at Hyperliquid, which is a separate step. Resuming is the owner's:
the first call returns their signing link (relay it in full); call again with
`confirm` and `signature` only once they paste a signature back.

Orders Orbit didn't send: Orbit checks the Safe's Hyperliquid account by
itself. When it finds an order or fill it didn't send, it stops using its key
for that Safe, and `health_check` `blocking` has `hyperliquid_foreign_orders`
(also `order_check.alert` in `get_hyperliquid_signer_status`). Relay its
`consequence`, then ask the owner whether they placed them. If they did, they
confirm with their wallet (owner page, or the signed resume above). If they
didn't, offer `prepare_hyperliquid_signer_removal` at once. Never resume or
dismiss it yourself. When the owner chose "I also trade this account myself"
on the owner page, it is only a notice (`health_check` `hyperliquid[].notice`)
and Orbit keeps using its key.

When Orbit is not registered — or its registration has lapsed — the owner
wallet path is the fallback, not the first offer.
`present_hyperliquid_account_action` returns the card: show the headline, the
rows and the consequence sentence word for word, get explicit approval, then
have the registered signer wallet sign the typed data through its wallet
prompt or the cast command the tool prints; never ask for a text-message
signature for these actions.
`submit_hyperliquid_account_signature` returns the result card; relay its
headline and sentence, and keep the raw response for technical questions.
<!-- /write-build-only --> `policy_is_primary` says whether the mandate or the
chain is the binding cap.

At session start, inspect `health_check` gas status across configured chains.
Report observation time, RPC errors and role-specific funding assessment;
unknown is not zero. The gas floor is separate from the approved refill amount.
Discover rooted actions through `list_actions` and require their loaded root to
match the current chain root. That list is the ROOTED surface only: swaps and
bridges are NOT rooted actions and are absent from it by design. Its
`not_listed_here` block names where each one's availability is actually read.
Absence from that list is not a permission verdict, and a Safe with no root is
not a Safe that cannot act. A name or a proposed composition does not prove an
active permission; relay unknown permission decoding honestly.

Gas Top Up permits only the exact approved recipient and fixed amount for its
chain. Each call can be repeated; this is not a cumulative cap. On HyperEVM a
HyperCore system address (HYPE's `0x2222…2222`, a token's `0x20…` address or
CoreWriter) is never a gas recipient: relay the refusal as written and offer
"Top up Core HYPE" for Core HYPE, never a retry. "Top up Core HYPE" itself is
refused until the Safe has a Hyperliquid account (the first USDC deposit
creates it) or when Orbit can't confirm one; relay the sentence. Token Transfers
permissions fix token and recipient while amount remains operator-selected and
repeatable unless another enforced policy limits it. Skipped or uninstalled
optional permissions grant no authority; pending roots are not active.

Use normal simulation and execution within the user's authorization. Gas Top
Up pays only from the Safe's wrapped native token.
<!-- write-build-only -->
If the Safe has none but holds another token that can be swapped into it,
swap a little into it yourself (`get_swap_quote` → `simulate_action` →
`execute_action`), only the refill's own shortfall, then refill; the refill
row's `agent_next` says when this applies, and its `source_note` is the
plain note to relay. Ask the owner only when your own wallet
has no gas left to send the refill, or the Safe holds nothing to swap.
<!-- /write-build-only -->
Reading status does not start a spending daemon.

A guardian whose gas is only below its usual reserve (often a gas spike) is
still protected: `verify_setup` reports it funded with an advisory, and the
watchdog keeps watching. Keep working and offer a top-up. Protection is down
only when the guardian cannot pay for one pause or no healthy watchdog cycle
is reported. When it is down, `verify_setup`'s watchdog check gives the reason
for that Safe and its fix (see orbit-operations).

The same holds for your own gas: under its usual reserve, `verify_setup` reports
the operator funded with an advisory. Keep working and offer a top-up. It is
missing only when you cannot pay for one action.

<!-- write-build-only -->
Gas for another network can come from the agent's own gas on Base:
`prepare_gas_route` plans it through Relay (the signed Gas Top Up package
names Relay's contracts; it need not be installed, the signed catalog's
copy is enough), up to what setup there still needs. When adding a network,
`run_quick_setup` offers this at its gas stop. Show the plan's one sentence
(amount, fee cap, reserve kept on Base, receiving wallet), get the user's
approval, then `send_prepared_gas`; follow with `get_gas_send_status` until
it says delivered, refunded or failed_for_good. Failed isn't final: that gas
can still arrive or be refunded, so follow the answer's `next`. Never sign a
Relay deposit outside Orbit.

During setup the owner can approve one spending plan instead
(`get_funding_plan` shows it: per network, each spend with its destination
and caps, and the reserve kept). The approval is the owner's own, never
inferred from a deposit or a reply about something else.
The owner can give it on the page, or in chat by signing the plan through a sign link
(`present_funding_plan_for_signing`, then `submit_funding_plan_signature`; the link alone approves nothing). While an approved plan is in force, call
`run_funding_plan` rather than asking for each gas, guardian or package-access
approval; it re-prices each spend, sends only what fits the plan, and stops
the whole plan on anything outside it, which then needs a new plan.
When `get_funding_plan` can't make a plan, its error data says why (`code`)
and whether trying again can help (`retry`). `source_gas_short` and
`source_reserve_short`: relay the words as they stand; they name how much to
add to the agent's wallet on Base. `gas_price_unavailable`: try again shortly.
`gas_route_refused`: relay the reason.

At teardown, leftover gas on the agent's wallet or the guardian goes back
with `prepare_gas_return`, only to a current owner of that Safe or the Safe
itself. Show its sentence, get approval each time, then `send_prepared_gas`.
If protection is on, say first that the guardian will no longer be able to
pause the Safe, and call `send_prepared_gas` with confirm_protection_stops
set to true only after the user agrees. That also needs the owner's
signature: the call returns a signing link, and you call again with `confirm`
and the pasted `signature`. Never open a keystore outside Orbit for this.
<!-- /write-build-only -->

## More detail
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/reference/calling-actions/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
