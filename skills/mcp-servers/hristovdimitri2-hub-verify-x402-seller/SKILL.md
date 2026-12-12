---
name: verify-x402-seller
description: Check whether an x402 seller is really being paid before you pay it. Use whenever an agent is about to pay an unfamiliar x402 endpoint, or a user asks whether a paid API is trustworthy, who its payers are, whether anybody actually pays it, or whether the address in a 402 is the one that should be paid - even if they never say "verify". Reads Base chain history for any address and returns distinct paying addresses, repeat-payer concentration, treasury-sized flows separated out, and the window that was read.
metadata:
  hermes:
    tags: [x402, agent-payments, trust, verification, counterparty-risk, base, usdc, payee-check]
---

# Verify an x402 seller before you pay it

**The question this answers:** an agent is holding a 402 from an endpoint it has never called, with a
`payTo` address in it. *Is that address the one that should be paid, and is anybody actually paying it?*
A human paying a supplier recognises the name; an agent sees a wallet address and nothing else.

**One call, no account, no API key.** The route is x402-priced at **$0.05**, which is the cost of not
finding out.

## How to call it

```
GET https://kristo-intelligence-api.onrender.com/api/v1/verify-seller?receiver=<the payTo you were given>
```

**The parameter is `receiver`, not `address`** — *and it is worth stating because this skill said `address`
for a day, which is the exact defect it exists to prevent: a buyer that follows a wrong name pays and then
gets a 400.* **Read the parameter names from the 402's `extensions.bazaar.info.input.queryParams` rather
than from prose, including this prose.** `days` is optional and defaults to 7.

Unpaid, it answers **402** with the standard challenge. Pay it as you would any x402 endpoint — the
challenge carries `scheme`, `network` (`eip155:8453`), `amount` in atomic units, `asset`, `payTo`,
`maxTimeoutSeconds` and the EIP-712 domain in `extra` — then retry with the payment proof. **Read the
challenge rather than assuming the shape: it is the only source of the amount and the domain.**

## What comes back, and how to read it

* **distinct paying addresses** — how many different wallets have ever paid this address. *One is a
  seller paying itself; many is a business.*
* **repeat-payer concentration** — how much of the volume comes from its top payers. *A seller whose
  income is one wallet repeating is a seller with one customer.*
* **treasury-sized flows separated out** — movements that are large enough to be the operator moving its
  own money rather than a customer buying something.
* **the window that was read**, and **a floor rather than a value** when the window could not be read end
  to end. *A total that is a minimum must be read as a minimum.*

## What it cannot say, and this is part of the answer

* It cannot say a seller is honest — only what the chain shows about payments to that address.
* It cannot see a sale that was paid in something other than USDC on Base, or on another chain.
* **It cannot see whether a refusal was a lost sale.** A seller with no payers may be new, may be badly
  listed, or may be refusing every client; the chain does not distinguish those.

**So treat a thin record as a question to ask, not as a verdict to act on.** *The endpoint publishes the
same standard for itself: its own operator's numbers, including the share of its revenue that came from
its own wallets, are public.*

## When not to use it

* **When you already know the seller and it has paid out before.** The check is for strangers.
* **When the amount is below the $0.05 the check costs** — then the check is more expensive than the risk
  and the honest move is to pay and accept the loss.
* **As a substitute for the seller's own terms.** It reads payments, not contracts.
