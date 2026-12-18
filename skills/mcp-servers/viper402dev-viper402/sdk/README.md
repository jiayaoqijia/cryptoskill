# viper402-sdk

Lightweight TypeScript client for **[Viper402](https://viper402.dev)**: x402 pre-trade token safety and safety-gated swap building for autonomous Solana agents, plus Base ERC-20 pre-trade safety.

- Zero runtime dependencies, ESM with `.d.ts` types, Node 18+ / Bun / Deno / Workers / browsers
- `preflight`, `batchPreflight`, `holderRisk`, `simulateTx` (pre-sign transaction firewall), `buildSafeSwap`, `basePreflight` (Base ERC-20 honeypot / tax / liquidity), `health`
- Bring your own payment fetch (`@x402/fetch` `wrapFetchWithPayment`) for automatic USDC x402 V2 payments
- Drop-in tool definitions for Solana Agent Kit, Vercel AI SDK and LangChain, plus an ElizaOS plugin

```bash
npm i viper402-sdk
```

## Quick start (free tier)

Without a custom `fetch`, the client opts in to the free tier (`X-Viper402-Free-Tier: 1`, 15 calls/day per IP).

```ts
import { Viper402Client } from "viper402-sdk";

const viper = new Viper402Client();
const r = await viper.preflight({ mint: "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", amountSol: 1, side: "buy" });
console.log(r.verdict, r.riskScore, r.flags); // "SAFE" 22 [...]

const batch = await viper.batchPreflight({
  mints: ["So11111111111111111111111111111111111111112", "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"],
});
console.log(batch.safeCount, batch.cautionCount, batch.blockCount);

const holders = await viper.holderRisk("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263");
console.log(holders.verdict, holders.concentration.top10EoaPct, holders.lp.totalLpPct, holders.whales);

const fw = await viper.simulateTx({ transaction: unsignedTxBase64, maxSolOut: 0.5 }); // fail-closed pre-sign firewall
if (fw.verdict === "BLOCK") throw new Error("Refusing to sign: " + fw.flags.join(", "));
```

## Paid calls with x402 (USDC on Solana)

Pass a payment-wrapped fetch. With a custom fetch the free-tier header is off by default, so the wrapper receives the HTTP 402 challenge and pays it.

```ts
import { Viper402Client } from "viper402-sdk";
import { wrapFetchWithPayment, x402Client } from "@x402/fetch";
import { ExactSvmScheme } from "@x402/svm/exact/client";
import { createKeyPairSignerFromBytes } from "@solana/kit";
import bs58 from "bs58";

const signer = await createKeyPairSignerFromBytes(bs58.decode(process.env.SOLANA_PRIVATE_KEY!));
const pay = wrapFetchWithPayment(fetch, new x402Client().register("solana:*", new ExactSvmScheme(signer)));

const viper = new Viper402Client({ fetch: pay });
const swap = await viper.buildSafeSwap({
  userPublicKey: signer.address,
  inputMint: "So11111111111111111111111111111111111111112",
  outputMint: "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
  amountLamports: 100_000_000n,
  maxRiskScore: 40,   // client-side: discard if any gated token scores higher
  slippageBps: 300,   // client-side: discard if the required slippage is higher
});
// swap.swapTransactionBase64 is unsigned and simulated: sign and send it with your wallet.
```

| Method | Endpoint | Price |
| --- | --- | --- |
| `preflight({ mint, amountSol?, side? })` | `POST /v1/preflight` | $0.01 USDC |
| `batchPreflight({ mints, amountSol?, side? })` (1-10 mints) | `POST /v1/batch-preflight` | $0.04 USDC |
| `holderRisk(mint)` | `POST /v1/holder-risk` | $0.025 USDC |
| `simulateTx(txBase64 \| { transaction, signer?, expectedProgramIds?, maxSolOut? })` | `POST /v1/simulate-tx` | $0.02 USDC |
| `buildSafeSwap({ userPublicKey, inputMint, outputMint, amountLamports, slippageBps?, maxRiskScore?, idempotencyKey? })` | `POST /v1/build-safe-swap` | $0.015 USDC |
| `basePreflight(address \| { address, amountUsd? })` (Base ERC-20) | `POST /v1/base/preflight` | $0.01 USDC |
| `health()` | `GET /health` | free |

### Options

```ts
new Viper402Client({
  baseUrl: "https://api.viper402.dev", // default
  fetch,                               // custom / payment-wrapped fetch
  freeTier: true,                      // default: true without a custom fetch, false with one
  timeoutMs: 15000,
  headers: {},
});
```

### Errors

- `Viper402PaymentRequiredError` (HTTP 402): no payment fetch, or the free tier is used up. `.paymentRequired` holds the raw x402 V2 header.
- `Viper402RiskError`: the API safety gate refused the swap (HTTP 422, token BLOCK) or a client-side `maxRiskScore` / `slippageBps` ceiling was exceeded (status 0).
- `Viper402Error`: anything else (`.status`, `.body`).

## Agent framework adapters

### Solana Agent Kit / Vercel AI SDK / LangChain

`createViper402Tools(client)` returns `{ name, description, parameters (JSON Schema), execute }` for `viper402_preflight`, `viper402_batch_preflight`, `viper402_holder_risk`, `viper402_simulate_tx`, `viper402_build_safe_swap` and `viper402_base_preflight_token` (Base ERC-20). The ElizaOS plugin adds `VIPER402_BASE_PREFLIGHT`, triggered by any 0x address in the message.

```ts
import { Viper402Client } from "viper402-sdk";
import { createViper402Tools } from "viper402-sdk/tools";
import { tool, jsonSchema } from "ai";                         // Vercel AI SDK
import { DynamicStructuredTool } from "@langchain/core/tools";  // LangChain

const defs = createViper402Tools(new Viper402Client());

const aiTools = Object.fromEntries(defs.map((t) => [t.name, tool({ description: t.description, parameters: jsonSchema(t.parameters), execute: t.execute })]));
const lcTools = defs.map((t) => new DynamicStructuredTool({ name: t.name, description: t.description, schema: t.parameters, func: async (a) => JSON.stringify(await t.execute(a)) }));
```

### ElizaOS

```ts
import { Viper402Client } from "viper402-sdk";
import { createViper402ElizaPlugin } from "viper402-sdk/eliza";

export const viper402Plugin = createViper402ElizaPlugin(new Viper402Client());
// actions: VIPER402_PREFLIGHT, VIPER402_BATCH_PREFLIGHT, VIPER402_HOLDER_RISK, VIPER402_SIMULATE_TX, VIPER402_BUILD_SAFE_SWAP
```

The plugin uses structural types, so it needs no `@elizaos/core` peer dependency. Preflight actions read mint addresses from the message text (or `options.mint` / `options.mints`); the swap action takes `options { userPublicKey, inputMint, outputMint, amountLamports }`.

## Links

- Website & live tester: https://viper402.dev
- API discovery: https://api.viper402.dev/.well-known/x402
- MCP server: `npx -y viper402-mcp`
- Source: https://github.com/viper402dev/viper402

MIT License
