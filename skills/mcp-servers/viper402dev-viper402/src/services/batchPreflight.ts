import { z } from "zod";
import type { Config } from "../config.js";
import { runPreflight, type PreflightResult } from "./preflight.js";
import { UpstreamError } from "./upstream.js";

const BASE58_ADDR = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
export const BATCH_MAX_MINTS = 10;
const BATCH_CONCURRENCY = 4;

export const BatchPreflightRequest = z
  .object({
    mints: z
      .array(z.string().trim().regex(BASE58_ADDR, "each mint must be a base58 Solana address"))
      .min(1, "mints must contain at least 1 mint"),
    amountSol: z.number().positive().max(100_000).optional().default(1.0),
    side: z.enum(["buy", "sell"]).optional().default("buy"),
  })
  .strict()
  .transform((v) => ({ ...v, mints: [...new Set(v.mints)] }))
  .refine((v) => v.mints.length <= BATCH_MAX_MINTS, { message: "at most " + BATCH_MAX_MINTS + " unique mints per batch", path: ["mints"] });
export type BatchPreflightInput = z.input<typeof BatchPreflightRequest>;

export interface BatchPreflightError {
  mint: string;
  verdict: "ERROR";
  error: string;
  message: string;
}
export type BatchItem = PreflightResult | BatchPreflightError;

export interface BatchPreflightResult {
  count: number;
  safeCount: number;
  cautionCount: number;
  blockCount: number;
  errorCount: number;
  amountSol: number;
  side: "buy" | "sell";
  results: BatchItem[];
  latencyMs: number;
}

/** Runs fn over items with at most `limit` in flight, preserving input order. */
async function mapLimit<T, R>(items: T[], limit: number, fn: (item: T) => Promise<R>): Promise<R[]> {
  const out = new Array<R>(items.length);
  let next = 0;
  const worker = async () => {
    while (next < items.length) {
      const i = next++;
      out[i] = await fn(items[i]);
    }
  };
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
  return out;
}

export async function runBatchPreflight(cfg: Config, input: BatchPreflightInput): Promise<BatchPreflightResult> {
  const started = performance.now();
  const req = BatchPreflightRequest.parse(input);
  const results = await mapLimit<string, BatchItem>(req.mints, BATCH_CONCURRENCY, async (mint) => {
    try {
      return await runPreflight(cfg, { mint, amountSol: req.amountSol, side: req.side });
    } catch (e) {
      const err = e as Error;
      const code = e instanceof UpstreamError ? "UPSTREAM_ERROR" : "PREFLIGHT_FAILED";
      console.warn("[batch-preflight]", mint, err.message?.slice(0, 200));
      return { mint, verdict: "ERROR", error: code, message: (err.message ?? "unknown error").slice(0, 200) };
    }
  });
  const count = (v: string) => results.filter((r) => r.verdict === v).length;
  return {
    count: results.length,
    safeCount: count("SAFE"),
    cautionCount: count("CAUTION"),
    blockCount: count("BLOCK"),
    errorCount: count("ERROR"),
    amountSol: req.amountSol,
    side: req.side,
    results,
    latencyMs: Math.round(performance.now() - started),
  };
}
