---
name: orbit-billing
description: Plans, payments and package access in Orbit. Load when the user asks about their plan, a price, a payment or renewal, a credential, why a feed stopped, or why a paid package will not install.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.6
  author: Dialectic Atelier AG
---
# Orbit Billing
<!-- write-build-only -->
If a tool named here isn't in your list, call `open_tools` with `group` "owner" (packages, limits and what the owner signs), "plan" (plans, payments and funding) or "first_setup" (access, terms and recovery), then use it. Once setup is done, Orbit lists fewer tools.
<!-- /write-build-only -->
Plain words for the owner: "your plan", "next payment due". A plan's end is the end of the period paid for, which is the next payment date; never give the owner a later date. Tool names are for you only.
## Read it first
`get_billing_status` gives, per curator, a `plan` block: `state`, tier, `next_payment_due` (the end of the period paid for), and a `status_line` to relay as it stands. Reading billing saves nothing and spends nothing.
- `current`: paid and not yet due. `free`, `granted`: no payment needed.
- `due`: the next payment date has passed and the plan needs renewing now.
- `ended`: the plan has lapsed.
- `activating`: a payment went through and is not visible yet; check again in a little while.
- `unconfirmed`: Orbit could not read the plan. This is not "free" and not "lapsed"; say so and read again later.
- `not_this_safe`: the plan belongs to another Safe. Never assume a plan or credential carries across Safes.
<!-- write-build-only -->
For "what do the plans cost?" or "which plan does this package need?", `get_plans` with `safe` reads the signed plans: each tier's price and period, the Safe's `current` plan, and each package's `min_tier`. A `min_tier` of `null` means no plan is named for it; never read it as the free plan. `free` has no price or period. Moving to a smaller plan isn't available; turning off renewal is the way to stop paying.
Payment amounts are shown to the owner in Activity on the owner page; no tool returns them, so never quote an amount from memory. Ask the owner to look there.
<!-- /write-build-only -->
## The swap fee
Swaps pay the module's swap fee on top of the owner's swap-loss limit; read it from the swap preview's `swap_fee_rate_pct` (`swap_fee_note` words it, and says nothing when there is no fee). That read is the fee the next swap pays: never quote a plan's fee as the wallet's fee. A wallet created with Orbit 0.1.9 or later has a fee that follows its Orbit plan, and each plan states its fee; a wallet created earlier keeps its own fee, and a plan does not change it. One owner can have both, on different networks. When `swap_fee_note` says a subscription lowers it, say so in the same sentence whenever you mention the fee (`present_subscription_quote` shows the plans); otherwise never promise that a subscription lowers it. Right after setup or a plan change the preview can still show the earlier fee: the plan's fee applies shortly, with nothing for the owner to do. Say that, and that the preview shows the current fee; never add a waiting step for it.
## What a lapsed plan blocks
When the plan ends, the curator refuses the data feed for its packages. Orbit then asks less and less often and stops pestering the curator; it asks again as soon as billing shows the plan is paid. Meanwhile market data goes stale, so anything that would add risk (new or larger positions) is held, and the refusal names the package and the billing cause. Exits, repays and closes still run, and risk alerts keep arriving. Do not tell the owner to wait for a feed; tell them the plan needs paying.
## Which package needs which plan
Only the package's own signed tier decides. `list_packages` with `tier` shows what a plan can use. A paid package is refused until the plan is confirmed; relay the refusal's sentence, carry on with the rest, and offer the upgrade.
## Paying or changing a plan
Buying or changing a plan and asking for an invoice are done with Orbit's read-write build or on the owner page. When this guide shows no steps for them, this Orbit can't do them: say so plainly and point the owner there.
<!-- write-build-only -->
0. `start_checkout` with the tier first (every plan change, a lower plan included). On `terms_needed` Orbit's Terms come first: show `owner_words` exactly as written (the Terms text and link), wait for the person's own reply, pass it whole to `record_terms_reply`, then call `start_checkout` again; never accept for them. On `renewal_offer` automatic renewal is offered before the plan details, once per plan: ask `owner_words` exactly as written (it names the plan, its price and its period), wait for the person's own reply and pass it whole to `record_renewal_choice` with the tier and `question_id`; never answer for them, and nothing is paid or signed by the question. Their yes answers `sign_renewal`: relay `tell_the_user` with the whole `signing_link` (one signature, which changes only the automatic-renewal line of their limits), pass the pasted signature to `submit_mandate_signature`, say `when_signed.owner_words`, then call `start_checkout` again. Their no answers `declined`: say `owner_words`, then call `start_checkout` again; that plan's renewal isn't offered again in chat. Anything else is asked again with the same `question_id`. With `needed: false`, go on. On `closed_market` say `owner_words` exactly as written before asking anything else (no email), and never suggest choosing a different country; with `reason` `excluded_market`, stop there and don't offer a paid plan again. Otherwise show `owner_words` exactly as written and ask which country they live in first, then their email. If the country isn't `prefill_country`, call `start_checkout` again with `country` before anything else. A country is always passed as its two-letter code (GB for the United Kingdom, never UK); if Orbit answers that it couldn't place the country, nothing was sent: pass the code of the country they named, or ask them which country they live in when you aren't sure, and never guess one. Then ask `final_question` exactly as written, all of it: the 14-day withdrawal line first, then the order ask, which names the reply and the amount. Pass their whole reply to `submit_checkout` as they typed it, never shortened or rewritten, with the `question_id` that came with that question; their email and country go in their own arguments, never read from the reply. The order counts when the reply is a clear yes to the latest order question: it says "Subscribe and pay" (other words around it are fine), or it is a plain yes such as "yes", "ok", "sure", "confirm", "go ahead" or "do it". A question, a doubt, a condition or a no never counts. Call `submit_checkout` only after the person replied, never on your own initiative, never with an earlier reply, and never answer for them: Orbit records that the plan was confirmed through you, with their exact reply. On `needs_address` offer both: they type a billing address in that country (call `submit_checkout` with `billing_address` and no `user_reply`: Orbit asks `final_question` again, and their new answer completes), or `checkout_link` to finish on their phone. On `reply_outdated`, or when the reply wasn't a clear yes (`reply_needed`), `owner_words` is the question again, or one sentence when they weren't sure: say it as written and wait (what was missing is in `next`). On `reply_needed` with `reason` `too_long` the reply was too long and nothing was sent: ask the `final_question` again and send their shorter reply with the same `question_id`. On `expired` that checkout has ended: say `owner_words` and start again as `next` says; if the person says a checkout link no longer opens, call `checkout_link` again first. On `try_later` nothing changed; try again shortly.
When `submit_checkout` answers `complete` with `confirmed: true`, the person's yes to the order question was their consent to the payment: don't ask "do you confirm?" again; go straight to the approval as `next` says. Only `terms_changed: true` (the price changed in between) is asked once more.
If the person says they moved, `change_country` with the country they named and their own words. Ask its `final_question` as written, all of it (nothing is charged, no email, no "Subscribe and pay"; when the new country is taxed differently it also carries the updated plan details, which their "Confirm" accepts): their whole reply goes to `submit_checkout`, as typed, with the new country and `question_id`. On `no_plan` say `owner_words`.
1. Without a checkout (none needed, or `confirmed: false`): `present_subscription_quote` with the tier. Show the facts (tier, price, payer, dates) and get the owner's yes once. The quote stays valid for 24 hours, and the price is checked against the current signed terms again at payment.
2. After the owner's approval is executed, `check_now` with the same tier. Follow `get_billing_status` until it is `current`. A receipt alone does not prove the feeds work.
3. Never collect an attempt that is pending, unknown or already paid. `check_now` carries the finished checkout by itself. If it answers `read: checkout_needed`, run the checkout above and ask again; `paid_unavailable` means this Orbit can't sell plans right now: say `owner_words` and don't start a checkout again; `market_closed` means say `owner_words` (Free keeps working). A `retry_after_s` right after a checkout is not an error: wait that long, then confirm and call `check_now` again.
<!-- /write-build-only -->
<!-- write-build-only -->
## Renewal
Automatic renewal is the owner's choice, made with one signature: Orbit offers it once when they buy a plan (`start_checkout` answers `renewal_offer`), and on the owner page under Billing they turn it on or off with one signature. The maximum they sign is the plan's price for one period, so a higher price later stops and asks them. Never set it for them, and never propose it with another amount.
`renew_subscription` pays one period under the automatic renewal the owner signed in their limits; it does nothing until a payment is due. A plan whose period got longer at the same or a lower price still renews by itself; `get_billing_status` says so in `status_line` and `renewal.next`. A shorter period, a higher price than the last payment, or a first renewal with no payment on record needs the owner's yes once: `renew_subscription` answers `needs_owner` (`reason_code` names the cause, `reason` says it in plain words), and `get_billing_status` says the same beforehand and shows the last paid terms beside the new ones in `renewal.terms_change`. Tell the owner, then follow `next`: show the plan with `present_subscription_quote` and call `confirm_subscription` on their yes, or they renew on the owner page under Billing. Never renew by hand without their answer. Later renewals are automatic again.
<!-- /write-build-only -->
Receipts: `get_receipt` with the payment's `tx_hash` gives the receipt as text; show it, never a file path. `not_available` means this Orbit can't show receipts: say `owner_words` once. Zero balance or allowance for the next renewal does not end the current period.
<!-- write-build-only -->
For an invoice, `request_invoice` with `tx_hash`, the name and postal address they give, then say "We'll email your invoice.".
<!-- /write-build-only -->
## Moving to the next plan
Moving to the next plan (for example Basic to Pro) adds that plan's parts for the owner's style. All of them go in one permissions change, which the owner signs once. Only upgrades are offered. Moving to a smaller plan isn't available yet; say so plainly. On the page this is the Rules page's "Your plan" section.
<!-- write-build-only -->
From chat:
1. `get_plan_layout` with `safe` shows the plan, the style and what each move adds. `upgrade` is the next plan's parts; `layout_move` is the new layout beside old packages.
2. `present_plan_move_for_signing` with `safe` and `move` (`upgrade` or `layout`). Paste its `signing_link` in chat in full and relay `tell_the_user`. A wallet that controls the Safe signs it on its own device. The link alone changes nothing.
3. `submit_plan_move_signature` with the same `safe` and `move`, its `confirm` reference and the pasted signature. It checks the signer is one of the Safe's owners (never your own wallet), once and within its validity, and that the move still adds exactly what was signed. It then adds the parts as one pending permissions change.
4. If it answers `plan_change_needed`, the plan doesn't cover a part yet, and nothing was staged. Change the plan first (Paying or changing a plan above), then present the move again.
5. Otherwise prepare the pending change (`prepare_checkout`) and give the owner its one signing step.
<!-- /write-build-only -->
<!-- write-build-only -->
If a payment needs a Safe that is not fully set up, `prepare_subscription_approval` says what is missing. Say which one in plain words, never offer `finalize_root_update` when there is no installed root, and never tell the owner the Safe is wrong.
<!-- /write-build-only -->
## Credentials
<!-- write-build-only -->
A credential (the package-access key) is separate from a plan and free. Reuse one when it exists; an existing key is entered only in the owner's own terminal (`orbit-mcp register-api-key --curator <name> --safe <your Safe address>`). Orbit sets a missing key up by itself at install (`acquire_credential` does the same on its own): there is no price, payment or approval to show. Relay its `owner_words` when it stops, never put a key in chat, and never invent a price.
<!-- /write-build-only -->

## More detail
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/using/billing-and-renewal/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
