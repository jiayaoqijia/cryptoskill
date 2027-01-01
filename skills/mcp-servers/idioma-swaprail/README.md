# SwapRail

**Public address (v0.6.6):** The canonical public URL is https://swaprail.txguard.app. The previous URL https://swaprail.aiutino-sfida.workers.dev still works with the same service, prices, and credits. TxGuard is at https://txguard.app; https://txguard.aiutino-sfida.workers.dev also still works.

Non-custodial best-price token swaps and micro-priced **x402 v2** DeFi endpoints on 10 EVM chains, for people and AI agents. **Remote MCP server, REST API, x402 v2 provider, and web app. No account, no API key.**

- Web app (Base): https://swaprail.txguard.app
- **MCP endpoint (Streamable HTTP):** `https://swaprail.txguard.app/mcp`
- **x402 v2 Discovery & Guide:** https://swaprail.txguard.app/.well-known/x402 · https://swaprail.txguard.app/x402
- **OpenAPI 3.1:** https://swaprail.txguard.app/openapi.json
- **APIs.json 0.18:** https://swaprail.txguard.app/apis.json
- **Agent docs & skill:** https://swaprail.txguard.app/llms.txt · https://swaprail.txguard.app/skill.md
- **Official MCP Registry:** `dev.workers.aiutino-sfida.swaprail/swaprail`
- **Companion Pre-Sign Firewall:** [TxGuard](https://txguard.app) (live Cloudflare Service Binding)

## 1-Click MCP Install

- **Cursor:** [Install SwapRail in Cursor](cursor://anysphere.cursor-deeplink/mcp/install?name=swaprail&config=eyJ1cmwiOiJodHRwczovL3N3YXByYWlsLnR4Z3VhcmQuYXBwL21jcCJ9)
- **VS Code:** [Install SwapRail in VS Code](vscode:mcp/install?%7B%22name%22%3A%22swaprail%22%2C%22type%22%3A%22http%22%2C%22url%22%3A%22https%3A%2F%2Fswaprail.txguard.app%2Fmcp%22%7D)
- **Claude Code:** `claude mcp add --transport http swaprail https://swaprail.txguard.app/mcp`

Or add to your `mcpServers` JSON config (see [llms-install.md](llms-install.md)).

## x402 v2 Micro-Priced Endpoints (Base USDC, Pay-After-Success)

| Endpoint | Price (Base USDC) | What You Get |
|---|---|---|
| `POST /v1/token-price` | **$0.002** (`2000`) | Multi-chain live DEX spot price + DeFiLlama USD value + liquidity & price-impact check across 10 EVM chains |
| `POST /v1/pro-quote` | **$0.002** (`2000`) | Best-route swap quote + automatic live TxGuard safety verdict + gas USD & slippage guidance in one call |
| `POST /v1/safe-build` | **$0.005** (`5000`) | Unsigned swap calldata (0.15% fee) + live TxGuard pre-sign tx simulation & honeypot verdict; **omits `unsignedTx` if `BLOCK`** |

- **Network:** Base (`eip155:8453`) · **Asset:** USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`
- **PayTo:** `0xf6C8EdA067CAd4784F1DfB0bf17498795D6C3D60` · **Facilitator:** `https://api.cdp.coinbase.com/platform/v2/x402` (Coinbase CDP, primary; PayAI `https://facilitator.payai.network` as fallback)
- **Guarantee:** Pay-after-success (verify -> compute -> settle). Never charged if computation fails.

## MCP Tools

| Tool | Pricing | Output |
|---|---|---|
| `swap_quote` | Free | Best aggregated `amountOut` (net of 0.15% fee), USD values, gas estimate, router, optional TxGuard `precheck` |
| `swap_build` | Free | Unsigned `tx` `{from, to, data, value}`, ERC-20 `approval`, optional TxGuard `precheck` |
| `swap_chains` | Free | All 10 supported EVM chains with `chainId`, `nativeSymbol`, canonical USDC, and fee bps |
| `swap_token_price` | $0.002 x402 | Multi-chain DEX spot price + DeFiLlama USD + liquidity/impact check |
| `swap_pro_quote` | $0.002 x402 | Best-route quote + live TxGuard safety verdict + slippage guidance |
| `swap_safe_build` | $0.005 x402 | Unsigned swap calldata + live TxGuard simulation & honeypot check (omits `unsignedTx` on `BLOCK`) |

## Free REST API
- `GET/POST /v1/quote?chain=base&tokenIn=native&tokenOut=<address>&amountIn=<wei>&precheck=true`
- `POST /v1/build` JSON `{chain, tokenIn, tokenOut, amountIn, sender, recipient?, slippageBps?, precheck?}`
- `GET /v1/chains` · `GET /v1/info` · `GET /v1/pricing` · `GET /health`
- `GET /.well-known/x402` · `GET /x402` · `GET /openapi.json` · `GET /apis.json`

Supported chains: `base`, `arbitrum`, `ethereum`, `optimism`, `polygon`, `bsc`, `avalanche`, `linea`, `scroll`, `zksync`.

## Local Run & Tests
```bash
npm test
node stdio.mjs
```

## Fees & Custody
SwapRail is strictly non-custodial. A **0.15%** (`15 bps`) service fee on the swap output is taken on-chain inside the aggregator router only when a swap executes. Free endpoints require no payment; paid x402 endpoints settle micro-fees in Base USDC only after successful computation.


### v0.4.0 High-Volume Micro-Endpoints & A2A

- `POST /v1/encode-call` (**$0.001 USDC** on Base): Deterministic <50ms EVM ABI calldata encoder (`erc20_approve`, `erc20_revoke`, `erc20_transfer`, `weth_wrap`, `weth_unwrap`, `permit2_approve`, `erc721_setApprovalForAll`, or `custom` signature + typed args).
- `POST /v1/token-prices` (**$0.005 USDC** on Base): Batch live USD + DEX spot prices & 24h change for up to 20 ERC-20 tokens across 10 EVM chains.
- `POST /a2a`: Full A2A JSON-RPC 2.0 + Google A2A x402 Extension `v0.1` across all 8 skills.
- `GET /docs`: Interactive HTML docs with `@x402/fetch` JS, Python `x402`, `curl`, MCP, and A2A snippets.

## Prepaid x402 Credit Pass (Zero Per-Call Signing)

| `POST /v1/starter-pass` | $0.10 USDC | — | Mint or top up 50-credit Starter Pass (`srk_...`, 90-day TTL, `x402-fetch` v1 compatible) |
Buy **600 credits for $1.00 USDC on Base** (90-day TTL) via `POST /v1/credit-pass`. After x402 settlement, you receive a `srk_...` bearer key usable across all 5 micro-endpoints via `X-SwapRail-Key: srk_...` or `Authorization: Bearer srk_...`:

| Endpoint | Per-Call x402 | Credit Pass Cost |
| --- | --- | --- |
| `POST /v1/encode-call` | $0.001 USDC | 1 credit |
| `POST /v1/token-price` | $0.002 USDC | 2 credits |
| `POST /v1/pro-quote` | $0.002 USDC | 2 credits |
| `POST /v1/token-prices` | $0.005 USDC | 5 credits |
| `POST /v1/safe-build` | $0.005 USDC | 5 credits |
| `POST /v1/credit-pass` | $1.00 USDC | Mint / top up +600 credits (90-day TTL) |

Check remaining balance anytime via `GET /v1/credit-balance` with `X-SwapRail-Key: srk_...`. Credits are deducted only after successful computation; invalid/expired/insufficient keys fall back cleanly to HTTP 402.

## Install Agent Skills (`skills.sh`) & Framework Adapters

```bash
npx skills add idioma/swaprail
```

Includes 3 ready-to-run skills (`swaprail-safe-swap`, `swaprail-token-prices`, `swaprail-encode-call`) plus drop-in TypeScript adapters supporting both x402 v2 and Credit Pass (`X-SwapRail-Key`):
- **Coinbase AgentKit:** `adapters/agentkit-swaprail-provider.ts`
- **Vercel AI SDK:** `adapters/vercel-ai-swaprail.ts`

## Batch calldata encoding and free validation (v0.6.6)

- POST https://swaprail.txguard.app/v1/encode-validate validates a single request or a batch for free and returns the exact price. It does not return calldata.
- POST https://swaprail.txguard.app/v1/encode-call costs 0.001 USDC (1 credit) for one call, or 0.003 USDC (3 credits) for 2-10 calls sent together in `calls`.
- Example: {"chain":"base","calls":[{"op":"erc20_revoke","token":"0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913","spender":"0x6131B5fae19EA4f9D964eAc0408E4408b66337b5"},{"op":"erc20_approve","token":"0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913","spender":"0x6131B5fae19EA4f9D964eAc0408E4408b66337b5","amount":"1000000"}]}
- MCP: use free swap_encode_validate, then swap_encode_call. Paid MCP tools return standard _meta["x402/payment-required"] and accept _meta["x402/payment"].
- Official MCP client example, including free pre-sign checks on txguard.app: https://github.com/idioma/swaprail/blob/main/examples/mcp-encode-and-guard.mjs
