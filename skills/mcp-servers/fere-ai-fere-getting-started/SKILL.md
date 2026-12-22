---
name: fere-getting-started
description: Use when the user is new to Fere, asks what Fere can do, wants their wallet addresses or to fund them, or a Fere tool answered with "research_access_required", "Agent Builder access required", a sign-in error or no tools at all.
---

# Getting started with Fere

Fere is an AI crypto trading platform. The `fere_*` tools come from the Fere MCP server at `https://api.fereai.xyz/mcp`, which this plugin connects. The user signs in once in the browser with their Fere account. There are no API keys to paste.

If no `fere_*` tools are available, the connector isn't signed in. Ask the user to finish the Fere sign-in in their client (for Claude, the connector's **Connect** button), then try again.

## Wallets

`fere_wallets` returns the user's two wallets:

- one EVM address, the same on every EVM chain (Ethereum, Base, Arbitrum, BNB, Polygon, Robinhood Chain)
- one Solana address

Fere creates both on sign-up. A brand-new account can take 30 to 60 seconds to get them.

## Funding

- Send tokens to those addresses on any chain `fere_chains` lists. Any liquid token works.
- No gas coin is needed: swaps are gasless.
- After a deposit, `fere_holdings` can take a while to show it, because it can return a saved answer. Swaps check the chain itself, so they work before holdings catch up.
- Hyperliquid perps, options on Derive, Polymarket and Earn have their own balances, funded from these wallets. See `fere-perps`, `fere-options`, `fere-polymarket` and `fere-earn`.
- Funds can't be sent to an outside address, except a perp withdrawal to an Arbitrum address (see `fere-perps`). Otherwise they move between the user's own Fere wallets and venues.

## What the user can do

| Ask | Skill |
|---|---|
| Any trade, and checking whether it went through | `fere-trade-safely` (always) |
| RSI, MACD and other indicators | `fere-signals` |
| Trending tokens, and buying the top few | `fere-momentum-buys` |
| Leveraged longs and shorts, Hyperliquid spot | `fere-perps` |
| Calls and puts on Derive | `fere-options` |
| Prediction markets | `fere-polymarket` |
| Yield on USDC | `fere-earn` |

Swaps and bridges cover Ethereum, Base, Arbitrum, BNB, Polygon, Robinhood Chain and Solana. Limit orders, stop-losses and take-profits work on those chains too.

## Access errors

- **`research_access_required`** ("Agent Builder access required") comes from:
  - `fere_trending_tokens` and `fere_technical_analysis`
  - Polymarket discovery: `fere_polymarket_markets`, `fere_polymarket_markets_for_event`, `fere_polymarket_whale_data`

  Tell the user to request access at https://www.fereai.xyz/research. Don't retry, because it fails until access is granted. Wallet, trading and Earn tools still work, and so does `fere_polymarket_prices`.
- **`restricted_access`** means the feature isn't open to this account yet. Say so and stop.
- **401**: the sign-in expired. Ask the user to reconnect.
- **503**: honour `Retry-After`, then retry the same read.
- **502**: an upstream fault. Don't retry it blindly. A write that answered 502 may still have gone through, so follow `fere-trade-safely`.
