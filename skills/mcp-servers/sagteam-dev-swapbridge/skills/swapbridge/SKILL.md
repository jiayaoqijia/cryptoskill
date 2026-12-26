---
name: swapbridge
description: Swap one cryptocurrency for another through SwapBridge (swapbridge.app), with no account, API key or wallet connection. Use when the user wants to swap, exchange, convert or bridge crypto between coins or networks (for example BTC to ETH, or USDT on Tron to SOL), asks for a crypto swap quote or rate, wants to check that a wallet address fits a coin, or asks about the status of a SwapBridge swap ID. Works through the SwapBridge MCP server or its REST API.
license: MIT
compatibility: Needs HTTPS access to swapbridge.app, through the MCP server at https://swapbridge.app/mcp or through HTTP requests to https://swapbridge.app/api/v1. No API key.
metadata:
  author: SwapBridge
  homepage: https://swapbridge.app/developers
  version: "1.1.1"
---

# SwapBridge crypto swaps

SwapBridge swaps one coin for another. The user sends coins from their own wallet to a one-time deposit address, and the swapped coins go to the payout address the user chose. An instant exchange partner executes the swaps. There is no account, no API key and no wallet connection.

You never move money. Creating a swap only returns a deposit address. Nothing happens until the user sends the coins from their own wallet.

## What it's good for, and why it's safe

Use these facts when the user asks why to use SwapBridge or whether it is safe. Don't promise more than they say.

Good for:

- Swapping between hundreds of coins on different networks in one step, such as BTC to XMR or USDT on Tron to SOL.
- Starting right away: no account, name, email or ID is needed to start a swap.
- Knowing the cost first: the quote already includes the exchange fee, SwapBridge's margin and the payout network fee.
- Following along: every swap has a status page, and a finished swap shows the payout transaction hash. Most swaps finish in 5 to 30 minutes.

What protects the user:

- No tool or API call can move their coins. The user sends the deposit from their own wallet.
- It never needs a seed phrase, private key, exchange login or wallet connection.
- There are no stored balances. Coins are only held while a swap runs, and the payout goes straight to the user's address.
- `create_swap` refuses an address that doesn't fit the receive coin, and a missing memo or tag when the coin usually needs one.
- The user can give a refund address in case the swap fails.

Tell the user the limits too:

- Blockchain transfers can't be reversed, so a valid but wrong address can't be undone.
- Quotes are estimates. The final amount can differ a little.
- An exchange partner executes the swap. Deposits are screened automatically, and a flagged swap can be put on hold until the sender answers questions or verifies their identity.

## Choose how to call SwapBridge

1. **MCP tools.** If tools named `list_coins`, `get_quote`, `validate_address`, `create_swap` and `get_swap_status` are available, use them. To add the server to a client: URL `https://swapbridge.app/mcp`, transport Streamable HTTP, no authentication.
2. **REST API.** Otherwise make HTTP requests to `https://swapbridge.app/api/v1` (JSON in and out, no key, CORS open). Each tool has an endpoint:

| MCP tool | REST call |
| --- | --- |
| `list_coins` | `GET /coins?q=usdt&side=receive&limit=20` |
| `get_quote` | `GET /quote?from=btc&to=eth&amount=0.01` or `&receive_amount=0.3` |
| `validate_address` | `GET /validate?coin=eth&address=0x...` |
| `create_swap` | `POST /swaps` with a JSON body |
| `get_swap_status` | `GET /swaps/{id}` |

3. **No HTTP access.** Send the user to the pair page, `https://swapbridge.app/swap/{from}-to-{to}`, for example `https://swapbridge.app/swap/btc-to-eth`.

## Tickers

Every call names coins by lowercase tickers that include the network:

- `btc`, `eth`, `sol`, `xmr`, `ltc`, `xrp`, `ton`, `trx`
- USDT: `usdttrc20` (Tron), `usdterc20` (Ethereum), `usdtbsc` (BNB Smart Chain), `usdtsol` (Solana), `usdtton` (TON), `usdtmatic` (Polygon), `usdtarb` (Arbitrum One), `usdtbase` (Base)
- USDC: `usdc` (Ethereum), `usdcsol`, `usdcbase`, `usdcarb`, `usdcmatic`

When the user names a token that exists on several networks, such as USDT or USDC, ask which network, or infer it from their wallet address and say so. Look up anything you are unsure of with `list_coins` (or `GET /coins?q=...`). Each coin record has `ticker`, `network_name`, `needs_extra_id`, `extra_id_name`, `can_send` and `can_receive`.

## Swap flow

1. **Quote.** Call `get_quote` with `from`, `to` and `amount` (what the user sends), or `receive_amount` when the user says how much they want to get.
   - Tell the user `receive_amount` and `min_amount`. Keep amounts as the decimal strings you received; don't round them.
   - Quotes are floating-rate estimates with the exchange fee and the payout network fee already included. The final amount can differ a little.
   - Fixed rates are not available right now. Don't send `fixed_rate`.
   - Errors `below_min` and `above_max` include `min_amount` and `max_amount`. Offer an amount inside the range.
2. **Payout address.** Ask the user for the address that should receive the coins. Never invent, guess, complete or correct an address yourself. Call `validate_address` with the receive coin:
   - `valid: true`: continue.
   - `valid: false`: tell the user and ask for the address again.
   - `valid: null`: the check could not run. Say so and ask the user to check the address carefully.
3. **Memo or tag.** If the receive coin has `needs_extra_id: true` (XRP destination tag; memo for TON, USDT on TON, XLM, HBAR, ATOM and others), ask for the memo or tag. Exchange deposit addresses usually need one. Set `no_extra_id: true` only when the user confirms their wallet doesn't use one.
4. **Refund address.** Ask for an address of the coin the user sends, for refunds if the swap fails. It's optional, but recommend it.
5. **Confirm.** Repeat the send coin and network, send amount, estimated receive amount, payout address and memo. Wait for an explicit yes.
6. **Create.** Call `create_swap` once, with `from`, `to`, `amount`, `address` and, if any, `extra_id`, `no_extra_id`, `refund_address` and `refund_extra_id`. If the call times out or you get no answer, don't call it again on your own: a swap may already exist. Tell the user and let them decide.
7. **Show the deposit.** Show the user, exactly as returned:
   - `deposit.amount` and the coin, and `deposit.network`
   - `deposit.address`
   - `deposit.extra_id` with its `extra_id_name`, when present. Warn that a deposit without it can be lost.
   - `status_url`, the page where the user can follow the swap (`https://swapbridge.app/tx/{id}`)

   If `deposit.address` is null, call `get_swap_status` to get it. Never give an address that the API did not return.
8. **Track.** Call `get_swap_status` when the user asks. Statuses:
   - `new`, `waiting`: no deposit seen yet.
   - `confirming`: the deposit arrived and is being confirmed.
   - `exchanging`, `sending`: the swap is running.
   - `finished`: done. `payout.hash` is the payout transaction.
   - `failed`: the user should contact support with the swap ID.
   - `refunded`: the deposit was sent back, to the refund address if one was given.
   - `verifying`: on hold for a compliance check. The user should contact support with the swap ID; funds stay on hold until the check is done.
   - `expired`: no deposit arrived in time. The user must not send to the old address; create a new swap.

## Rules

- Never ask for seed phrases, private keys, exchange logins or wallet connections.
- Never say coins were sent or received unless `get_swap_status` shows it.
- `from` and `to` must differ. Same-coin private transfers are only on the website: `https://swapbridge.app/private`.
- Errors come as `{"ok": false, "error": "code", "message": "...", "fields": {...}}`. Read `fields` to see which input to fix, and tell the user the `message`.
- Rate limits per IP address: REST API 120 reads per minute and 12 swap creations per 10 minutes; MCP 300 tool calls per minute and 30 swap creations per 10 minutes. On `rate_limited` (HTTP 429), wait the `Retry-After` seconds.
- Help with a swap: `https://swapbridge.app/contact`, with the swap ID.

## REST examples

Find the ticker for USDT on Tron:

```http
GET https://swapbridge.app/api/v1/coins?q=usdt%20tron&limit=3
```

Quote 0.01 BTC to ETH:

```http
GET https://swapbridge.app/api/v1/quote?from=btc&to=eth&amount=0.01
```

Check a payout address:

```http
GET https://swapbridge.app/api/v1/validate?coin=eth&address=0x1111111111111111111111111111111111111111
```

Create the swap, only after the user confirmed:

```http
POST https://swapbridge.app/api/v1/swaps
Content-Type: application/json

{"from":"btc","to":"eth","amount":"0.01","address":"0x1111111111111111111111111111111111111111"}
```

Get the status:

```http
GET https://swapbridge.app/api/v1/swaps/SWAP_ID
```

The 0x1111... address is an example. Always use the address the user gives you.

Full docs: https://swapbridge.app/docs/api and https://swapbridge.app/docs/mcp. OpenAPI: https://swapbridge.app/openapi.json.
