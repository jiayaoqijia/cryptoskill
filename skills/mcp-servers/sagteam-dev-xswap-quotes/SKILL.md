---
name: "xswap-quotes"
description: "Read-only xswap.to skill: find currency ids and floating-rate quotes for a swap between two cryptocurrencies, without creating a swap or a payment link. Uses the xswap.to MCP tools or its REST API. No API key needed."
license: "MIT"
compatibility: "Needs network access to https://xswap.to (MCP at /mcp or REST at /api/v1/). Read only. No API key."
metadata:
  author: "xswap.to"
  version: "1.1"
---

# xswap.to quotes

This skill only reads. Use it to find currency ids and to quote a swap between two cryptocurrencies. It never creates a swap, a payment link or anything else.

Use the xswap.to MCP tools `search_currencies` and `get_quote` when they are connected. Otherwise call `GET https://xswap.to/api/v1/currencies` and `GET https://xswap.to/api/v1/quote`, and tell the user that the lookup goes to xswap.to. Do not send payout addresses.

## Steps

1. Search with the user's symbol, name or network. Each result id is one coin on one network.
2. When a symbol is listed on several networks, show the ids and ask which network the user means.
3. Quote with exact ids, for example `from=btc`, `to=usdttrc20`, `amount=0.01`.
4. Report `estimatedAmount`, `minAmount`, `maxAmount`, `depositFee`, `payoutFee`, `etaMinutes` and `warnings`.
5. Say that the rate floats and the final amount can differ a little. The payout network fee is already taken out of `estimatedAmount`.

A cross-chain request such as BTC to SOL is quoted as a swap into the destination coin on its own network.

Limits per IP address: 120 currency searches and 30 quotes a minute.

If the user then wants to create a swap or a payment link, say that this skill only quotes. The `xswap` skill on the same server (`skill://xswap/SKILL.md`) and https://xswap.to/developers/ cover that.
