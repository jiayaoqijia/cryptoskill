/**
 * viper402-sdk: lightweight client for the Viper402 x402 Solana + Base pre-trade safety & safe-swap API.
 * Zero runtime dependencies. Pass a payment-wrapped fetch (e.g. @x402/fetch wrapFetchWithPayment)
 * for automatic USDC x402 V2 payments, or use the opt-in free tier for development.
 */

export const DEFAULT_BASE_URL = "https://api.viper402.dev";
export const SDK_VERSION = "0.4.0";

export type Side = "buy" | "sell";
export type Verdict = "SAFE" | "CAUTION" | "BLOCK";

export interface PreflightParams { mint: string; amountSol?: number; side?: Side; }
export interface BatchPreflightParams { mints: string[]; amountSol?: number; side?: Side; }
export interface BuildSafeSwapParams {
  userPublicKey: string;
  inputMint: string;
  outputMint: string;
  /** Input amount in base units (lamports for SOL). Numbers and bigints are converted to an integer string. */
  amountLamports: string | number | bigint;
  /**
   * Client-side slippage ceiling. The API computes slippage from the preflight; if it needs more than this,
   * the SDK throws Viper402RiskError and discards the transaction instead of returning it.
   */
  slippageBps?: number;
  /** Client-side risk ceiling: throw Viper402RiskError if any gated token's riskScore is above this (0-100). */
  maxRiskScore?: number;
  /** Optional Idempotency-Key header to block duplicate builds. */
  idempotencyKey?: string;
}

export interface PreflightResult {
  mint: string;
  verdict: Verdict;
  riskScore: number;
  flags: string[];
  token2022Extensions: string[];
  holderMetrics: { top10ConcentrationPct: number | null; slot0BundleDetected: boolean };
  execution: {
    priceImpactPct: number | null;
    recommendedSlippageBps: number;
    recommendedPriorityFeeMicroLamports: number;
    liquidityDepthSolEst: number | null;
    routeLabels: string[];
  };
  cached: boolean;
  latencyMs: number;
}
export interface BatchPreflightError { mint: string; verdict: "ERROR"; error: string; message: string; }
export type BatchItem = PreflightResult | BatchPreflightError;
export interface BatchPreflightResult {
  count: number;
  safeCount: number;
  cautionCount: number;
  blockCount: number;
  errorCount: number;
  amountSol: number;
  side: Side;
  results: BatchItem[];
  latencyMs?: number;
  [k: string]: unknown;
}
export interface BuildSafeSwapResult {
  verdict: Verdict;
  /** Unsigned, simulated versioned transaction (base64). Your agent signs and sends it. */
  swapTransactionBase64: string;
  lastValidBlockHeight: number;
  simulationUnitsConsumed: number | null;
  slippageBps: number;
  quote: { inAmount: string; outAmount: string; priceImpactPct: number; routeLabels: string[] };
  preflight: PreflightResult[];
  latencyMs: number;
}
export interface HolderRiskHolder {
  tokenAccount: string;
  /** Owner wallet / PDA of the token account (null if it couldn't be resolved). */
  owner: string | null;
  uiAmount: number;
  /** Percent of total supply. */
  pct: number;
  /** True for recognized DEX pools, protocol vaults, program accounts and PDAs. */
  isPoolOrProgram: boolean;
  label: string | null;
}
export interface HolderRiskResult {
  mint: string;
  verdict: Verdict;
  riskScore: number;
  flags: string[];
  tokenProgram?: "spl-token" | "token-2022";
  mintAuthority?: string | null;
  freezeAuthority?: string | null;
  supply: { raw: string; uiAmount: number; decimals: number };
  /** Percent of supply. *Eoa* fields exclude recognized LP pools, protocol vaults and program PDAs. */
  concentration: {
    top1Pct: number | null;
    top5Pct: number | null;
    top10Pct: number | null;
    top20Pct: number | null;
    top1EoaPct: number | null;
    top5EoaPct: number | null;
    top10EoaPct: number | null;
    /** Herfindahl-Hirschman index of the top-20 EOA holders (0-10000). */
    hhiEoa: number | null;
  };
  whales: { eoaOver2Pct: number; eoaOver5Pct: number; eoaOver10Pct: number };
  lp: { detectedInTop20: number; totalLpPct: number; accounts: { tokenAccount: string; owner: string | null; label: string; pct: number }[] };
  topHolders: HolderRiskHolder[];
  holdersAnalyzed?: number;
  cached: boolean;
  latencyMs: number;
}
export interface SimulateTxParams {
  /** Base64-encoded unsigned or partially-signed Solana transaction (legacy or v0, max 1232 bytes). */
  transaction: string;
  /** Wallet to evaluate impact for (default: the transaction fee payer). */
  signer?: string;
  /** Programs you expect the tx to invoke; any other program (except ComputeBudget / Memo) => UNEXPECTED_PROGRAM (BLOCK). */
  expectedProgramIds?: string[];
  /** Max SOL the signer may lose in simulation; above it => EXCEEDS_MAX_SOL_OUT (BLOCK). */
  maxSolOut?: number;
}
export interface SimulateTxDangerousInstruction {
  index: number;
  programId: string;
  program: string;
  type: string;
  flag: string;
  severity: "info" | "medium" | "high" | "critical";
  details: Record<string, unknown>;
}
export interface SimulateTxTokenDelta { tokenAccount: string; mint: string; owner: string; preAmount: string; postAmount: string; delta: string }
export interface SimulateTxResult {
  /** BLOCK => do not sign. Any simulation error is BLOCK (fail-closed). */
  verdict: Verdict;
  riskScore: number;
  flags: string[];
  txVersion: "legacy" | 0;
  feePayer: string;
  signer: string;
  programIds: { programId: string; label: string | null; known: boolean }[];
  instructionCount: number;
  altCount: number;
  dangerousInstructions: SimulateTxDangerousInstruction[];
  solTransfers?: { index: number; type: string; from: string; to: string; lamports: string; sol: number }[];
  simulation: {
    ok: boolean;
    err: unknown;
    unitsConsumed: number | null;
    solDeltaLamports: string | null;
    solDelta: number | null;
    tokenDeltas: SimulateTxTokenDelta[];
    logsPreview: string[];
  };
  latencyMs: number;
}
export interface BasePreflightParams {
  /** Base (eip155:8453) ERC-20 contract address, 0x + 40 hex characters. */
  address: string;
  /** Optional intended trade size in USD for a price-impact estimate and recommended slippage. */
  amountUsd?: number;
}
export type BaseSourceStatus = "ok" | "not_found" | "error" | "timeout" | "rate_limited";
export interface BasePreflightResult {
  verdict: Verdict;
  riskScore: number;
  chain: "base";
  chainId: 8453;
  address: string;
  token: { name: string | null; symbol: string | null; decimals: number | null; totalSupply: string | null; priceUsd: number | null; fdvUsd: number | null; marketCapUsd: number | null; canonical: boolean; canonicalNote?: string };
  flags: string[];
  notes: string[];
  taxes: { buyPct: number | null; sellPct: number | null; transferPct: number | null; source: string | null; goplus?: { buyPct: number | null; sellPct: number | null }; honeypotIs?: { buyPct: number | null; sellPct: number | null; transferPct: number | null } };
  contract: {
    verified: boolean | null; proxy: boolean | null; mintable: boolean | null; ownerAddress: string | null; ownershipRenounced: boolean | null;
    hiddenOwner: boolean | null; canTakeBackOwnership: boolean | null; ownerChangeBalance: boolean | null; selfdestruct: boolean | null;
    blacklist: boolean | null; transferPausable: boolean | null; tradingCooldown: boolean | null; antiWhale: boolean | null;
    cannotSellAll: boolean | null; [k: string]: boolean | string | null;
  };
  liquidity: {
    totalUsd: number | null; topPairUsd: number | null; volume24hUsd: number | null; pairCount: number; primaryDex: string | null;
    topPair: { dex: string | null; pairAddress: string | null; quoteSymbol: string | null; url: string | null; createdAt: string | null; ageDays: number | null } | null;
    lpHolderCount: number | null; lpLockedOrBurnedPct: number | null; source: string | null;
  };
  holders: { source?: string | null; count: number | null; top10Pct: number | null; top10EoaPct: number | null; ownerPct: number | null; creatorPct: number | null; top: { address: string; pct: number; isContract: boolean; isLocked: boolean; tag: string | null }[] };
  execution: { simulationSuccess: boolean | null; honeypot: boolean | null; honeypotReason: string | null; buyGas: string | null; sellGas: string | null; router: string | null; amountUsd: number | null; estPriceImpactPct: number | null; recommendedSlippageBps: number | null };
  sources: Record<"goplus" | "honeypotIs" | "dexscreener", { status: BaseSourceStatus; ms: number }>;
  latencyMs: number;
  cached: boolean;
}

export interface HealthResult { status: string; service?: string; version?: string; network?: string; paywall?: string; [k: string]: unknown; }

export type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export interface Viper402ClientOptions {
  /** API base URL. Default https://api.viper402.dev */
  baseUrl?: string;
  /**
   * Custom fetch, e.g. wrapFetchWithPayment(fetch, x402Client) from @x402/fetch to pay automatically in USDC.
   * Defaults to globalThis.fetch.
   */
  fetch?: FetchLike;
  /**
   * Send X-Viper402-Free-Tier: 1 (15 calls/day per IP). Defaults to true when no custom fetch is given,
   * false otherwise, so paid fetch wrappers receive the HTTP 402 challenge they need.
   */
  freeTier?: boolean;
  /** Request timeout in ms (default 15000). */
  timeoutMs?: number;
  /** Extra headers on every request. */
  headers?: Record<string, string>;
}

export class Viper402Error extends Error {
  readonly status: number;
  readonly body: unknown;
  readonly headers: Headers | undefined;
  constructor(message: string, status: number, body: unknown, headers?: Headers) {
    super(message);
    this.name = "Viper402Error";
    this.status = status;
    this.body = body;
    this.headers = headers;
  }
}
/** HTTP 402: payment required (no payment fetch configured, or the free tier is used up). */
export class Viper402PaymentRequiredError extends Viper402Error {
  /** Raw x402 V2 PAYMENT-REQUIRED header (base64 JSON), when present. */
  readonly paymentRequired: string | null;
  constructor(status: number, body: unknown, headers?: Headers) {
    super("Payment required (HTTP 402). Pass a payment-wrapped fetch such as @x402/fetch wrapFetchWithPayment, or enable freeTier for development.", status, body, headers);
    this.name = "Viper402PaymentRequiredError";
    this.paymentRequired = headers?.get("payment-required") ?? null;
  }
}
/** The swap was refused by the API safety gate (HTTP 422) or by a client-side ceiling (status 0). */
export class Viper402RiskError extends Viper402Error {
  constructor(message: string, status: number, body: unknown, headers?: Headers) {
    super(message, status, body, headers);
    this.name = "Viper402RiskError";
  }
}

const BASE58 = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
/** Base / EVM contract address (0x + 40 hex). */
export const EVM_ADDRESS = /^0x[0-9a-fA-F]{40}$/;

function assertMint(v: string, field: string): void {
  if (typeof v !== "string" || !BASE58.test(v.trim())) throw new TypeError(field + " must be a base58 Solana address");
}

export class Viper402Client {
  readonly baseUrl: string;
  readonly freeTier: boolean;
  private readonly fetchImpl: FetchLike;
  private readonly timeoutMs: number;
  private readonly extraHeaders: Record<string, string>;

  constructor(options: Viper402ClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? DEFAULT_BASE_URL).replace(/\/+$/, "");
    const f = options.fetch ?? (globalThis.fetch as FetchLike | undefined);
    if (!f) throw new Error("No fetch implementation available; pass options.fetch");
    this.fetchImpl = options.fetch ? options.fetch : (input, init) => (globalThis.fetch as FetchLike)(input, init);
    this.freeTier = options.freeTier ?? options.fetch === undefined;
    this.timeoutMs = options.timeoutMs ?? 15_000;
    this.extraHeaders = { ...(options.headers ?? {}) };
  }

  /** Pre-trade safety + execution check for one mint ($0.01 USDC, or free tier). */
  preflight(params: PreflightParams): Promise<PreflightResult> {
    assertMint(params.mint, "mint");
    return this.post<PreflightResult>("/v1/preflight", { mint: params.mint.trim(), amountSol: params.amountSol, side: params.side });
  }

  /** Preflight 1-10 mints in one call ($0.04 USDC, or free tier). */
  batchPreflight(params: BatchPreflightParams): Promise<BatchPreflightResult> {
    const mints = Array.from(new Set((params.mints ?? []).map((m) => String(m).trim()).filter(Boolean)));
    if (mints.length < 1 || mints.length > 10) throw new RangeError("mints must contain 1-10 unique addresses");
    mints.forEach((m, i) => assertMint(m, "mints[" + i + "]"));
    return this.post<BatchPreflightResult>("/v1/batch-preflight", { mints, amountSol: params.amountSol, side: params.side });
  }

  /**
   * Top-holder, whale and LP concentration risk for one mint ($0.025 USDC, or free tier).
   * Accepts the mint string or { mint }.
   */
  holderRisk(mint: string | { mint: string }): Promise<HolderRiskResult> {
    const m = typeof mint === "string" ? mint : mint?.mint;
    assertMint(m, "mint");
    return this.post<HolderRiskResult>("/v1/holder-risk", { mint: m.trim() });
  }

  /**
   * Fail-closed pre-sign transaction firewall ($0.02 USDC, or free tier). Pass the base64 transaction (or { transaction, ... }).
   * Never sign when verdict is BLOCK.
   */
  simulateTx(req: string | SimulateTxParams): Promise<SimulateTxResult> {
    const p: SimulateTxParams = typeof req === "string" ? { transaction: req } : req;
    const tx = typeof p?.transaction === "string" ? p.transaction.replace(/\s+/g, "") : "";
    if (!tx || !/^[A-Za-z0-9+/_-]+={0,2}$/.test(tx)) throw new TypeError("transaction must be a base64-encoded Solana transaction");
    if (p.signer !== undefined) assertMint(p.signer, "signer");
    (p.expectedProgramIds ?? []).forEach((id, i) => assertMint(id, "expectedProgramIds[" + i + "]"));
    if (p.maxSolOut !== undefined && !(typeof p.maxSolOut === "number" && p.maxSolOut > 0 && Number.isFinite(p.maxSolOut))) throw new RangeError("maxSolOut must be a positive number");
    return this.post<SimulateTxResult>("/v1/simulate-tx", { transaction: tx, signer: p.signer?.trim(), expectedProgramIds: p.expectedProgramIds?.map((x) => x.trim()), maxSolOut: p.maxSolOut });
  }

  /** Build an unsigned, simulated Jupiter swap that passed the safety gate ($0.015 USDC, or free tier). */
  async buildSafeSwap(params: BuildSafeSwapParams): Promise<BuildSafeSwapResult> {
    assertMint(params.userPublicKey, "userPublicKey");
    assertMint(params.inputMint, "inputMint");
    assertMint(params.outputMint, "outputMint");
    const amount = typeof params.amountLamports === "string" ? params.amountLamports.trim() : BigInt(params.amountLamports).toString();
    if (!/^[1-9][0-9]{0,19}$/.test(amount)) throw new TypeError("amountLamports must be a positive integer (base units)");
    const headers: Record<string, string> = {};
    if (params.idempotencyKey) headers["idempotency-key"] = params.idempotencyKey;
    const res = await this.post<BuildSafeSwapResult>(
      "/v1/build-safe-swap",
      { userPublicKey: params.userPublicKey.trim(), inputMint: params.inputMint.trim(), outputMint: params.outputMint.trim(), amountLamports: amount },
      headers,
    );
    if (typeof params.maxRiskScore === "number") {
      const worst = (res.preflight ?? []).reduce((m, p) => Math.max(m, p.riskScore ?? 0), 0);
      if (worst > params.maxRiskScore) {
        throw new Viper402RiskError("Risk score " + worst + " exceeds maxRiskScore " + params.maxRiskScore + "; transaction discarded.", 0, { preflight: res.preflight });
      }
    }
    if (typeof params.slippageBps === "number" && res.slippageBps > params.slippageBps) {
      throw new Viper402RiskError("Required slippage " + res.slippageBps + " bps exceeds slippageBps " + params.slippageBps + "; transaction discarded.", 0, { slippageBps: res.slippageBps });
    }
    return res;
  }

  /**
   * Base (eip155:8453) ERC-20 pre-trade safety preflight ($0.01 USDC, or free tier): honeypot / live buy-sell simulation,
   * buy/sell tax, contract permissions, Base DEX liquidity and holder concentration. Accepts the address or { address, amountUsd }.
   * Never buy a token whose verdict is BLOCK.
   */
  basePreflight(params: string | BasePreflightParams): Promise<BasePreflightResult> {
    const p: BasePreflightParams = typeof params === "string" ? { address: params } : params;
    const address = typeof p?.address === "string" ? p.address.trim() : "";
    if (!EVM_ADDRESS.test(address)) throw new TypeError("address must be a 0x-prefixed 40-hex-character Base (EVM) contract address");
    if (p.amountUsd !== undefined && !(typeof p.amountUsd === "number" && Number.isFinite(p.amountUsd) && p.amountUsd > 0)) throw new RangeError("amountUsd must be a positive number");
    return this.post<BasePreflightResult>("/v1/base/preflight", { address, amountUsd: p.amountUsd });
  }

  /** Free health check. */
  health(): Promise<HealthResult> {
    return this.request<HealthResult>("GET", "/health");
  }

  private post<T>(path: string, body: Record<string, unknown>, headers?: Record<string, string>): Promise<T> {
    const clean: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(body)) if (v !== undefined) clean[k] = v;
    return this.request<T>("POST", path, clean, headers);
  }

  private async request<T>(method: "GET" | "POST", path: string, body?: unknown, headers?: Record<string, string>): Promise<T> {
    const h: Record<string, string> = { accept: "application/json", "x-viper402-sdk": SDK_VERSION, ...this.extraHeaders, ...(headers ?? {}) };
    if (body !== undefined) h["content-type"] = "application/json";
    if (this.freeTier && path.startsWith("/v1/")) h["x-viper402-free-tier"] = "1";
    const ctrl = typeof AbortController !== "undefined" ? new AbortController() : undefined;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), this.timeoutMs) : undefined;
    let res: Response;
    try {
      res = await this.fetchImpl(this.baseUrl + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), signal: ctrl?.signal });
    } catch (e) {
      const err = e as { name?: string; message?: string };
      throw new Viper402Error(err?.name === "AbortError" ? "Request timed out after " + this.timeoutMs + " ms" : "Network error: " + (err?.message ?? String(e)), 0, null);
    } finally {
      if (timer) clearTimeout(timer);
    }
    const text = await res.text();
    let data: unknown = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = text; }
    if (res.ok) return data as T;
    if (res.status === 402) throw new Viper402PaymentRequiredError(res.status, data, res.headers);
    const d = (data && typeof data === "object" ? data : {}) as { error?: string; message?: string };
    const msg = "Viper402 " + method + " " + path + " failed (HTTP " + res.status + ")" + (d.message || d.error ? ": " + (d.message || d.error) : "");
    if (res.status === 422) throw new Viper402RiskError(msg, res.status, data, res.headers);
    throw new Viper402Error(msg, res.status, data, res.headers);
  }
}

/** True when a batch item is an error entry rather than a preflight result. */
export function isBatchError(item: BatchItem): item is BatchPreflightError {
  return item.verdict === "ERROR";
}

export { createViper402Tools } from "./tools.js";
export type { Viper402Tool, JsonSchema } from "./tools.js";
export { createViper402ElizaPlugin } from "./eliza.js";
export type { ElizaPlugin, ElizaAction } from "./eliza.js";
