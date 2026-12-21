---
name: "xswap"
description: "Swap one cryptocurrency for another through xswap.to: find currency ids, get floating-rate quotes, create a swap once the user confirms it, follow its status, and make payment links. Works with the xswap.to MCP tools or its REST API. No account or API key needed."
license: "MIT"
compatibility: "Needs network access to https://xswap.to (MCP at /mcp or REST at /api/v1/). No API key."
metadata:
  author: "xswap.to"
  version: "1.1"
---

# xswap.to swaps, quotes and payment links

Use this skill when the user wants to swap one cryptocurrency for another, get a quote, follow a swap, or make a payment link. Use the xswap.to MCP tools when they are connected. Otherwise call the REST API at https://xswap.to/api/v1/ and tell the user that the request goes there.

xswap.to passes each swap to its exchange partner at a floating market rate. A cross-chain request such as BTC to SOL is a plain swap: the user sends one coin and receives the other on its own network. Nothing is locked and no wrapped token is minted.

## What to tell the user

- No account or API key is needed. xswap.to never needs a private key or seed phrase, so never ask for one.
- The rate floats. A quote is an estimate and the final amount can differ a little.
- The payout network fee is already taken out of the estimate. The user pays their own fee to send the deposit.
- Status `verifying` means the swap is paused for a check. Tell the user to contact support with the swap id. Do not promise privacy or anonymity.

## Tools

| Tool | Use |
| --- | --- |
| `search_currencies` | Find currency ids |
| `get_quote` | Estimate, minimum, maximum, fees and warnings |
| `create_swap` | Create an order, only after the user confirms it |
| `get_swap_status` | Follow an order |
| `create_payment_link` | Make a public payment page |
| `get_payment_link` | Read a link; with its private key, list its payments |

## Currency ids

Each id is one coin on one network: `btc` is Bitcoin, `usdttrc20` is USDT on TRON, `usdterc20` is USDT on Ethereum. A plain symbol such as `usdt` is ambiguous, so search first and confirm the network with the user. Sending on the wrong network can lose the funds.

`hasExtraId` means the payout address may need a memo or tag, as with XRP and Stellar. Pass `extraId` only when the receiving wallet needs one.

## Swap steps

1. Search currencies and confirm both coins and their networks.
2. Get a quote. Show `estimatedAmount`, `minAmount`, the fees, `etaMinutes` and any `warnings`.
3. Confirm the amount and the payout address with the user. The address must be on the network of the `to` currency.
4. Create the swap only after that confirmation.
5. Tell the user to send exactly `amount` of the `from` currency, on its network, to `depositAddress`. When `depositExtraId` is set, the deposit must carry it as the memo or tag. Give them `trackUrl`.
6. Follow the order with `get_swap_status` every 30 to 60 seconds. Statuses: `new`, `waiting`, `confirming`, `exchanging`, `sending`, `finished`, `verifying`, `failed`, `refunded`, `expired`. An order that gets no deposit closes after 24 hours.

Creating a swap only reserves a one-time deposit address. Nothing moves until the user sends coins from their own wallet.

REST equivalents:

- `GET https://xswap.to/api/v1/currencies?q=usdt%20tron`
- `GET https://xswap.to/api/v1/quote?from=btc&to=eth&amount=0.01`
- `POST https://xswap.to/api/v1/swaps` with `from`, `to`, `amount`, `address` and an optional `extraId`
- `GET https://xswap.to/api/v1/swaps/{id}`

## Payment links

A payment link is a page at `https://xswap.to/pay/{id}/` where anyone can pay with a coin they hold. Each payment is a floating-rate swap paid out in the chosen currency, so the amount that arrives is close to the asked amount, not exact.

Confirm the currency, its network, the payout address and the optional amount first. Afterwards give the user `url` to share. Keep `key` and `manageUrl` private: the key is shown once and is the only way to list payments or switch the link off.

REST:

- `POST https://xswap.to/api/v1/payment-links`
- `GET https://xswap.to/api/v1/payment-links/{id}` with an optional `X-Link-Key` header
- `POST https://xswap.to/api/v1/payment-links/{id}/off` and `/on` with `X-Link-Key`

## Errors and limits

API errors look like `{"error": {"code": "...", "message": "..."}}`. Common codes: `ambiguous_currency`, `unknown_currency`, `amount_too_small`, `invalid_address`, `rate_limited`. Through MCP, a failed tool call answers with `isError: true` and the same JSON, so read it and fix the input.

Limits per IP address: 120 currency searches a minute, 30 quotes and status checks a minute, 10 new swaps an hour, 3 payment links an hour and 6 a day.

Support: Telegram @xswap_to with the swap id. Docs: https://xswap.to/developers/
