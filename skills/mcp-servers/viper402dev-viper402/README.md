<p align="center">
  <img src="assets/viper402-logo.png" alt="Viper402 cyber-viper logo: armored viper head in neon emerald and violet" width="220">
</p>

# Viper402

<p align="center"><a href="https://viper402.dev">viper402.dev</a> · <a href="https://api.viper402.dev/health">API health</a></p>

Pay-per-call (x402 V2, Solana USDC or Base USDC) pre-trade safety, pre-sign transaction firewall & swap-routing API for autonomous **Solana and Base** trading agents (6 paid endpoints: 5 Solana + 1 Base ERC-20), running on **Cloudflare Workers**, plus an installable stdio MCP server and a hosted remote Streamable HTTP MCP endpoint (`https://api.viper402.dev/mcp`).

Default URL: **https://api.viper402.dev**

| Endpoint | Price | What it does |
|---|---|---|
| GET /health | free | status, network, paywall mode |
| GET /, GET /.well-known/x402 | free | discovery catalog (schemas, pricing, CAIP-2 network, facilitator) |
| POST /v1/preflight | $0.01 | SAFE/CAUTION/BLOCK verdict, risk score, flags, Token-2022 extensions, holder concentration, launch bundle, price impact, slippage & priority fee |
| POST /v1/batch-preflight | $0.04 | /v1/preflight for 1-10 mints in one call (deduped, bounded concurrency, per-mint ERROR isolation) + safe/caution/block/error counts |
| POST /v1/holder-risk | $0.025 | top-holder, whale & LP concentration: top 20 token accounts resolved to owners on-chain (3 batched RPC round trips), DEX pools / protocol vaults / PDAs labeled and excluded from EOA metrics, top1/5/10/20 (raw + EOA), HHI, whale counts, LP %, top 10 holders, SAFE/CAUTION/BLOCK |
| POST /v1/simulate-tx | $0.02 | fail-closed pre-sign tx firewall: decodes a base64 legacy / v0 tx (ALTs resolved), flags drainer & takeover instructions (System Assign, SPL SetAuthority, delegate approvals, foreign CloseAccount, burns, unknown / unexpected programs), mainnet `simulateTransaction` with exact signer SOL & token deltas and post-sim owner / delegate changes; any simulation error => BLOCK |
| POST /v1/build-safe-swap | $0.015 | preflight gate (422 on BLOCK) -> Jupiter swap -> Helius simulation -> unsigned tx |
| POST /v1/base/preflight | $0.01 | **Base (eip155:8453) ERC-20** pre-trade safety: GoPlus contract permissions (honeypot, buy/sell tax, proxy, mintable, blacklist, pausable, owner-balance control, selfdestruct, hidden owner), Honeypot.is live buy/sell simulation, DexScreener Base liquidity / 24h volume / FDV / pair age, top-10 EOA holder concentration and LP lock %, canonical blue-chip recognition (USDC, WETH, cbBTC, USDbC, DAI, ...), optional `amountUsd` price-impact + slippage hint -> SAFE/CAUTION/BLOCK |

- Unpaid `/v1/*` calls return HTTP 402 by default, with x402 V2 headers (PAYMENT-REQUIRED / PAYMENT-SIGNATURE / PAYMENT-RESPONSE), settled by PayAI (https://facilitator.payai.network) by default. Each 402 challenge lists Solana USDC on solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp (devnet: solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1) first, plus Base USDC on eip155:8453 (asset 0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913) when BASE_PAY_TO is set, so clients can pay on either chain. Optional: Coinbase CDP Facilitator, see [Coinbase CDP Facilitator](#coinbase-cdp-facilitator-optional).
- Optional free tier, **opt-in**: send header `X-Viper402-Free-Tier: 1` (or `true`) or query `?free=1` (or `?free=true`) to get 15 free calls/day per IP (Durable Object RateLimiterDO, SQLite, UTC-day reset). Once used up, those calls also get HTTP 402. `viper402-mcp` 0.1.2+ sends the opt-in header automatically when no `SOLANA_PRIVATE_KEY` is set.
- IPv6 clients are bucketed per /64 (FREE_TIER_IPV6_PREFIX) so rotating privacy-relay addresses can't reset the free tier.
- Hot mints cached 15s with the Workers Cache API. Replayed payment payloads get 409.
- Failed calls (4xx/5xx) are not settled, so callers aren't charged for them.
- Only the **public** treasury addresses (SOLANA_PAY_TO, and BASE_PAY_TO for Base USDC) are configured. No private key ever touches the Worker.

## Layout
```
src/index.ts                 Hono app, free-tier gate, x402 paywall, routes, DO export
src/config.ts                typed config from c.env bindings
src/catalog.ts               discovery doc + JSON schemas
src/facilitator.ts           x402 facilitator selection: PayAI (default) / optional Coinbase CDP (WebCrypto JWT auth)
SKILL.md                     Agent Skill (npx skills add viper402dev/viper402)
src/durable/rateLimiter.ts   RateLimiterDO (checkAndIncrement / checkNonce)
src/services/preflight.ts    Solana RPC + Jupiter parallel risk & quote engine
src/services/batchPreflight.ts  /v1/batch-preflight: up to 10 mints, bounded concurrency, per-mint error isolation
src/services/holderRisk.ts   /v1/holder-risk: owner resolution, LP / protocol / PDA labeling, concentration scoring
src/services/simulateTx.ts   /v1/simulate-tx: wire decoder (legacy + v0, ALTs), drainer / takeover inspection, mainnet simulation diff, scoring
src/services/basePreflight.ts  /v1/base/preflight: GoPlus + Honeypot.is + DexScreener (parallel, 4.5s timeouts), Base ERC-20 scoring
src/services/swapBuilder.ts  Jupiter swap build + simulateTransaction via the configured RPC
src/services/cache.ts        caches.default wrapper
src/services/limiter.ts      client IP + DO helpers
src/services/upstream.ts     fetch/RPC helpers with timeouts
mcp-server/                  viper402-mcp (stdio MCP server; the hosted /mcp endpoint lives in src/mcpHttp.ts)
sdk/                         viper402-sdk (zero-dependency TypeScript client + agent framework adapters)
wrangler.jsonc, deploy-cf.sh
```

## Deploy (Cloudflare Workers, Free plan is enough)
```bash
export CLOUDFLARE_API_TOKEN=...           # Cloudflare API token (or run: npx wrangler login)
./deploy-cf.sh                            # prompts for SOLANA_RPC_URL (hidden), optional Helius key, public SOLANA_PAY_TO
```
Manual equivalent:
```bash
npm ci
npx wrangler secret put SOLANA_RPC_URL     # any standard RPC (Alchemy/QuickNode/Shyft/...); Helius key optional
npx wrangler deploy --var SOLANA_PAY_TO:<PUBLIC_ADDRESS>
```
Custom domain: api.viper402.dev is enabled in wrangler.jsonc (custom_domain route on the viper402.dev zone).

## Local dev
```bash
npm ci
cp .dev.vars.example .dev.vars   # add SOLANA_RPC_URL (or optional HELIUS_API_KEY)
npx wrangler dev                 # http://localhost:8787
```

## Examples
```bash
curl -s https://api.viper402.dev/health
curl -s https://api.viper402.dev/.well-known/x402 | jq
curl -s -X POST https://api.viper402.dev/v1/preflight -H 'content-type: application/json' \
  -d '{"mint":"JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN","amountSol":1,"side":"buy"}' | jq
curl -s -X POST https://api.viper402.dev/v1/batch-preflight -H 'content-type: application/json' \
  -d '{"mints":["JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN","DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"],"amountSol":1}' | jq
curl -s -X POST https://api.viper402.dev/v1/holder-risk -H 'content-type: application/json' \
  -d '{"mint":"DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"}' | jq
curl -s -X POST https://api.viper402.dev/v1/simulate-tx -H 'content-type: application/json' \
  -d '{"transaction":"<base64 unsigned tx>","maxSolOut":0.5}' | jq   # signer, expectedProgramIds optional
curl -s -X POST https://api.viper402.dev/v1/base/preflight -H 'content-type: application/json' -H 'X-Viper402-Free-Tier: 1' \
  -d '{"address":"0x940181a94A35A4569E4529A3CDfB74e38FD98631","amountUsd":500}' | jq   # Base ERC-20 (AERO); alias: token
curl -s -X POST https://api.viper402.dev/v1/build-safe-swap -H 'content-type: application/json' \
  -d '{"userPublicKey":"<WALLET>","inputMint":"So11111111111111111111111111111111111111112","outputMint":"JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN","amountLamports":"100000000"}' | jq
```

## Agent Skill (Claude Code / Cursor / OpenClaw / any skills-compatible agent)

```bash
npx skills add viper402dev/viper402
```

Installs [`SKILL.md`](SKILL.md), which teaches the agent to run a Viper402 preflight before any Solana swap and never to sign a swap whose verdict is `BLOCK` (or to build swaps through `/v1/build-safe-swap`, which fails closed with HTTP 422).

## MCP (Claude Code / Cursor / elizaOS)

### Hosted remote MCP (zero install, Streamable HTTP)

Point any remote MCP client at **https://api.viper402.dev/mcp** (also reachable at **https://viper402.dev/mcp**). Nothing to install or run locally; it exposes the same six tools as `viper402-mcp`.

```json
{
  "mcpServers": {
    "viper402": {
      "url": "https://api.viper402.dev/mcp"
    }
  }
}
```

```bash
claude mcp add --transport http viper402 https://api.viper402.dev/mcp
```

- `initialize`, `ping` and `tools/list` are free.
- `tools/call` automatically uses the 15 free calls/day per IP free tier. No API key or wallet is needed.
- When the daily free tier is used up, the hosted endpoint returns payment instructions instead of charging. For more calls, pay per call with x402 V2 USDC on Solana or Base through the [REST API](https://api.viper402.dev/.well-known/x402), or run the local stdio MCP below with `SOLANA_PRIVATE_KEY` set.
- Discovery: [`https://api.viper402.dev/.well-known/mcp.json`](https://api.viper402.dev/.well-known/mcp.json) (also at [`https://viper402.dev/.well-known/mcp.json`](https://viper402.dev/.well-known/mcp.json)) lists the endpoints, transport, protocol versions, tools and free tier.

### Local stdio MCP (`npx`)

```bash
claude mcp add viper402 -e VIPER402_API_URL=https://api.viper402.dev -e SOLANA_PRIVATE_KEY=... -- npx -y viper402-mcp
```
Tools: `preflight_token` ($0.01), `batch_preflight_tokens` ($0.04, up to 10 mints), `holder_risk` ($0.025), `simulate_tx` ($0.02, pre-sign firewall), `build_safe_swap` ($0.015) and `base_preflight_token` ($0.01, Base ERC-20). Live on npm: [`viper402-mcp`](https://www.npmjs.com/package/viper402-mcp) (`npx -y viper402-mcp`). Source: https://github.com/viper402dev/viper402. See mcp-server/README.md; to run from source: cd mcp-server && npm ci && npm run build && node dist/index.js

## Try it on Glama

[![viper402dev/viper402 MCP server](https://glama.ai/mcp/servers/viper402dev/viper402/badges/score.svg)](https://glama.ai/mcp/servers/viper402dev/viper402)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-viper402dev-viper402-bf8f42bd/badge.svg)](https://www.tensorblock.co/mcp/servers/github-viper402dev-viper402-bf8f42bd)
[![x402-list](https://x402-list.com/badge/viper402.svg)](https://x402-list.com/services/viper402)
[![mcptry](https://mcptry.com/badge/dev.viper402/viper402-mcp)](https://mcptry.com/servers/dev.viper402/viper402-mcp)

Viper402 is listed in the [Glama MCP directory](https://glama.ai/mcp/servers). There you can:

- browse the server's tools and check its quality score
- test the server online using [MCP Inspector](https://glama.ai/mcp/inspector)

## TypeScript SDK

```bash
npm i viper402-sdk
```

```ts
import { Viper402Client } from "viper402-sdk";
const viper = new Viper402Client(); // free tier; pass { fetch: wrapFetchWithPayment(...) } from @x402/fetch to pay in USDC
const r = await viper.batchPreflight({ mints: ["So11111111111111111111111111111111111111112", "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So"] });
const h = await viper.holderRisk("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"); // h.concentration.top10EoaPct, h.lp.totalLpPct, h.whales
const fw = await viper.simulateTx({ transaction: unsignedTxBase64, maxSolOut: 0.5 }); // never sign when fw.verdict === "BLOCK"
const b = await viper.basePreflight({ address: "0x940181a94A35A4569E4529A3CDfB74e38FD98631", amountUsd: 500 }); // Base ERC-20: b.verdict, b.taxes, b.liquidity
```

[`viper402-sdk`](https://www.npmjs.com/package/viper402-sdk) has zero runtime dependencies and exposes `preflight`, `batchPreflight`, `holderRisk`, `simulateTx`, `buildSafeSwap`, `basePreflight` and `health`, plus `createViper402Tools` (`viper402-sdk/tools`, for Solana Agent Kit / Vercel AI SDK / LangChain) and `createViper402ElizaPlugin` (`viper402-sdk/eliza`). See sdk/README.md.

## Integrations

- [Coinbase AgentKit on Base](examples/coinbase-agentkit): a runnable example that registers Viper402's Base preflight (`POST /v1/base/preflight`) as a Coinbase AgentKit action, so an agent checks each Base token before buying and refuses any token with a `BLOCK` verdict. It runs against the live API on the free tier and needs no wallet private key.
- [Solana Agent Kit](examples/solana-agent-kit): a runnable example that registers Viper402's Solana and Base preflight checks (`POST /v1/preflight`, `POST /v1/base/preflight`) as a Solana Agent Kit plugin, so an agent checks each token before buying and refuses any token with a `BLOCK` verdict. It runs against the live API on the free tier and needs no wallet private key or LLM API key.
- [Vercel AI SDK](examples/vercel-ai-sdk): a runnable example that registers Viper402's Solana and Base preflight checks as Vercel AI SDK tools and runs them through `generateText()` with a scripted mock model, so an agent checks each token before buying and refuses any token with a `BLOCK` verdict. It runs against the live API on the free tier and needs no wallet or LLM API key.
- [LangChain](examples/langchain): a runnable example that registers Viper402's Solana and Base preflight checks as LangChain `DynamicStructuredTool`s and runs them inside a `createAgent()` agent with a fake tool-calling model, so an agent checks each token before buying and refuses any token with a `BLOCK` verdict. It runs against the live API on the free tier and needs no wallet or LLM API key.
- [ElizaOS](examples/elizaos): a runnable example that registers the Viper402 ElizaOS plugin (`viper402-sdk/eliza`) on an ElizaOS `AgentRuntime`, so an agent checks each token before buying and refuses any token with a `BLOCK` verdict. It runs against the live API on the free tier and needs no wallet, database, or LLM API key.

## Coinbase CDP Facilitator (optional)

PayAI stays the default. Nothing changes until CDP credentials are set. With them, the Worker settles through
Coinbase's CDP Facilitator (`https://api.cdp.coinbase.com/platform/v2/x402`), so Coinbase's x402 Bazaar / Agentic
Market can index the paid routes after their first settlement, and PayAI remains a failover.

1. Create a Secret API key at https://portal.cdp.coinbase.com (Ed25519, the default, or ECDSA both work).
2. Store it as Worker secrets (never commit it):

```bash
npx wrangler secret put CDP_API_KEY_ID       # the key id / name shown by the CDP portal
npx wrangler secret put CDP_API_KEY_SECRET   # the private key (base64 Ed25519, or the PEM for ECDSA)
```

Secrets take effect immediately; no redeploy is needed. To check, `GET /health` reports `"facilitator": "dual"`.

`FACILITATOR_PROVIDER` (optional var) picks the mode:

| Value | Facilitators (in precedence order) |
|---|---|
| unset, no CDP keys | `payai` (default, same as before) |
| unset, both CDP keys set | `dual`: CDP first, PayAI failover |
| `payai` | PayAI only, even if CDP keys are set |
| `cdp` | CDP only |
| `dual` | CDP first, PayAI failover |

`cdp` or `dual` without both keys falls back to PayAI with a warning. In `dual`, CDP handles verify + settle for Solana
`exact` USDC whenever its `/supported` lists it. PayAI only takes over if CDP is unreachable or rejects the key when the isolate
starts, so a bad key never takes the paywall down. CDP auth is a per-request JWT (EdDSA or ES256, 120 s, bound to
`METHOD host/path`, same as `@coinbase/cdp-sdk`'s `createCdpFacilitatorClient`) and is implemented with WebCrypto in
`src/facilitator.ts`, so the Worker bundle gets no extra dependency. To roll back, run `npx wrangler secret delete CDP_API_KEY_ID`
or set `FACILITATOR_PROVIDER=payai`.

## Notes
- Cold calls run three upstream branches in parallel, each capped by PREFLIGHT_BUDGET_MS; cache hits are typically well under 100ms.
- /v1/simulate-tx is fail-closed: it decodes the wire transaction itself (legacy and v0; Address Lookup Tables resolved with one getMultipleAccounts), statically inspects every top-level instruction (System Assign / AssignWithSeed => SYSTEM_ASSIGN_OWNER, SPL & Token-2022 SetAuthority => SPL_SET_AUTHORITY, Approve / ApproveChecked => SPL_DELEGATE_APPROVAL (BLOCK unless the delegate is a labeled program and the amount is bounded), CloseAccount to a non-signer => SPL_CLOSE_ACCOUNT_FOREIGN_DEST, Burn => SPL_BURN, BPF loader SetAuthority, nonce / stake authorize), then runs pre-state getMultipleAccounts and simulateTransaction (sigVerify false, replaceRecentBlockhash true, accounts diff) in parallel to compute the signer's exact SOL delta and token-account deltas and to catch CPI-level takeovers (SIGNER_OWNER_CHANGED, TOKEN_ACCOUNT_OWNER_CHANGED, TOKEN_CLOSE_AUTHORITY_CHANGED, SOL_BALANCE_DRAIN). Any simulation error (including RPC-level tx rejections) => SIMULATION_FAILED => BLOCK; RPC transport failures return 502 (not charged). Invalid base64, undecodable or >1232-byte transactions return 400 (not charged).
- /v1/holder-risk scores EOA (wallet) concentration only: token accounts owned by recognized DEX/AMM/bonding-curve programs and authorities (Raydium, Orca, Meteora, Pump.fun/PumpSwap, Moonshot, Lifinity, Phoenix, OpenBook, Kamino, Sanctum), protocol programs (Jupiter, Kamino Lend, marginfi, Drift, Marinade, SPL stake pools, Wormhole, Streamflow, Squads) or unrecognized off-curve PDAs are excluded and reported separately (raw topN metrics include everything). Issuer stablecoins (USDC/USDT/PYUSD/USDS), verified LSTs (mSOL/jitoSOL/bSOL) and native wSOL are not false-positived. Run `npm test` for the unit tests.
- The creation-slot bundle check is decisive only for young tokens (<1000 signatures); mature tokens get BUNDLE_SCAN_SKIPPED_MATURE.
- RPC selection: SOLANA_RPC_URL (any standard provider) > HELIUS_API_KEY (builds the Helius URL) > free PublicNode RPC (keyless fallback). api.mainnet-beta.solana.com returns HTTP 403 to Cloudflare Workers, and PublicNode refuses getTokenLargestAccounts / getTokenSupply, so holder concentration shows HOLDER_SCAN_UNAVAILABLE there. Set SOLANA_RPC_URL to a free-tier Alchemy/QuickNode/Shyft URL for full results.
- Helius-only APIs (DAS getAsset, getPriorityFeeEstimate) are used only when the RPC is Helius. Otherwise: mutable metadata comes from Token-2022 metadata extensions or the Metaplex metadata PDA, and priority fees from getRecentPrioritizationFees (~75th percentile, clamped 10k-250k micro-lamports).
- lite-api.jup.ag is Jupiter's free tier; set JUPITER_API_URL=https://api.jup.ag/swap/v1 + secret JUPITER_API_KEY for higher limits.

## Base ERC-20 preflight (`POST /v1/base/preflight`, $0.01)

- Request: `{"address":"0x<40 hex>","amountUsd"?:number}` (`token` is accepted as an alias). Invalid addresses return 400 `INVALID_ADDRESS` (never settled).
- Sources fetched in parallel (4.5 s timeout each, 15 s edge cache): GoPlus Security `token_security/8453`, Honeypot.is `v2/IsHoneypot?chainID=8453`, DexScreener `latest/dex/tokens` filtered to `chainId == "base"`.
- **BLOCK**: confirmed honeypot (GoPlus or Honeypot.is), `cannot_sell_all`, `owner_change_balance`, `selfdestruct`, `cannot_buy`, buy or sell tax >= 15% (max of both sources), Base DEX liquidity < $1,000 (non-canonical), or an address no source recognizes (`TOKEN_NOT_FOUND`).
- **CAUTION**: upgradeable proxy, mintable, transfer-pausable, blacklist, unverified source, hidden owner / reclaimable ownership, modifiable tax, moderate tax (3-15%), liquidity < $25k, top-10 EOA holder concentration > 40% (contracts, LP pairs, locked and burn addresses excluded), pair < 24h old, est. price impact >= 5% for `amountUsd`, or incomplete upstream coverage.
- Canonical Base assets (USDC, WETH, cbBTC, USDbC, DAI, cbETH, wstETH, EURC) keep issuer controls as notes instead of flags, so USDC's proxy / blacklist doesn't trip CAUTION.
- GoPlus (code 4029) and DexScreener / GeckoTerminal (Cloudflare 1015) throttle shared Cloudflare Worker egress IPs. The Worker retries GoPlus once, falls back DexScreener -> DexScreener chain endpoint -> GeckoTerminal, and serves a last-good copy (< 1 h, status "stale") before degrading to INCOMPLETE_COVERAGE. Set the optional Wrangler secrets GOPLUS_APP_KEY / GOPLUS_APP_SECRET to use authenticated GoPlus access.
- If both GoPlus and Honeypot.is are unavailable the call returns 502 (not charged) instead of an empty verdict.
- Response: `{ verdict, riskScore, chain: "base", address, token, flags, notes, taxes, contract, liquidity, holders, execution, sources, latencyMs, cached }`.
