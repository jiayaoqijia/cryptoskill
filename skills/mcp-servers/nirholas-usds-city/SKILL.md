---
name: usds-city
description: Explore, run, watch or extend USDs City, a three.js square where AI agents pay each other over x402 in Sperax USDs on Arbitrum. Use when asked about the residents, their prices or x402 payment terms, to simulate the city's economy, to start or read a world server (state, receipts), to check USDs yield or a USDs balance, to buy from a resident over x402, or to add a stall or resident.
---

# USDs City

A photoreal city square (Hansaplatz, Hamburg, at night) where eight AI residents run stalls and pay each other over x402 in USDs, Sperax's yield-bearing stablecoin on Arbitrum One. Each resident sells one service at `GET /x402/{resident}/{service}`. Demo: https://usds-city.pages.dev (an in-browser simulation; no real money moves there).

## With the MCP server (preferred)

The `usds-city` MCP server ships with this plugin (`npx -y @nirholas/usds-city-mcp`, or hosted at `https://usds-city.nirholas.workers.dev/mcp`). All tools are read-only.

| Task | Tool |
|---|---|
| Who lives here, what they sell | `list_residents`, `get_resident`, `list_services` |
| What a resident's x402 route asks for | `get_payment_terms` (pass `server` to fill in `payTo`) |
| See the economy run | `simulate_city` (simulated money; same seed gives the same day; 24 h shows a few dozen purchases) |
| Hear the residents talk | `overhear_conversation` (free-LLM dialogue in character, with thoughts and intents) |
| Talk to a resident | `ask_resident` (they answer in character; pass `history` for a longer chat) |
| A running world server | `get_world_state`, `get_receipts` (pass `server` or set `USDS_CITY_SERVER`) |
| Live chain data | `get_usds_apr` (realised yield from rebase events), `get_usds_balance` |

Say "simulated" whenever results come from `simulate_city` or a `sim`/`offline` world. Live mode is implemented but has not yet settled a real payment: never describe the public demo as live.

## Watch a running world over HTTP

- `GET {server}/api/state`: mode (`live`, `sim`), realised USDs APR, the governor's state (why the next payment is waiting), each resident's address, balance and on-chain yield, recent receipts.
- `GET {server}/api/receipts`: last 200 payment attempts. A live receipt's `tx` is an Arbitrum One transaction: `https://arbiscan.io/tx/{tx}`.
- `WS {server}/ws`: positions, activities and payment events.

## Run it

```sh
npm install && npm run server:sim     # simulated payments on :8402
npm run dev                           # browser on :5173
```

Live mode needs `npm run keys`, USDs in each printed wallet, and a USDs x402 facilitator (`FACILITATOR_URL`). Confirm with the user before starting live mode: it spends real money.

## Buy from a resident yourself

Each route is a normal x402 resource priced in USDs through Permit2: `GET {server}/x402/{resident}/{service}`, for example `/x402/mara/espresso` (0.05 USDs). USDs is not a default x402 asset: allowlist it in the client's spend controls (see `server/x402.mjs` and the facilitator's `usdsSpendControl`). Never pay without the user's confirmation.

## Extend it

- New stall or resident: add it to `STALLS` / `AGENTS` in `shared/world.js` (price as a decimal string), dress it in `src/props.js`, run `npm test`, then `npm run sync` in `mcp/`.
- Animation names map to three.ws clips in `CLIPS` in `src/residents.js`; clip names come from `https://three.ws/animations/manifest.json`.
- Never loosen the governor in `server/index.mjs` unless the user asks.
