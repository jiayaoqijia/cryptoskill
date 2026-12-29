---
name: x402
description: x402 agentic payments (Coinbase's HTTP 402 protocol). Custody-free tools to pay x402-protected endpoints (build the EIP-3009 transferWithAuthorization the payer signs, send the signed payment to that endpoint), call a facilitator (verify/settle/supported), and monetize your own API by generating PaymentRequirements. USDC on Base. Triggers: x402, HTTP 402, pay per request, agentic payment, machine payment, X-PAYMENT, transferWithAuthorization, EIP-3009, facilitator, monetize API, pay for API, agent pays.
---

# x402 Payments skill

x402 turns HTTP `402 Payment Required` into a real payment rail for agents: a
server replies `402` with what it wants paid; the client signs an off-chain
authorization and retries with an `X-PAYMENT` header; a facilitator broadcasts
it. Settlement uses EIP-3009 `transferWithAuthorization` (e.g. USDC on Base) —
the facilitator can only broadcast the signed authorization, never alter the
amount or destination.

**Custody-free:** the plugin builds the EIP-712 the payer signs and sends the
signed payment to the URL that asked for it, once; it never holds a key.

## Tools

| Tool | Purpose |
|---|---|
| `chaingpt_x402_decode` | Decode a 402 body or X-PAYMENT header into human terms (amount/token/recipient/expiry) before paying. |
| `chaingpt_x402_build_payment` | Preview: build the UNSIGNED EIP-3009 typed data for given terms. It never returns a signed payment. |
| `chaingpt_x402_facilitator` | Call a facilitator: `supported` / `verify` / `settle`. |
| `chaingpt_x402_create_requirements` | Server side: generate the `PaymentRequirements` + 402 body to monetize your endpoint. |
| `chaingpt_x402_fetch` | The whole client loop in one tool: fetch a URL; on 402 it decodes the challenge and (given `from`) emits the unsigned typed data; re-call with `paymentId` and `signature` to complete the paid request. |

## Pay an endpoint (client flow)

Fast path — one tool drives the loop:

1. `chaingpt_x402_fetch url=<resource> from=<payer> maxAtomicAmount=<budget>` → on 402 you get the decoded price/payee AND, if the price is within budget, the unsigned EIP-3009 typed data. Confirm the price with the user before setting the budget. If the server offers several ways to pay, they are listed by number: pass `option=<number>` for another one.
2. Sign the typed data in the payer's wallet.
3. `chaingpt_x402_fetch url=<same resource> paymentId=<from step 1> signature=0x…` → the paid response.

The signed payment goes only to the URL, method and body of step 1, and only once. If no answer comes back, it may still be settled: check before you pay again. That also holds when the `paymentId` has expired or the MCP server was restarted: if step 3 was already called, check first, then start again at step 1.

A signature names no URL, so whoever holds it can spend it. Never pass it to anything but step 3.

## Monetize your endpoint (server flow)

`chaingpt_x402_create_requirements network=base amount=0.01 payTo=<you>` → serve
the returned JSON with HTTP 402. Verify/settle incoming payments via a
facilitator (`chaingpt_x402_facilitator`).

Known EIP-3009 tokens: USDC on `base` and `base-sepolia`. For other tokens pass
full `PaymentRequirements` (with `asset` + `extra.name`/`extra.version`).
0 ChainGPT credits.

A mismatched signature is refused. Sending a signed payment and facilitator settlement require human confirmation.
