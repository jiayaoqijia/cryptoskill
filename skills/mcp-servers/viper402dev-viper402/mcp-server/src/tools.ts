import type { ToolDef, ToolResult } from "./rpc.js";

/** Tiny schema-driven validator for the JSON Schemas below (no runtime deps). */
type Prop =
  | { type: "string"; description?: string; pattern?: string; minLength?: number; maxLength?: number; enum?: string[] }
  | { type: "number"; description?: string; exclusiveMinimum?: number }
  | { type: "array"; description?: string; items: Prop; minItems?: number; maxItems?: number };
interface ObjSchema { type: "object"; properties: Record<string, Prop>; required: string[]; additionalProperties: false }

function checkValue(path: string, v: unknown, p: Prop): string | null {
  if (p.type === "string") {
    if (typeof v !== "string") return path + " must be a string";
    if (p.minLength !== undefined && v.length < p.minLength) return path + " is too short";
    if (p.maxLength !== undefined && v.length > p.maxLength) return path + " is too long";
    if (p.pattern && !new RegExp(p.pattern).test(v)) return path + " has an invalid format" + (p.description ? " (" + p.description + ")" : "");
    if (p.enum && !p.enum.includes(v)) return path + " must be one of " + p.enum.join(", ");
    return null;
  }
  if (p.type === "number") {
    if (typeof v !== "number" || !Number.isFinite(v)) return path + " must be a finite number";
    if (p.exclusiveMinimum !== undefined && !(v > p.exclusiveMinimum)) return path + " must be > " + p.exclusiveMinimum;
    return null;
  }
  if (!Array.isArray(v)) return path + " must be an array";
  if (p.minItems !== undefined && v.length < p.minItems) return path + " needs at least " + p.minItems + " item(s)";
  if (p.maxItems !== undefined && v.length > p.maxItems) return path + " allows at most " + p.maxItems + " item(s)";
  for (let i = 0; i < v.length; i++) { const e = checkValue(path + "[" + i + "]", v[i], p.items); if (e) return e; }
  return null;
}

export function validateAgainst(schema: ObjSchema, args: Record<string, unknown>): string | null {
  for (const k of schema.required) if (args[k] === undefined) return k + " is required";
  for (const [k, v] of Object.entries(args)) {
    const p = schema.properties[k];
    if (!p) return "unknown argument " + k;
    if (v === undefined) continue;
    const e = checkValue(k, v, p);
    if (e) return e;
  }
  return null;
}

const B58 = "^[1-9A-HJ-NP-Za-km-z]{32,44}$";
const EVM = "^0x[0-9a-fA-F]{40}$";
const addr = (description: string): Prop => ({ type: "string", pattern: B58, description });
const amountSol: Prop = { type: "number", exclusiveMinimum: 0, description: "Trade size in SOL used for the quote (default 1.0)" };
const side: Prop = { type: "string", enum: ["buy", "sell"], description: "Trade direction (default buy)" };
const READ_ONLY = { readOnlyHint: true, openWorldHint: true };

export type Caller = (path: string, body: Record<string, unknown>) => Promise<ToolResult>;

interface Spec { name: string; title: string; description: string; path: string; schema: ObjSchema }

const SPECS: Spec[] = [
  {
    name: "preflight_token",
    title: "Solana token preflight safety check",
    description: "Before buying or selling a Solana token, get a SAFE/CAUTION/BLOCK verdict, risk score and flags (mint/freeze authority, Token-2022 extensions, holder concentration, launch bundles), plus live Jupiter price impact, recommended slippage and priority fee. Costs $0.01 USDC per call via x402 (15 free/day).",
    path: "/v1/preflight",
    schema: { type: "object", properties: { mint: addr("SPL or Token-2022 mint address (base58)"), amountSol, side }, required: ["mint"], additionalProperties: false },
  },
  {
    name: "batch_preflight_tokens",
    title: "Batch Solana token preflight (up to 10 mints)",
    description: "Preflight a whole watchlist in one call: returns a SAFE/CAUTION/BLOCK verdict, risk score, flags and execution hints for each of 1-10 Solana mints (duplicates removed), plus safeCount/cautionCount/blockCount/errorCount totals. A mint that fails is reported with verdict ERROR without failing the batch. Costs $0.04 USDC per call via x402 (counts as 1 of the 15 free calls/day).",
    path: "/v1/batch-preflight",
    schema: { type: "object", properties: { mints: { type: "array", items: addr("SPL or Token-2022 mint address (base58)"), minItems: 1, maxItems: 10, description: "1 to 10 SPL or Token-2022 mint addresses" }, amountSol, side }, required: ["mints"], additionalProperties: false },
  },
  {
    name: "holder_risk",
    title: "Solana top-holder, whale & LP concentration risk",
    description: "Who really holds a Solana token: resolves the top 20 holders on-chain, labels DEX pools / bonding curves / protocol vaults (Raydium, Orca, Meteora, Pump.fun, Jupiter, Kamino...) so they aren't counted as whales, and returns top1/5/10/20 concentration (raw and EOA-only), HHI, whale counts (>2/5/10% of supply), LP share, the top 10 holders and a SAFE/CAUTION/BLOCK verdict with flags. Costs $0.025 USDC per call via x402 (counts as 1 of the 15 free calls/day).",
    path: "/v1/holder-risk",
    schema: { type: "object", properties: { mint: addr("SPL or Token-2022 mint address (base58)") }, required: ["mint"], additionalProperties: false },
  },
  {
    name: "simulate_tx",
    title: "Pre-sign Solana transaction firewall (fail-closed)",
    description: "Call this BEFORE signing any Solana transaction. Decodes the base64 unsigned / partially-signed tx (legacy or v0, lookup tables resolved), flags wallet-drainer and takeover instructions (System Assign, SPL SetAuthority, token delegate approvals, CloseAccount to a foreign destination, burns, unknown or unexpected programs), simulates it on Solana mainnet and returns the signer's exact SOL and token balance changes with a SAFE/CAUTION/BLOCK verdict. Any simulation error returns BLOCK. Never sign a BLOCK transaction. Costs $0.02 USDC per call via x402 (counts as 1 of the 15 free calls/day).",
    path: "/v1/simulate-tx",
    schema: {
      type: "object",
      properties: {
        transaction: { type: "string", minLength: 4, maxLength: 4096, description: "Base64-encoded unsigned or partially-signed Solana transaction (legacy or v0)" },
        signer: addr("Wallet to evaluate impact for (default: fee payer)"),
        expectedProgramIds: { type: "array", items: addr("Program id (base58)"), maxItems: 64, description: "Programs you expect the tx to invoke; any other program except ComputeBudget / Memo => UNEXPECTED_PROGRAM (BLOCK)" },
        maxSolOut: { type: "number", exclusiveMinimum: 0, description: "Max SOL the signer may lose in simulation; above it => EXCEEDS_MAX_SOL_OUT (BLOCK)" },
      },
      required: ["transaction"],
      additionalProperties: false,
    },
  },
  {
    name: "build_safe_swap",
    title: "Build a preflight-gated, simulated Jupiter swap",
    description: "Runs the safety gate (refuses BLOCK tokens), builds a Jupiter swap with computed slippage and priority fee, simulates it, and returns an UNSIGNED base64 transaction for your wallet to sign and send. Costs $0.015 USDC per call via x402.",
    path: "/v1/build-safe-swap",
    schema: {
      type: "object",
      properties: {
        userPublicKey: addr("Wallet that will sign and pay for the swap"),
        inputMint: addr("Mint being sold (So11111111111111111111111111111111111111112 for SOL)"),
        outputMint: addr("Mint being bought"),
        amountLamports: { type: "string", pattern: "^[1-9][0-9]{0,19}$", description: "Input amount in base units (lamports for SOL)" },
      },
      required: ["userPublicKey", "inputMint", "outputMint", "amountLamports"],
      additionalProperties: false,
    },
  },
  {
    name: "base_preflight_token",
    title: "Base ERC-20 token preflight safety check",
    description: "Before buying or selling a Base (eip155:8453) ERC-20 token, get a SAFE/CAUTION/BLOCK verdict and 0-100 risk score from GoPlus contract permissions (honeypot, buy/sell tax, proxy, mintable, blacklist, pausable, owner balance control, selfdestruct), Honeypot.is live buy/sell simulation and DexScreener Base liquidity, plus holder concentration and an optional price-impact / slippage hint for amountUsd. Never buy BLOCK. Costs $0.01 USDC per call via x402 (15 free/day).",
    path: "/v1/base/preflight",
    schema: {
      type: "object",
      properties: {
        address: { type: "string", pattern: EVM, description: "Base ERC-20 contract address (0x + 40 hex characters)" },
        amountUsd: { type: "number", exclusiveMinimum: 0, description: "Optional intended trade size in USD for the price-impact estimate" },
      },
      required: ["address"],
      additionalProperties: false,
    },
  },
];

export function buildTools(call: Caller): ToolDef[] {
  return SPECS.map((s) => ({
    name: s.name,
    title: s.title,
    description: s.description,
    inputSchema: s.schema as unknown as Record<string, unknown>,
    annotations: READ_ONLY,
    validate: (args) => validateAgainst(s.schema, args),
    run: (args) => call(s.path, args),
  }));
}
