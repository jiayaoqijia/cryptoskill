import { z } from "zod";
import type { Config } from "../config.js";
import { cacheGet, cacheKey, cacheSet } from "./cache.js";
import { deadline, fetchJson, jupiterHeaders, rpc } from "./upstream.js";
import { address as solAddress, getAddressEncoder, getProgramDerivedAddress } from "@solana/kit";
import { classifyHolder, type ExcludedHolding, type RawHolder } from "./holderRisk.js";

export const SOL_MINT = "So11111111111111111111111111111111111111112";
const USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";
const TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb";
const BASE58_ADDR = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

export const PreflightRequest = z.object({
  mint: z.string().regex(BASE58_ADDR, "mint must be a base58 Solana address"),
  amountSol: z.number().positive().max(100_000).optional().default(1.0),
  side: z.enum(["buy", "sell"]).optional().default("buy"),
});
export type PreflightInput = z.input<typeof PreflightRequest>;

export type Verdict = "SAFE" | "CAUTION" | "BLOCK";
export interface PreflightResult {
  mint: string;
  verdict: Verdict;
  riskScore: number;
  flags: string[];
  token2022Extensions: string[];
  holderMetrics: {
    top10ConcentrationPct: number | null;
    rawTop10ConcentrationPct?: number | null;
    excludedHoldingsPct?: number;
    excludedHoldings?: ExcludedHolding[];
    knownHoldingsPct?: number;
    knownHoldings?: KnownHolding[];
    slot0BundleDetected: boolean;
  };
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

/** Stablecoins / blue chips whose freeze authority is an expected issuer control. */
const ISSUER_FREEZE_ALLOWLIST = new Set([
  "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", // USDC
  "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", // USDT
  "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo", // PYUSD
  "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA",  // USDS
]);

/**
 * Liquid staking tokens whose stake-pool program legitimately keeps the mint authority active.
 * Both the mint address AND its current on-chain mint authority must match (verified via getAccountInfo
 * jsonParsed on mainnet); if an authority ever changes we fail closed and apply the normal penalty.
 */
export const VERIFIED_LST_MINT_AUTHORITIES: Record<string, { symbol: string; mintAuthority: string }> = {
  mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So: { symbol: "mSOL", mintAuthority: "3JLPCS1qM2zRw3Dp6V4hZnYHd4toMNPkNesXdX9tg6KM" },
  J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn: { symbol: "jitoSOL", mintAuthority: "6iQKfEyhr3bZMotVkW6beNZz5CPAkiwvgV2CTje9pVSS" },
  bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1: { symbol: "bSOL", mintAuthority: "6WecYymEARvjG5ZyqkrVQ6YkhPfujNzWpSPwNKXHCbV2" },
};

/**
 * LP / bonding-curve programs whose vaults preflight left out of top-10 concentration before the known-holdings work
 * (production behavior). Intentionally narrower than holder-risk's LP_PROGRAMS.
 */
const PREFLIGHT_LP_PROGRAMS = new Set([
  "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8", // Raydium AMM v4
  "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C", // Raydium CPMM
  "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK", // Raydium CLMM
  "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj",  // Raydium LaunchLab
  "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc",  // Orca Whirlpool
  "9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP", // Orca legacy
  "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo",  // Meteora DLMM
  "Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB", // Meteora DAMM v1
  "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG", // Meteora DAMM v2
  "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN",  // Meteora DBC
  "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",  // Pump.fun bonding curve
  "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA",  // PumpSwap AMM
]);
/** Well-known pool authority wallets preflight left out of concentration before this work. */
const PREFLIGHT_LP_AUTHORITIES = new Set([
  "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1", // Raydium AMM v4 authority
  "GpMZbSM2GgvTKHJirzeGfMFoaZ8UR2X7F4v8vHTvxFbL", // Raydium CPMM authority
  "WLHv2UAZm6z4KyaaELi5pjdbJh6RESMva1Rnn8pJVVh",  // Raydium LaunchLab authority
]);

export interface KnownHolding extends ExcludedHolding {
  /** True when this holding is left out of top10ConcentrationPct (LP / bonding-curve vaults and known treasury holdings). */
  excludedFromConcentration: boolean;
}

/** Pure holder classification & concentration scoring for Solana preflight (exported for tests). */
export function scorePreflightHolders(mint: string, total: bigint, rawHolders: RawHolder[]): {
  flags: string[];
  score: number;
  top10Pct: number | null;
  rawTop10Pct: number | null;
  excludedHoldingsPct: number;
  excludedHoldings: ExcludedHolding[];
  knownHoldingsPct: number;
  knownHoldings: KnownHolding[];
} {
  const flags: string[] = [];
  let score = 0;
  if (total === 0n) return { flags, score, top10Pct: null, rawTop10Pct: null, excludedHoldingsPct: 0, excludedHoldings: [], knownHoldingsPct: 0, knownHoldings: [] };

  const pctOf = (amt: bigint) => Math.round((Number((amt * 1_000_000n) / total) / 10_000) * 100) / 100;
  const classified = rawHolders.map((h) => classifyHolder(h, mint));
  const rawTop10Amt = classified.slice(0, 10).reduce((s, h) => s + h.amount, 0n);
  const rawTop10Pct = pctOf(rawTop10Amt);

  // LP exclusion matches the pre-existing production preflight rule (owner is a known pool authority, or the
  // owner's program is one of PREFLIGHT_LP_PROGRAMS), so other vaults holder-risk labels "lp" are counted as before.
  const productionLp = new Set(rawHolders.filter((h) => h.owner && (PREFLIGHT_LP_AUTHORITIES.has(h.owner) || PREFLIGHT_LP_PROGRAMS.has(h.ownerProgram ?? ""))).map((h) => h.tokenAccount));
  // Only LP / bonding-curve vaults and known treasury holdings are left out of concentration.
  // Multisig (incl. Squads v4), vesting, governance, staking, bridge and other protocol holdings are
  // counted like ordinary holders, but stay labeled in knownHoldings.
  const isLp = (h: (typeof classified)[number]) => productionLp.has(h.tokenAccount);
  const isExcluded = (h: (typeof classified)[number]) => isLp(h) || h.kind === "treasury";
  const isKnown = (h: (typeof classified)[number]) => !isLp(h) && (h.kind === "program" || h.kind === "multisig" || h.kind === "treasury");
  const excluded = classified.filter((h) => isExcluded(h));
  const counted = classified.filter((h) => !isExcluded(h));

  if (excluded.some((h) => isLp(h))) flags.push("LP_VAULTS_EXCLUDED");
  if (excluded.some((h) => h.kind === "treasury")) flags.push("KNOWN_TREASURY_EXCLUDED");

  const toHolding = (h: (typeof classified)[number]): ExcludedHolding => ({
    tokenAccount: h.tokenAccount,
    owner: h.owner,
    pct: pctOf(h.amount),
    category: isLp(h) ? "lp" : (h.category ?? "protocol"),
    label: isLp(h) ? (h.kind === "lp" && h.label ? h.label : "LP / bonding-curve vault") : (h.label ?? "Known account"),
    ...(h.source ? { source: h.source } : {}),
  });
  const excludedHoldings: ExcludedHolding[] = excluded.map(toHolding);
  const excludedHoldingsPct = pctOf(excluded.reduce((s, h) => s + h.amount, 0n));
  const known = classified.filter((h) => isKnown(h));
  const knownHoldings: KnownHolding[] = known.map((h) => ({ ...toHolding(h), excludedFromConcentration: isExcluded(h) }));
  const knownHoldingsPct = pctOf(known.reduce((s, h) => s + h.amount, 0n));
  if (known.some((h) => !isExcluded(h))) flags.push("KNOWN_HOLDINGS_LABELED");

  const top10Amt = counted.slice(0, 10).reduce((s, h) => s + h.amount, 0n);
  const top10Pct = pctOf(top10Amt);
  if (top10Pct > 50) { flags.push("TOP10_CONCENTRATION_HIGH"); score += 25; }
  else if (top10Pct > 30) { flags.push("TOP10_CONCENTRATION_ELEVATED"); score += 12; }

  return { flags, score, top10Pct, rawTop10Pct, excludedHoldingsPct, excludedHoldings, knownHoldingsPct, knownHoldings };
}

const METADATA_PROGRAM = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s";
const META_KEY_V1 = 4;

/** Metaplex Token Metadata PDA: seeds ["metadata", program, mint]. */
async function metaplexMetadataPda(mint: string): Promise<string> {
  const enc = getAddressEncoder();
  const [pda] = await getProgramDerivedAddress({
    programAddress: solAddress(METADATA_PROGRAM),
    seeds: [new TextEncoder().encode("metadata"), enc.encode(solAddress(METADATA_PROGRAM)), enc.encode(solAddress(mint))],
  });
  return pda;
}

function b64decode(b64: string): Uint8Array {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/**
 * Parse Metaplex Metadata v1: key u8 (=4), updateAuthority 32, mint 32, name/symbol/uri Borsh strings,
 * sellerFeeBasisPoints u16, creators Option<Vec<{address 32, verified u8, share u8}>>, primarySaleHappened u8,
 * isMutable u8. Returns null if the layout is not recognized.
 */
export function parseMetaplexMutable(b64: string | null): boolean | null {
  if (!b64) return null;
  try {
    const b = b64decode(b64);
    if (b.length < 1 + 64) return null;
    if (b[0] !== META_KEY_V1) return null;
    const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
    let o = 1 + 32 + 32;
    for (let i = 0; i < 3; i++) { // name, symbol, uri
      if (o + 4 > b.length) return null;
      const len = dv.getUint32(o, true);
      o += 4 + len;
      if (len > 1024 || o > b.length) return null;
    }
    o += 2; // sellerFeeBasisPoints
    if (o >= b.length) return null;
    const hasCreators = b[o++];
    if (hasCreators === 1) {
      if (o + 4 > b.length) return null;
      const n = dv.getUint32(o, true);
      o += 4 + n * 34;
    } else if (hasCreators !== 0) return null;
    o += 1; // primarySaleHappened
    if (o >= b.length) return null;
    return b[o] !== 0;
  } catch { return null; }
}

/** Token-2022: tokenMetadata.updateAuthority non-null => mutable. Returns null if no metadata on the mint. */
function token2022Mutable(exts: Ext[]): boolean | null {
  const tm = exts.find((e) => e.extension === "tokenMetadata");
  if (tm) {
    const ua = tm.state?.updateAuthority;
    return ua !== null && ua !== undefined && ua !== "";
  }
  return null;
}

// ---------- branch a: authority + Token-2022 audit ----------
interface Ext { extension: string; state?: Record<string, any> }

interface MintAudit { flags: string[]; score: number; hard: string[]; extensions: string[]; transferFeeBps: number; }

async function auditMint(cfg: Config, mint: string, signal: AbortSignal): Promise<MintAudit> {
  type Parsed = { value: null | { owner: string; data: { parsed?: { type: string; info: Record<string, unknown> } } } };
  type Acct = { value: null | { owner: string; data: [string, string] } };
  // Without Helius DAS, the Metaplex metadata PDA is fetched in parallel (cheap; ignored for Token-2022 tokens
  // that carry their own metadata).
  const [acctR, metaR] = await Promise.allSettled([
    rpc<Parsed>(cfg, "getAccountInfo", [mint, { encoding: "jsonParsed", commitment: "confirmed" }], signal),
    cfg.hasHeliusDas
      ? rpc<{ mutable?: boolean; burnt?: boolean }>(cfg, "getAsset", { id: mint }, signal).then((a) => (a ? Boolean(a.mutable) : null))
      : metaplexMetadataPda(mint).then((pda) => rpc<Acct>(cfg, "getAccountInfo", [pda, { encoding: "base64", commitment: "confirmed" }], signal))
          .then((a) => parseMetaplexMutable(a.value?.data?.[0] ?? null)),
  ]);
  const out: MintAudit = { flags: [], score: 0, hard: [], extensions: [], transferFeeBps: 0 };
  if (acctR.status === "rejected") { out.flags.push("MINT_AUDIT_UNAVAILABLE"); out.score += 20; return out; }
  const v = acctR.value.value;
  const parsed = v?.data?.parsed;
  if (!v || !parsed || parsed.type !== "mint") { out.hard.push("NOT_A_MINT"); return out; }
  const info = parsed.info as { mintAuthority?: string | null; freezeAuthority?: string | null; extensions?: { extension: string; state?: Record<string, any> }[] };

  const lst = VERIFIED_LST_MINT_AUTHORITIES[mint];
  if (info.mintAuthority) {
    out.flags.push("MINT_AUTHORITY_ACTIVE");
    if (lst && info.mintAuthority === lst.mintAuthority) out.flags.push("VERIFIED_LST_MINT"); // stake-pool authority, +0
    else { out.score += 30; if (lst) out.flags.push("LST_MINT_AUTHORITY_MISMATCH"); }
  } else out.flags.push("MINT_REVOKED");
  if (info.freezeAuthority) {
    if (ISSUER_FREEZE_ALLOWLIST.has(mint)) out.flags.push("FREEZE_AUTHORITY_ISSUER");
    else { out.flags.push("FREEZE_AUTHORITY_ACTIVE"); out.score += 35; }
  } else out.flags.push("FREEZE_REVOKED");

  if (v.owner === TOKEN_2022_PROGRAM) {
    out.flags.push("TOKEN_2022");
    for (const ext of info.extensions ?? []) {
      out.extensions.push(ext.extension);
      switch (ext.extension) {
        case "permanentDelegate":
          if (ext.state?.delegate) { out.hard.push("PERMANENT_DELEGATE"); }
          break;
        case "nonTransferable":
          out.hard.push("NON_TRANSFERABLE");
          break;
        case "transferHook":
          if (ext.state?.programId) { out.flags.push("TRANSFER_HOOK"); out.score += 25; }
          break;
        case "transferFeeConfig": {
          const bps = Math.max(
            Number(ext.state?.newerTransferFee?.transferFeeBasisPoints ?? 0),
            Number(ext.state?.olderTransferFee?.transferFeeBasisPoints ?? 0),
          );
          out.transferFeeBps = bps;
          if (bps > 500) out.hard.push("TRANSFER_FEE_HIGH");
          else if (bps > 0) { out.flags.push("TRANSFER_FEE"); out.score += 10; }
          break;
        }
        case "defaultAccountState":
          if (String(ext.state?.accountState).toLowerCase() === "frozen") out.hard.push("DEFAULT_ACCOUNT_FROZEN");
          break;
        case "pausableConfig":
          out.flags.push("PAUSABLE"); out.score += 20;
          break;
        case "mintCloseAuthority":
          if (ext.state?.closeAuthority) { out.flags.push("MINT_CLOSE_AUTHORITY"); out.score += 10; }
          break;
      }
    }
  }

  // Mutable metadata: Helius DAS when available, else Token-2022 metadata extensions, else Metaplex PDA.
  let mutable: boolean | null = null;
  if (cfg.hasHeliusDas && metaR.status === "fulfilled") mutable = metaR.value as boolean | null;
  if (mutable === null && v.owner === TOKEN_2022_PROGRAM) mutable = token2022Mutable(info.extensions ?? []);
  if (mutable === null && !cfg.hasHeliusDas && metaR.status === "fulfilled") mutable = metaR.value as boolean | null;
  if (mutable === null && cfg.hasHeliusDas) {
    // DAS failed or returned nothing: fall back to the Metaplex metadata PDA.
    try {
      const pda = await metaplexMetadataPda(mint);
      const a = await rpc<{ value: null | { data: [string, string] } }>(cfg, "getAccountInfo", [pda, { encoding: "base64", commitment: "confirmed" }], signal);
      mutable = parseMetaplexMutable(a.value?.data?.[0] ?? null);
    } catch { /* metadata unknown */ }
  }
  if (mutable === true) { out.flags.push("METADATA_MUTABLE"); out.score += 10; }
  else if (mutable === false) out.flags.push("METADATA_IMMUTABLE");
  else out.flags.push("METADATA_UNKNOWN");
  return out;
}

// ---------- branch b: holder concentration + creation-slot bundle ----------
interface HolderScan {
  flags: string[];
  score: number;
  top10Pct: number | null;
  rawTop10Pct: number | null;
  excludedHoldingsPct: number;
  excludedHoldings: ExcludedHolding[];
  knownHoldingsPct: number;
  knownHoldings: KnownHolding[];
  bundle: boolean;
}

async function scanHolders(cfg: Config, mint: string, signal: AbortSignal): Promise<HolderScan> {
  const out: HolderScan = { flags: [], score: 0, top10Pct: null, rawTop10Pct: null, excludedHoldingsPct: 0, excludedHoldings: [], knownHoldingsPct: 0, knownHoldings: [], bundle: false };
  const [largest, supply, sigs] = await Promise.allSettled([
    rpc<{ value: { address: string; amount: string; uiAmount: number | null }[] }>(cfg, "getTokenLargestAccounts", [mint, { commitment: "confirmed" }], signal),
    rpc<{ value: { amount: string } }>(cfg, "getTokenSupply", [mint, { commitment: "confirmed" }], signal),
    rpc<{ slot: number; err: unknown }[]>(cfg, "getSignaturesForAddress", [mint, { limit: 1000, commitment: "confirmed" }], signal),
  ]);

  // Creation-slot bundle heuristic: only decisive when we can see the token's full history (<1000 sigs).
  if (sigs.status === "fulfilled") {
    const list = sigs.value;
    if (list.length > 0 && list.length < 1000) {
      const creationSlot = Math.min(...list.map((s) => s.slot));
      const inSlot0 = list.filter((s) => s.slot === creationSlot && !s.err).length;
      const inFirst2 = list.filter((s) => s.slot <= creationSlot + 1 && !s.err).length;
      if (inSlot0 >= 3 || inFirst2 >= 5) { out.bundle = true; out.flags.push("SLOT0_BUNDLE"); out.score += 20; }
    } else if (list.length >= 1000) out.flags.push("BUNDLE_SCAN_SKIPPED_MATURE");
  } else out.flags.push("BUNDLE_SCAN_UNAVAILABLE");

  if (largest.status !== "fulfilled" || supply.status !== "fulfilled") {
    out.flags.push("HOLDER_SCAN_UNAVAILABLE"); out.score += 10; return out;
  }
  const total = BigInt(supply.value.value.amount || "0");
  if (mint === SOL_MINT) {
    // The native mint (wrapped SOL) reports supply = 0 on-chain by design: native lamports wrapped into
    // wSOL accounts are not counted in the mint's supply field, so ZERO_SUPPLY is a false positive and
    // there is no reliable total supply to compute holder concentration against. Native SOL has no
    // issuer or holder-rug risk, so the holder-concentration check is skipped for it.
    out.flags.push("NATIVE_SOL_MINT");
    return out;
  } else if (total === 0n) { out.flags.push("ZERO_SUPPLY"); out.score += 30; return out; }
  const accts = largest.value.value;
  // Resolve token-account owners, then the owners' programs, to identify LP / bonding-curve vaults, known treasury holdings, and label multisig, vesting and protocol holdings.
  const rawHolders: RawHolder[] = accts.map((a) => ({ tokenAccount: a.address, amount: BigInt(a.amount), owner: null, ownerProgram: null, ownerExecutable: false }));
  if (accts.length) {
    try {
      type Multi = { value: ({ owner: string; data: { parsed?: { info?: { owner?: string } } } | unknown } | null)[] };
      const tok = await rpc<Multi>(cfg, "getMultipleAccounts", [accts.map((a) => a.address), { encoding: "jsonParsed", commitment: "confirmed" }], signal);
      tok.value.forEach((a, i) => {
        rawHolders[i].owner = ((a?.data as { parsed?: { info?: { owner?: string } } })?.parsed?.info?.owner) ?? null;
      });
      const uniq = [...new Set(rawHolders.map((h) => h.owner).filter((o): o is string => Boolean(o)))];
      if (uniq.length) {
        const owners = await rpc<{ value: ({ owner: string; executable?: boolean } | null)[] }>(cfg, "getMultipleAccounts", [uniq, { encoding: "base64", dataSlice: { offset: 0, length: 0 }, commitment: "confirmed" }], signal);
        const byOwner = new Map(uniq.map((w, i) => [w, owners.value[i]] as const));
        for (const h of rawHolders) {
          const info = h.owner ? byOwner.get(h.owner) : null;
          h.ownerProgram = info?.owner ?? null;
          h.ownerExecutable = Boolean(info?.executable);
        }
      }
    } catch { out.flags.push("LP_EXCLUSION_PARTIAL"); }
  }

  const scored = scorePreflightHolders(mint, total, rawHolders);
  out.flags.push(...scored.flags);
  out.score += scored.score;
  out.top10Pct = scored.top10Pct;
  out.rawTop10Pct = scored.rawTop10Pct;
  out.excludedHoldingsPct = scored.excludedHoldingsPct;
  out.excludedHoldings = scored.excludedHoldings;
  out.knownHoldingsPct = scored.knownHoldingsPct;
  out.knownHoldings = scored.knownHoldings;
  return out;
}

// ---------- branch c: Jupiter quote + priority fee ----------
interface QuoteScan { flags: string[]; score: number; hard: string[]; impactPct: number | null; depthSol: number | null; routeLabels: string[]; priorityFee: number; }

export interface JupiterQuote {
  inputMint: string; outputMint: string; inAmount: string; outAmount: string;
  otherAmountThreshold: string; swapMode: string; slippageBps: number;
  priceImpactPct: string; routePlan: { swapInfo: { label?: string; ammKey: string } }[];
  [k: string]: unknown;
}

export async function jupiterQuote(cfg: Config, p: { inputMint: string; outputMint: string; amount: string; swapMode?: "ExactIn" | "ExactOut"; slippageBps?: number }, signal: AbortSignal): Promise<JupiterQuote> {
  const qs = new URLSearchParams({
    inputMint: p.inputMint, outputMint: p.outputMint, amount: p.amount,
    swapMode: p.swapMode ?? "ExactIn", slippageBps: String(p.slippageBps ?? 100), restrictIntermediateTokens: "true",
  });
  return fetchJson<JupiterQuote>(cfg.jupiterApiUrl + "/quote?" + qs.toString(), { headers: jupiterHeaders(cfg), signal }, "jupiter:quote");
}

const PF_MIN = 10_000;
const PF_MAX = 250_000;

/**
 * ~75th percentile of recent prioritization fees (micro-lamports/CU) from standard RPC, bounded.
 * Zero entries are ignored (many providers, e.g. Alchemy, report only zeros); returns null if no signal.
 */
async function recentPriorityFeeP75(cfg: Config, mint: string, signal: AbortSignal): Promise<number | null> {
  const fees = await rpc<{ slot: number; prioritizationFee: number }[]>(cfg, "getRecentPrioritizationFees", [[mint, JUPITER_PROGRAM]], signal);
  const vals = (fees ?? []).map((f) => Number(f.prioritizationFee)).filter((n) => Number.isFinite(n) && n > 0).sort((a, b) => a - b);
  if (vals.length < 5) return null;
  const p75 = vals[Math.min(vals.length - 1, Math.floor(vals.length * 0.75))]!;
  return clampFee(p75);
}

const JUPITER_PROGRAM = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4";
const clampFee = (n: number) => Math.min(PF_MAX, Math.max(PF_MIN, Math.round(n)));

/**
 * Priority fee in micro-lamports/CU:
 *  1) Helius getPriorityFeeEstimate (when hasHeliusDas),
 *  2) standard getRecentPrioritizationFees p75 (non-zero samples),
 *  3) provider getPriorityFeeEstimate variants (Alchemy returns { priorityFee }),
 *  4) 50,000 default. Always clamped to [10k, 250k].
 */
async function priorityFee(cfg: Config, mint: string, signal: AbortSignal): Promise<number> {
  const estimate = async (): Promise<number | null> => {
    const r = await rpc<{ priorityFeeEstimate?: number; priorityFee?: number }>(cfg, "getPriorityFeeEstimate", [{
      accountKeys: [mint, JUPITER_PROGRAM], options: { priorityLevel: "High" }, // "recommended" cannot be combined with priorityLevel (Helius / Alchemy)
    }], signal);
    const v = r?.priorityFeeEstimate ?? r?.priorityFee;
    return typeof v === "number" && Number.isFinite(v) ? clampFee(v) : null;
  };
  if (cfg.hasHeliusDas) {
    try { const v = await estimate(); if (v !== null) return v; } catch { /* fall through */ }
  }
  try { const v = await recentPriorityFeeP75(cfg, mint, signal); if (v !== null) return v; } catch { /* fall through */ }
  if (!cfg.hasHeliusDas) {
    try { const v = await estimate(); if (v !== null) return v; } catch { /* unsupported by provider */ }
  }
  return 50_000;
}

async function scanExecution(cfg: Config, mint: string, amountSol: number, side: "buy" | "sell", signal: AbortSignal): Promise<QuoteScan> {
  const out: QuoteScan = { flags: [], score: 0, hard: [], impactPct: null, depthSol: null, routeLabels: [], priorityFee: 50_000 };
  const lamports = String(Math.round(amountSol * 1e9));
  // Native wSOL cannot be quoted SOL -> SOL (Jupiter rejects equal mints with HTTP 400
  // CIRCULAR_ARBITRAGE_IS_DISABLED, which looked like NO_ROUTE). Price native SOL against USDC instead.
  const quoteReq = mint === SOL_MINT
    ? (side === "buy"
        ? jupiterQuote(cfg, { inputMint: USDC_MINT, outputMint: SOL_MINT, amount: lamports /* ~amountSol USDC (6 decimals), probe size only */ }, signal)
        : jupiterQuote(cfg, { inputMint: SOL_MINT, outputMint: USDC_MINT, amount: lamports }, signal))
    : side === "buy"
      ? jupiterQuote(cfg, { inputMint: SOL_MINT, outputMint: mint, amount: lamports }, signal)
      : jupiterQuote(cfg, { inputMint: mint, outputMint: SOL_MINT, amount: lamports, swapMode: "ExactOut" }, signal);
  const [quote, fee] = await Promise.allSettled([
    quoteReq,
    priorityFee(cfg, mint, signal),
  ]);
  if (fee.status === "fulfilled") out.priorityFee = fee.value;
  if (quote.status === "rejected") {
    const msg = String(quote.reason?.message ?? "");
    if (/no route|COULD_NOT_FIND|TOKEN_NOT_TRADABLE|HTTP 400/i.test(msg)) out.hard.push("NO_ROUTE");
    else { out.flags.push("QUOTE_UNAVAILABLE"); out.score += 15; }
    return out;
  }
  const q = quote.value;
  const impact = Math.abs(Number(q.priceImpactPct)) * 100; // Jupiter returns a fraction
  out.impactPct = Math.round(impact * 100) / 100;
  out.routeLabels = [...new Set(q.routePlan.map((r) => r.swapInfo.label ?? r.swapInfo.ammKey))];
  out.depthSol = impact > 0 ? Math.round((amountSol / (impact / 100)) * 100) / 100 : null;
  if (impact > 15) out.hard.push("PRICE_IMPACT_EXTREME");
  else if (impact > 5) { out.flags.push("PRICE_IMPACT_HIGH"); out.score += 20; }
  else if (impact > 2) { out.flags.push("PRICE_IMPACT_ELEVATED"); out.score += 10; }
  else if (impact > 1) out.score += 5;
  return out;
}

// ---------- scoring ----------
export function recommendSlippageBps(impactPct: number | null, transferFeeBps: number): number {
  const impactBps = impactPct == null ? 150 : impactPct * 100;
  const raw = 50 + impactBps * 2 + transferFeeBps;
  return Math.min(2000, Math.max(50, Math.ceil(raw / 10) * 10));
}

export async function runPreflight(cfg: Config, input: PreflightInput): Promise<PreflightResult> {
  const started = performance.now();
  const req = PreflightRequest.parse(input);
  const roundedAmount = req.amountSol.toFixed(3);
  const key = cacheKey("preflight", cfg.network, req.mint, req.side, roundedAmount);

  const hit = await cacheGet<PreflightResult>(key);
  if (hit) return { ...hit, cached: true, latencyMs: Math.round(performance.now() - started) };

  const budget = cfg.preflightBudgetMs;
  const [a, b, c] = await Promise.allSettled([
    auditMint(cfg, req.mint, deadline(budget)),
    scanHolders(cfg, req.mint, deadline(budget)),
    scanExecution(cfg, req.mint, req.amountSol, req.side, deadline(budget)),
  ]);

  const flags: string[] = [];
  const hard: string[] = [];
  let score = 0;
  let extensions: string[] = [];
  let feeBps = 0;
  if (a.status === "fulfilled") { flags.push(...a.value.flags); hard.push(...a.value.hard); score += a.value.score; extensions = a.value.extensions; feeBps = a.value.transferFeeBps; }
  else { flags.push("MINT_AUDIT_UNAVAILABLE"); score += 20; }
  const h = b.status === "fulfilled" ? b.value : null;
  if (h) { flags.push(...h.flags); score += h.score; } else { flags.push("HOLDER_SCAN_UNAVAILABLE"); score += 10; }
  const q = c.status === "fulfilled" ? c.value : null;
  if (q) { flags.push(...q.flags); hard.push(...q.hard); score += q.score; } else { flags.push("QUOTE_UNAVAILABLE"); score += 15; }

  score += hard.length * 50;
  const riskScore = Math.min(100, score);
  const verdict: Verdict = hard.length > 0 || riskScore >= 70 ? "BLOCK" : riskScore >= 30 ? "CAUTION" : "SAFE";

  const result: PreflightResult = {
    mint: req.mint,
    verdict,
    riskScore,
    flags: [...hard, ...flags],
    token2022Extensions: extensions,
    holderMetrics: {
      top10ConcentrationPct: h?.top10Pct ?? null,
      ...(h && h.rawTop10Pct !== null ? { rawTop10ConcentrationPct: h.rawTop10Pct } : {}),
      ...(h && h.excludedHoldings.length > 0 ? { excludedHoldingsPct: h.excludedHoldingsPct, excludedHoldings: h.excludedHoldings } : {}),
      ...(h && h.knownHoldings.length > 0 ? { knownHoldingsPct: h.knownHoldingsPct, knownHoldings: h.knownHoldings } : {}),
      slot0BundleDetected: h?.bundle ?? false,
    },
    execution: {
      priceImpactPct: q?.impactPct ?? null,
      recommendedSlippageBps: recommendSlippageBps(q?.impactPct ?? null, feeBps),
      recommendedPriorityFeeMicroLamports: q?.priorityFee ?? 50_000,
      liquidityDepthSolEst: q?.depthSol ?? null,
      routeLabels: q?.routeLabels ?? [],
    },
    cached: false,
    latencyMs: 0,
  };
  // Do not cache results degraded by upstream failures.
  const degraded = result.flags.some((f) => f.endsWith("_UNAVAILABLE"));
  if (!degraded) await cacheSet(key, result, cfg.cacheTtlSeconds);
  result.latencyMs = Math.round(performance.now() - started);
  return result;
}
