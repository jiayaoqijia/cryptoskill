import { z } from "zod";
import type { Config } from "../config.js";
import { SOL_MINT, jupiterQuote, runPreflight, type PreflightResult, type Verdict } from "./preflight.js";
import { deadline, fetchJson, jupiterHeaders, rpc } from "./upstream.js";

const BASE58_ADDR = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const BASE_MINTS = new Set([
  SOL_MINT,
  "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", // USDC
  "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", // USDT
]);

export const BuildSafeSwapRequest = z.object({
  userPublicKey: z.string().regex(BASE58_ADDR, "userPublicKey must be a base58 address"),
  inputMint: z.string().regex(BASE58_ADDR),
  outputMint: z.string().regex(BASE58_ADDR),
  amountLamports: z.string().regex(/^[1-9][0-9]{0,19}$/, "amountLamports must be a positive integer string (base units)"),
}).refine((r) => r.inputMint !== r.outputMint, { message: "inputMint and outputMint must differ" });
export type BuildSafeSwapInput = z.input<typeof BuildSafeSwapRequest>;

export class SwapBlockedError extends Error {
  constructor(public readonly status: 422 | 502, public readonly body: Record<string, unknown>) { super(String(body.error)); }
}

export interface BuildSafeSwapResult {
  verdict: Verdict;
  swapTransactionBase64: string;
  lastValidBlockHeight: number;
  simulationUnitsConsumed: number | null;
  slippageBps: number;
  quote: { inAmount: string; outAmount: string; priceImpactPct: number; routeLabels: string[] };
  preflight: PreflightResult[];
  latencyMs: number;
}

const rank: Record<Verdict, number> = { SAFE: 0, CAUTION: 1, BLOCK: 2 };

export async function buildSafeSwap(cfg: Config, input: BuildSafeSwapInput): Promise<BuildSafeSwapResult> {
  const started = performance.now();
  const req = BuildSafeSwapRequest.parse(input);

  // 1) Safety gate on every non-base token in the pair.
  const targets: { mint: string; side: "buy" | "sell" }[] = [];
  if (!BASE_MINTS.has(req.outputMint)) targets.push({ mint: req.outputMint, side: "buy" });
  if (!BASE_MINTS.has(req.inputMint)) targets.push({ mint: req.inputMint, side: "sell" });
  const preflight = await Promise.all(targets.map((t) => runPreflight(cfg, { mint: t.mint, side: t.side })));
  const worst: Verdict = preflight.reduce<Verdict>((w, p) => (rank[p.verdict] > rank[w] ? p.verdict : w), "SAFE");
  if (worst === "BLOCK") {
    throw new SwapBlockedError(422, {
      error: "TOKEN_BLOCKED",
      message: "Preflight safety gate returned BLOCK; swap not built.",
      preflight: preflight.map((p) => ({ mint: p.mint, verdict: p.verdict, riskScore: p.riskScore, flags: p.flags })),
    });
  }
  const slippageBps = Math.max(50, ...preflight.map((p) => p.execution.recommendedSlippageBps));
  const microLamports = Math.max(1_000, ...preflight.map((p) => p.execution.recommendedPriorityFeeMicroLamports));

  // 2) Quote + build.
  const signal = deadline(cfg.swapTimeoutMs);
  const quote = await jupiterQuote(cfg, { inputMint: req.inputMint, outputMint: req.outputMint, amount: req.amountLamports, slippageBps }, signal);
  // Cap total priority fee at microLamports * ~400k CU, bounded to [10k, 5M] lamports.
  const maxLamports = Math.min(5_000_000, Math.max(10_000, Math.round((microLamports * 400_000) / 1e6)));
  const swap = await fetchJson<{ swapTransaction: string; lastValidBlockHeight: number; simulationError?: unknown }>(
    cfg.jupiterApiUrl + "/swap",
    {
      method: "POST", headers: jupiterHeaders(cfg), signal,
      body: JSON.stringify({
        quoteResponse: quote,
        userPublicKey: req.userPublicKey,
        wrapAndUnwrapSol: true,
        dynamicComputeUnitLimit: true,
        prioritizationFeeLamports: { priorityLevelWithMaxLamports: { maxLamports, priorityLevel: "high" } },
      }),
    },
    "jupiter:swap",
  );

  // 3) Simulate via Helius.
  const sim = await rpc<{ value: { err: unknown; unitsConsumed?: number; logs?: string[] | null } }>(
    cfg,
    "simulateTransaction",
    [swap.swapTransaction, { encoding: "base64", replaceRecentBlockhash: true, sigVerify: false, commitment: "processed" }],
    signal,
  );
  if (sim.value.err) {
    throw new SwapBlockedError(422, {
      error: "SIMULATION_FAILED",
      message: "Swap transaction failed simulation; not returned.",
      simulationError: sim.value.err,
      logsTail: (sim.value.logs ?? []).slice(-12),
      preflight: preflight.map((p) => ({ mint: p.mint, verdict: p.verdict, riskScore: p.riskScore, flags: p.flags })),
    });
  }

  return {
    verdict: worst,
    swapTransactionBase64: swap.swapTransaction,
    lastValidBlockHeight: swap.lastValidBlockHeight,
    simulationUnitsConsumed: sim.value.unitsConsumed ?? null,
    slippageBps,
    quote: {
      inAmount: quote.inAmount,
      outAmount: quote.outAmount,
      priceImpactPct: Math.round(Math.abs(Number(quote.priceImpactPct)) * 10_000) / 100,
      routeLabels: [...new Set(quote.routePlan.map((r) => r.swapInfo.label ?? r.swapInfo.ammKey))],
    },
    preflight,
    latencyMs: Math.round(performance.now() - started),
  };
}
