import type { BasePreflightResult, HolderRiskResult, Viper402Client, PreflightResult, BatchPreflightResult, Side, SimulateTxResult } from "./index.js";

/** Minimal structural types compatible with ElizaOS (@elizaos/core) Plugin / Action, so no peer dependency is needed. */
export interface ElizaMemoryLike { content?: { text?: string; [k: string]: unknown }; [k: string]: unknown; }
export type ElizaCallback = (response: { text: string; content?: Record<string, unknown>; actions?: string[] }) => Promise<unknown> | unknown;
export interface ElizaAction {
  name: string;
  similes: string[];
  description: string;
  validate: (runtime: unknown, message: ElizaMemoryLike, state?: unknown) => Promise<boolean>;
  handler: (runtime: unknown, message: ElizaMemoryLike, state?: unknown, options?: Record<string, unknown>, callback?: ElizaCallback) => Promise<{ success: boolean; text: string; data?: unknown; error?: string }>;
  examples: { name: string; content: { text: string; actions?: string[] } }[][];
}
export interface ElizaPlugin { name: string; description: string; actions: ElizaAction[]; providers: unknown[]; evaluators: unknown[]; }

const EVM_GLOBAL = /\b0x[0-9a-fA-F]{40}\b/g;
function evmAddressesIn(message: ElizaMemoryLike, options?: Record<string, unknown>): string[] {
  if (typeof options?.address === "string") return [options.address];
  return Array.from(new Set(String(message?.content?.text ?? "").match(EVM_GLOBAL) ?? []));
}
const B58_GLOBAL = /\b[1-9A-HJ-NP-Za-km-z]{32,44}\b/g;
function mintsIn(message: ElizaMemoryLike, options?: Record<string, unknown>): string[] {
  const fromOpts = options?.mints ?? (options?.mint ? [options.mint] : undefined);
  if (Array.isArray(fromOpts)) return fromOpts.map(String);
  const text = String(message?.content?.text ?? "").replace(EVM_GLOBAL, " ");
  return Array.from(new Set(text.match(B58_GLOBAL) ?? []));
}
function sideIn(message: ElizaMemoryLike, options?: Record<string, unknown>): Side | undefined {
  const s = options?.side ?? (/\bsell\b/i.test(String(message?.content?.text ?? "")) ? "sell" : undefined);
  return s === "buy" || s === "sell" ? s : undefined;
}
function amountIn(options?: Record<string, unknown>): number | undefined {
  const n = Number(options?.amountSol);
  return Number.isFinite(n) && n > 0 ? n : undefined;
}
function short(m: string): string { return m.slice(0, 4) + "…" + m.slice(-4); }
function line(r: PreflightResult): string {
  return short(r.mint) + ": " + r.verdict + " (risk " + r.riskScore + "/100) - " + r.flags.slice(0, 6).join(", ");
}

async function respond(callback: ElizaCallback | undefined, text: string, data: unknown, action: string) {
  if (callback) await callback({ text, content: { data }, actions: [action] });
  return { success: true, text, data };
}
async function fail(callback: ElizaCallback | undefined, e: unknown, action: string) {
  const error = e instanceof Error ? e.message : String(e);
  if (callback) await callback({ text: "Viper402 error: " + error, actions: [action] });
  return { success: false, text: "Viper402 error: " + error, error };
}

const B64_TX = /[A-Za-z0-9+/]{120,}={0,2}/;
function txIn(message: ElizaMemoryLike, options?: Record<string, unknown>): string | undefined {
  if (typeof options?.transaction === "string") return options.transaction;
  const m = String(message?.content?.text ?? "").match(B64_TX);
  return m ? m[0] : undefined;
}

/** ElizaOS plugin with VIPER402_PREFLIGHT, VIPER402_BATCH_PREFLIGHT, VIPER402_HOLDER_RISK, VIPER402_SIMULATE_TX, VIPER402_BUILD_SAFE_SWAP and VIPER402_BASE_PREFLIGHT actions. */
export function createViper402ElizaPlugin(client: Viper402Client): ElizaPlugin {
  const preflight: ElizaAction = {
    name: "VIPER402_PREFLIGHT",
    similes: ["CHECK_TOKEN_SAFETY", "RUG_CHECK", "TOKEN_PREFLIGHT", "IS_TOKEN_SAFE"],
    description: "Check whether a Solana token is safe to trade (SAFE / CAUTION / BLOCK) before buying or selling it.",
    validate: async (_r, message, _s) => mintsIn(message).length >= 1,
    handler: async (_r, message, _s, options, callback) => {
      try {
        const [mint] = mintsIn(message, options);
        if (!mint) return fail(callback, new Error("no Solana mint address found in the message"), "VIPER402_PREFLIGHT");
        const r = await client.preflight({ mint, side: sideIn(message, options), amountSol: amountIn(options) });
        return respond(callback, line(r), r, "VIPER402_PREFLIGHT");
      } catch (e) { return fail(callback, e, "VIPER402_PREFLIGHT"); }
    },
    examples: [[
      { name: "{{user1}}", content: { text: "Is JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN safe to buy?" } },
      { name: "{{agent}}", content: { text: "Running a Viper402 preflight on that mint.", actions: ["VIPER402_PREFLIGHT"] } },
    ]],
  };
  const holders: ElizaAction = {
    name: "VIPER402_HOLDER_RISK",
    similes: ["CHECK_HOLDERS", "WHALE_CHECK", "HOLDER_CONCENTRATION", "TOP_HOLDERS"],
    description: "Check a Solana token's top-holder, whale and LP concentration (DEX pools excluded) with a SAFE / CAUTION / BLOCK verdict.",
    validate: async (_r, message, _s) => mintsIn(message).length >= 1,
    handler: async (_r, message, _s, options, callback) => {
      try {
        const [mint] = mintsIn(message, options);
        if (!mint) return fail(callback, new Error("no Solana mint address found in the message"), "VIPER402_HOLDER_RISK");
        const r: HolderRiskResult = await client.holderRisk(mint);
        const c = r.concentration;
        const text = short(r.mint) + ": " + r.verdict + " (holder risk " + r.riskScore + "/100) - top10 EOA " + (c.top10EoaPct ?? "n/a") + "%, top1 EOA " + (c.top1EoaPct ?? "n/a") + "%, LP " + r.lp.totalLpPct + "%, whales >5%: " + r.whales.eoaOver5Pct + (r.flags.length ? " - " + r.flags.slice(0, 5).join(", ") : "");
        return respond(callback, text, r, "VIPER402_HOLDER_RISK");
      } catch (e) { return fail(callback, e, "VIPER402_HOLDER_RISK"); }
    },
    examples: [[
      { name: "{{user1}}", content: { text: "Who holds DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263? Any whales?" } },
      { name: "{{agent}}", content: { text: "Checking holder concentration with Viper402.", actions: ["VIPER402_HOLDER_RISK"] } },
    ]],
  };
  const batch: ElizaAction = {
    name: "VIPER402_BATCH_PREFLIGHT",
    similes: ["SCAN_WATCHLIST", "BATCH_RUG_CHECK", "CHECK_MANY_TOKENS"],
    description: "Check 2-10 Solana tokens at once and summarize SAFE / CAUTION / BLOCK counts.",
    validate: async (_r, message, _s) => mintsIn(message).length >= 2,
    handler: async (_r, message, _s, options, callback) => {
      try {
        const mints = mintsIn(message, options).slice(0, 10);
        const r: BatchPreflightResult = await client.batchPreflight({ mints, side: sideIn(message, options), amountSol: amountIn(options) });
        const lines = r.results.map((x) => (x.verdict === "ERROR" ? short(x.mint) + ": ERROR (" + x.error + ")" : line(x as PreflightResult)));
        const text = "Viper402 batch: " + r.safeCount + " SAFE, " + r.cautionCount + " CAUTION, " + r.blockCount + " BLOCK, " + r.errorCount + " ERROR\n" + lines.join("\n");
        return respond(callback, text, r, "VIPER402_BATCH_PREFLIGHT");
      } catch (e) { return fail(callback, e, "VIPER402_BATCH_PREFLIGHT"); }
    },
    examples: [[
      { name: "{{user1}}", content: { text: "Scan these: JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263" } },
      { name: "{{agent}}", content: { text: "Scanning your watchlist with Viper402.", actions: ["VIPER402_BATCH_PREFLIGHT"] } },
    ]],
  };
  const swap: ElizaAction = {
    name: "VIPER402_BUILD_SAFE_SWAP",
    similes: ["SAFE_SWAP", "BUILD_SWAP", "SAFE_TRADE"],
    description: "Build an unsigned, simulated Jupiter swap that only builds if the tokens pass the Viper402 safety gate. Needs options { userPublicKey, inputMint, outputMint, amountLamports }.",
    validate: async (_r, _m, _s) => true,
    handler: async (_r, _message, _s, options, callback) => {
      try {
        const o = options ?? {};
        if (!o.userPublicKey || !o.inputMint || !o.outputMint || !o.amountLamports) {
          return fail(callback, new Error("options must include userPublicKey, inputMint, outputMint and amountLamports"), "VIPER402_BUILD_SAFE_SWAP");
        }
        const r = await client.buildSafeSwap({
          userPublicKey: String(o.userPublicKey), inputMint: String(o.inputMint), outputMint: String(o.outputMint),
          amountLamports: String(o.amountLamports),
          slippageBps: o.slippageBps === undefined ? undefined : Number(o.slippageBps),
          maxRiskScore: o.maxRiskScore === undefined ? undefined : Number(o.maxRiskScore),
        });
        const text = "Safe swap built (" + r.verdict + ", slippage " + r.slippageBps + " bps, out " + r.quote.outAmount + "). Unsigned transaction ready for the wallet to sign.";
        return respond(callback, text, r, "VIPER402_BUILD_SAFE_SWAP");
      } catch (e) { return fail(callback, e, "VIPER402_BUILD_SAFE_SWAP"); }
    },
    examples: [[
      { name: "{{user1}}", content: { text: "Swap 0.1 SOL into JUP, but only if it's safe." } },
      { name: "{{agent}}", content: { text: "Building a safety-gated swap with Viper402.", actions: ["VIPER402_BUILD_SAFE_SWAP"] } },
    ]],
  };
  const simulate: ElizaAction = {
    name: "VIPER402_SIMULATE_TX",
    similes: ["CHECK_TRANSACTION", "SIMULATE_TRANSACTION", "PRE_SIGN_CHECK", "TX_FIREWALL", "IS_TX_SAFE"],
    description: "Before signing a Solana transaction, run it through the Viper402 fail-closed firewall: drainer / takeover detection plus mainnet simulation with SOL and token deltas. Never sign BLOCK.",
    validate: async (_r, message, _s) => Boolean(txIn(message)),
    handler: async (_r, message, _s, options, callback) => {
      try {
        const transaction = txIn(message, options);
        if (!transaction) return fail(callback, new Error("no base64 Solana transaction found in the message"), "VIPER402_SIMULATE_TX");
        const maxSolOut = Number(options?.maxSolOut);
        const r: SimulateTxResult = await client.simulateTx({ transaction, maxSolOut: Number.isFinite(maxSolOut) && maxSolOut > 0 ? maxSolOut : undefined });
        const text = "Tx firewall: " + r.verdict + " (risk " + r.riskScore + "/100)" + (r.simulation.solDelta !== null ? ", signer SOL " + r.simulation.solDelta : "") + (r.flags.length ? " - " + r.flags.slice(0, 6).join(", ") : "") + (r.verdict === "BLOCK" ? ". Do NOT sign." : "");
        return respond(callback, text, r, "VIPER402_SIMULATE_TX");
      } catch (e) { return fail(callback, e, "VIPER402_SIMULATE_TX"); }
    },
    examples: [[
      { name: "{{user1}}", content: { text: "Is this transaction safe to sign? AQAAAAAA...base64..." } },
      { name: "{{agent}}", content: { text: "Running it through the Viper402 pre-sign firewall.", actions: ["VIPER402_SIMULATE_TX"] } },
    ]],
  };
  const basePreflight: ElizaAction = {
    name: "VIPER402_BASE_PREFLIGHT",
    similes: ["BASE_TOKEN_SAFETY", "BASE_RUG_CHECK", "BASE_HONEYPOT_CHECK", "IS_BASE_TOKEN_SAFE", "CHECK_ERC20"],
    description: "Check whether a Base (eip155:8453) ERC-20 token is safe to trade (SAFE / CAUTION / BLOCK): honeypot simulation, buy/sell tax, contract permissions, liquidity and holder concentration. Never buy BLOCK.",
    validate: async (_r, message, _s) => evmAddressesIn(message).length >= 1,
    handler: async (_r, message, _s, options, callback) => {
      try {
        const [address] = evmAddressesIn(message, options);
        if (!address) return fail(callback, new Error("no 0x Base token address found in the message"), "VIPER402_BASE_PREFLIGHT");
        const amt = Number(options?.amountUsd);
        const r: BasePreflightResult = await client.basePreflight({ address, amountUsd: Number.isFinite(amt) && amt > 0 ? amt : undefined });
        const name = r.token.symbol ?? short(r.address);
        const text = "Base " + name + ": " + r.verdict + " (risk " + r.riskScore + "/100)" +
          (r.taxes.buyPct !== null || r.taxes.sellPct !== null ? ", tax " + (r.taxes.buyPct ?? "?") + "% / " + (r.taxes.sellPct ?? "?") + "%" : "") +
          (r.liquidity.totalUsd !== null ? ", liquidity $" + Math.round(r.liquidity.totalUsd).toLocaleString("en-US") : "") +
          (r.flags.length ? " - " + r.flags.slice(0, 6).join(", ") : "") + (r.verdict === "BLOCK" ? ". Do NOT buy." : "");
        return respond(callback, text, r, "VIPER402_BASE_PREFLIGHT");
      } catch (e) { return fail(callback, e, "VIPER402_BASE_PREFLIGHT"); }
    },
    examples: [[
      { name: "{{user1}}", content: { text: "Is 0x940181a94A35A4569E4529A3CDfB74e38FD98631 on Base safe to buy?" } },
      { name: "{{agent}}", content: { text: "Running a Viper402 Base preflight first.", actions: ["VIPER402_BASE_PREFLIGHT"] } },
    ]],
  };
  return {
    name: "viper402",
    description: "Viper402 pre-trade token safety (SAFE / CAUTION / BLOCK), pre-sign transaction firewall and safety-gated Jupiter swap building for Solana agents, plus Base ERC-20 pre-trade safety, paid per call in USDC (Solana or Base) over x402.",
    actions: [preflight, batch, holders, simulate, swap, basePreflight],
    providers: [],
    evaluators: [],
  };
}
