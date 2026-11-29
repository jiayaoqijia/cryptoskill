---
name: steyble-api
description: Add crypto features to an app or answer crypto questions with live data through the Steyble API and its MCP tools. Covers token swaps (1inch), cross-chain bridges (LI.FI, Changelly), Polymarket prediction markets, Hyperliquid perps/spot/staking/vaults, Lido/Aave/Compound and Yield.xyz staking and yields, fiat on/off-ramp quotes, wallet balances and portfolio PnL on EVM/Solana/Tron/Cardano, Solana swaps (Jupiter), graded trading cards (Collector Crypt), gift cards and eSIMs, and stablecoin checkout. Use when the user wants a swap, bridge, price, quote, yield, prediction-market or wallet feature, or a crypto payment integration.
---

# Steyble API

One API key, one base URL (`https://api.steyble.com/v1`), twenty-one crypto services. Steyble returns quotes, market
data and **unsigned** transactions; the user's own wallet signs. Steyble never holds user keys.

## Use the MCP tools when they are installed

The `steyble` MCP server (`@steyble/mcp-server`) exposes the API as tools.

1. Call `steyble_api_catalog` first. It needs no key, and lists every service, its tools, and which toolsets are on.
2. The default set is 25 core tools. If the task needs more (`tx` for unsigned transactions, `hyperliquid`, `exchange`,
   `cardano`, `collectibles`, `spend`, `payments`, `society`, `partner`), call `steyble_enable_toolsets`.
3. If a tool answers that no key is set, tell the user how to get one (below). Do not invent results.

## Units and addresses: the usual failure

| Service | Amount | Tokens |
|---|---|---|
| swap, bridge, stake (Lido) | integer string in smallest units (`"1000000000000000000"` = 1 ETH; USDC has 6 decimals) | 0x addresses; native ETH is `0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE` |
| bridge `exchange-*` (Changelly) | human amount (`"0.5"`) | lowercase tickers (`btc`, `eth`) |
| perps, hlspot | `size` is USD notional, a string | symbol (`BTC`) |
| yield-xyz enter/exit | `arguments.amount` human (`"0.5"`) | `yieldId` from the yield list |
| onramp | `fiatAmount` number | `cryptoSymbol` + `chainId` |
| collectibles | prices in USDC, human (`250`) | base58 Solana addresses (`wallet`, `nft`) |

Find token addresses with `steyble_swap_tokens` or `steyble_bridge_tokens` rather than guessing.

## Calling the HTTP API from code

```ts
const res = await fetch('https://api.steyble.com/v1/swap/quote', {
  method: 'POST',
  headers: { 'x-api-key': process.env.STEYBLE_API_KEY!, 'content-type': 'application/json' },
  body: JSON.stringify({
    chainId: 8453,
    fromToken: '0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE',
    toToken: '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913', // USDC on Base
    amount: '1000000000000000000',
  }),
});
const data = await res.json(); // service answer + _platform { requestId, fee { feeUsd, feeRate, tenantShare } }
if (!res.ok) throw new Error(`${res.status} ${data.code}: ${data.error}`);
```

- Keep the key on the server. Never put it in a browser or mobile bundle.
- Errors are `{ error, code }`: 400 bad input, 401 key, 403 service not enabled for the key (`FORBIDDEN_SERVICE`,
  `KEY_MISCONFIGURED`, `FEATURE_DISABLED`), 410 retired, 429 rate or package limit (honour `Retry-After`; a package
  limit's body has `upgrade`), 451 region. The Platform tools add a `hint` that says what to do.
- Webhooks are signed: `X-Webhook-Signature: sha256=<HMAC-SHA256 of the raw body>`. Dedupe on `X-Webhook-Event-Id`.
- The `steyble-developer` MCP server (`@steyble/mcp-developer`, no key) generates a working request for any action
  and validates a request before it is sent.

## Getting a key

Self-serve: sign up at https://steyble.com/developers/signup and confirm the email. A sandbox key (`b2b_test_…`,
fixture answers, nothing charged) and a Free live key (`b2b_live_…`) arrive at once and are shown once. They cover
wallet, swap, bridge, predict, perps, stake, onramp and offramp; other services are enabled on request
(https://steyble.com/#business). Keys, usage and upgrades: https://steyble.com/developers/dashboard. Packages and
the partner's revenue share: https://steyble.com/developers#pricing (do not quote prices from memory).

If the user has no key, send them to the sign-up page; a sandbox key is enough to try every tool.

## Not offered

Cards, MPC custody, NFTs, centralised-exchange trading, P2P, VPN, tokenised equities and Ostium are archived or
deferred. Do not suggest them as Steyble features.
