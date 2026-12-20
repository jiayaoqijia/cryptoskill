---
name: xswap-quotes
description: Read-only xswap skill for crypto swap and crypto bridge quotes. Supports crypto swap by mcp and swap by mcp through xswap mcp at https://xswap.to/mcp, plus crypto swap by api and swap by api through the xswap api at https://xswap.to/api/v1/. Follows the xswap protocol used by the xswap app. Look up currency ids and floating-rate estimates without creating a swap or payment link.
license: MIT
compatibility: Requires network access to https://xswap.to/mcp and https://xswap.to/api/v1/. Read-only. No API key.
metadata:
  author: xswap.to
  version: "1.0"
---

# XSwap crypto swap and crypto bridge quotes

This skill is read-only. Use it to find currency ids and quote a crypto swap or cross-chain crypto bridge pair. Prefer crypto swap by mcp when quote tools are connected; otherwise use crypto swap by api. Those quote paths are swap by mcp and swap by api. A bridge-style request such as BTC to SOL is quoted as a swap into the native destination coin. Do not create swaps, payment links, or any other write.

## Network calls

Requests go to xswap.to only:

- MCP tools `search_currencies` and `get_quote` at `https://xswap.to/mcp`
- Or REST: `GET https://xswap.to/api/v1/currencies` and `GET https://xswap.to/api/v1/quote`

Say that the lookup uses xswap.to. Do not send payout addresses. Do not call `create_swap` or `create_payment_link`.

## Steps

1. Search with the user's symbol, name, or network. Each result id is one coin on one network.
2. If a symbol is listed on several networks, show the ids and ask which network to use.
3. Quote with exact ids, for example `from=btc`, `to=usdttrc20`, `amount=0.01`.
4. Report `estimatedAmount`, `minAmount`, `maxAmount`, `depositFee`, `payoutFee`, `etaMinutes`, and `warnings`.
5. Remind the user that the rate floats and the final amount can differ a little.

If the user then wants to create an order or a payment link, stop and tell them this skill only quotes. They can use the full XSwap skill or https://xswap.to/developers/.
