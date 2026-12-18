import { z } from "zod";
import { address as solAddress, isAddress, isOffCurveAddress } from "@solana/kit";
import type { Config } from "../config.js";
import { cacheGet, cacheKey, cacheSet } from "./cache.js";
import { deadline, rpc } from "./upstream.js";
import { SOL_MINT, VERIFIED_LST_MINT_AUTHORITIES } from "./preflight.js";

/**
 * POST /v1/holder-risk: top-holder, whale and LP concentration for a Solana SPL / Token-2022 mint.
 * RPC budget: 3 sequential round trips, 4 JSON-RPC requests total:
 *   1) getAccountInfo(mint, jsonParsed) [supply, decimals, authorities] + getTokenLargestAccounts(mint), in parallel
 *   2) getMultipleAccounts(top-20 token accounts, jsonParsed) -> each account's owner wallet / PDA
 *   3) getMultipleAccounts(unique owners, dataSlice 0) -> the program that owns each owner + executable bit
 * The mint's jsonParsed account already carries supply + decimals, so a separate getTokenSupply is not needed.
 */

export const HolderRiskRequest = z.object({
  mint: z
    .string({ error: "mint is required (base58 Solana mint address)" })
    .trim()
    .refine((m) => isAddress(m), "mint must be a valid base58 Solana address (32 bytes)"),
});
export type HolderRiskInput = z.input<typeof HolderRiskRequest>;

export type HolderRiskVerdict = "SAFE" | "CAUTION" | "BLOCK";
export type HolderKind = "lp" | "program" | "treasury" | "multisig" | "pda" | "eoa";
export type HolderCategory = "lp" | "vesting" | "staking" | "governance" | "bridge" | "multisig" | "treasury" | "protocol";

export interface ExcludedHolding {
  tokenAccount: string;
  owner: string | null;
  pct: number;
  category: HolderCategory;
  label: string;
  source?: string;
}

export interface HolderRow {
  tokenAccount: string;
  owner: string | null;
  uiAmount: number;
  pct: number;
  isPoolOrProgram: boolean;
  label: string | null;
}

export interface HolderRiskResult {
  mint: string;
  verdict: HolderRiskVerdict;
  riskScore: number;
  flags: string[];
  tokenProgram: "spl-token" | "token-2022";
  mintAuthority: string | null;
  freezeAuthority: string | null;
  supply: { raw: string; uiAmount: number; decimals: number };
  concentration: {
    top1Pct: number | null;
    top5Pct: number | null;
    top10Pct: number | null;
    top20Pct: number | null;
    top1EoaPct: number | null;
    top5EoaPct: number | null;
    top10EoaPct: number | null;
    hhiEoa: number | null;
  };
  whales: { eoaOver2Pct: number; eoaOver5Pct: number; eoaOver10Pct: number };
  lp: { detectedInTop20: number; totalLpPct: number; accounts: { tokenAccount: string; owner: string | null; label: string; pct: number }[] };
  knownHoldings?: { totalPct: number; accounts: ExcludedHolding[] };
  topHolders: HolderRow[];
  holdersAnalyzed: number;
  cached: boolean;
  latencyMs: number;
}

const TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb";
const SYSTEM_PROGRAM = "11111111111111111111111111111111";

/** Stablecoins whose mint + freeze authority are an expected issuer control. */
const ISSUER_STABLECOINS = new Set([
  "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", // USDC
  "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", // USDT
  "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo", // PYUSD
  "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA",  // USDS
]);

/** Programs whose accounts (PDAs) hold pool / bonding-curve liquidity. Owner wallet owned by one of these => LP. */
export const LP_PROGRAMS: Record<string, string> = {
  "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": "Raydium AMM v4",
  "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C": "Raydium CPMM",
  "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": "Raydium CLMM",
  "5quBtoiQqxF9Jv6KYKctB59NT3gtJD2Y65kdnB1Uev3h": "Raydium Stable AMM",
  "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj": "Raydium LaunchLab",
  "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": "Orca Whirlpool",
  "9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP": "Orca Token Swap v2",
  "DjVE6JNiYqPL2QXyCUUh8rNjHrbz9hXHNYt99MQ59qw1": "Orca Token Swap v1",
  "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": "Meteora DLMM",
  "Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB": "Meteora Pools (DAMM v1)",
  "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG": "Meteora DAMM v2",
  "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN": "Meteora Dynamic Bonding Curve",
  "24Uqj9JCLxUeoC3hGfh5W3s9FM9uCHDS2SG3LYwBpyTi": "Meteora Vault",
  "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P": "Pump.fun bonding curve",
  "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA": "PumpSwap AMM",
  "MoonCVVNZFSYkqNXP6bxHLPL6QQJiMagDL3qcqUQTrG": "Moonshot bonding curve",
  "2wT8Yq49kHgDzXuPxZSaeLaH1qbmGXtEyPy64bL7aD3c": "Lifinity v2",
  "PhoeNiXZ8ByJGLkxNfZRnkUfjvmuYqLR89jjFHGqdXY": "Phoenix",
  "opnb2LAfJYbRMAHHvqjCwQxanZn7ReEHp1k81EohpZb": "OpenBook v2",
  "srmqPvymJeFKQ4zGQed1GFppgkRHL9kaELCbyksJtPX": "OpenBook / Serum",
  "6LtLpnUFNByNXLyCoK9wA2MykKAmQNZKBdY8s47dehDc": "Kamino Liquidity",
  "5ocnV1qiCgaQR8Jb8xWnVbApfaygJ8tNoZfgPwsgx9kx": "Sanctum Infinity",
};

/** Non-LP protocol programs (lending, staking, perps, vesting, bridges, aggregators). Excluded from EOA metrics. */
export const PROTOCOL_PROGRAMS: Record<string, string> = {
  "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter Aggregator",
  "j1o2qRpjcyUwEvwtcfhEQefh773ZgjxcVRry7LDqg5X": "Jupiter Limit Order",
  "DCA265Vj8a9CEuX1eb1LWRnDT7uK6q1xMipnNyatn23M": "Jupiter DCA",
  "PERPHjGBqRHArX4DySjwM6UJHiR3sWAatqfdBS2qQJu": "Jupiter Perps",
  "LocpQgucEQHbqNABEYvBvwoxCPsSbG91A1QaQhQQqjn": "Jupiter Lock (vesting)",
  "voTpe3tHQ7AjQHMapgSue2HJFAh2cGsdokqN3XqmVSj": "Jupiter Governance (vote escrow)",
  "KLend2g3cP87fffoy8q1mQqGKjrxjC8boSyAYavgmjD": "Kamino Lend",
  "MFv2hWf31Z9kbCa1snEPYctwafyhdvnV7FZnsebVacA": "marginfi",
  "So1endDq2YkqhipRh3WViPa8hdiSpxWy6z3Z6tMCpAo": "Solend / Save",
  "dRiftyHA39MWEi3m9aunc5MzRF1JYuBsbn6VPcn33UH": "Drift",
  "MarBmsSgKXdrN1egZf5sqe1TMai9K1rChYNDJgjq7aD": "Marinade",
  "SPoo1Ku8WFXoNDMHPsrGSTSG1Y47rzgn41SLUNakuHy": "SPL Stake Pool (Jito / others)",
  "SP12tWFxD9oJsVWNavTTBZvMbA6gkAmxtVgxdqvyvhY": "Sanctum SPL Stake Pool",
  "SPMBzsVUuoHA4Jm6KunbsotaahvVikZs1JyTW6iJvbn": "Sanctum Multi-Validator Stake Pool",
  "wormDTUJ6AWPNvk59vGQbDvGJmqbDTdgWgAqcLBCgUb": "Wormhole Token Bridge",
  "worm2ZoG2kUd4vFXhvjh93UUH596ayRfgQ2MgjNMTth": "Wormhole Core",
  "strmRqUCoQUgGUan5YhzUZa6KqdzwX5L6FpUxfmKg5m": "Streamflow (vesting)",
  "SQDS4ep65T869zMMBKyuUq6aD6EgTu8psMjkvj52pCf": "Squads v4",
};

/** Category classification for known PROTOCOL_PROGRAMS (used for separate disclosure in preflight & holder-risk). */
export const PROTOCOL_PROGRAM_CATEGORIES: Record<string, HolderCategory> = {
  "LocpQgucEQHbqNABEYvBvwoxCPsSbG91A1QaQhQQqjn": "vesting",
  "strmRqUCoQUgGUan5YhzUZa6KqdzwX5L6FpUxfmKg5m": "vesting",
  "voTpe3tHQ7AjQHMapgSue2HJFAh2cGsdokqN3XqmVSj": "governance",
  "MarBmsSgKXdrN1egZf5sqe1TMai9K1rChYNDJgjq7aD": "staking",
  "SPoo1Ku8WFXoNDMHPsrGSTSG1Y47rzgn41SLUNakuHy": "staking",
  "SP12tWFxD9oJsVWNavTTBZvMbA6gkAmxtVgxdqvyvhY": "staking",
  "SPMBzsVUuoHA4Jm6KunbsotaahvVikZs1JyTW6iJvbn": "staking",
  "wormDTUJ6AWPNvk59vGQbDvGJmqbDTdgWgAqcLBCgUb": "bridge",
  "worm2ZoG2kUd4vFXhvjh93UUH596ayRfgQ2MgjNMTth": "bridge",
  "SQDS4ep65T869zMMBKyuUq6aD6EgTu8psMjkvj52pCf": "multisig",
};

export interface KnownWalletEntry {
  label: string;
  kind: "lp" | "program" | "treasury" | "multisig";
  category: HolderCategory;
  /** Optional mint scope: when set, this wallet is only treated as known treasury/multisig for that mint. */
  mint?: string;
  /** Public reference confirming the wallet's role. */
  source?: string;
}

const JUP_MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN";
const JUP_ACCOUNTABILITY_URL = "https://discuss.jup.ag/t/jup-minting-and-accountability/464";

/** Well-known pool / protocol authority wallets and project-published treasury/multisig wallets. */
export const KNOWN_WALLETS: Record<string, KnownWalletEntry> = {
  "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1": { label: "Raydium Authority V4", kind: "lp", category: "lp" },
  "GpMZbSM2GgvTKHJirzeGfMFoaZ8UR2X7F4v8vHTvxFbL": { label: "Raydium CPMM Authority", kind: "lp", category: "lp" },
  "WLHv2UAZm6z4KyaaELi5pjdbJh6RESMva1Rnn8pJVVh": { label: "Raydium LaunchLab Authority", kind: "lp", category: "lp" },
  "GThUX1Atko4tqhN2NaiTazWSeFWMuiUvfFnyJyUghFMJ": { label: "Wormhole Custody Authority", kind: "program", category: "bridge" },
  // Official Jupiter $JUP distribution multisigs (4-of-7), published by Jupiter Research
  "EXJHiMkj6NRFDfhWBMKccHNwdSpCT7tdvQeRf87yHm6T": { label: "Jupiter Community Cold Multisig (4/7)", kind: "multisig", category: "multisig", mint: JUP_MINT, source: JUP_ACCOUNTABILITY_URL },
  "61aq585V8cR2sZBeawJFt2NPqmN7zDi1sws4KLs5xHXV": { label: "Jupiter Team Cold Multisig (4/7)", kind: "multisig", category: "multisig", mint: JUP_MINT, source: JUP_ACCOUNTABILITY_URL },
  "FVhQ3QHvXudWSdGix2sdcG47YmrmUxRhf3KCBmiKfekf": { label: "Jupiter Community Hot Multisig (4/7)", kind: "multisig", category: "multisig", mint: JUP_MINT, source: JUP_ACCOUNTABILITY_URL },
  "CbU4oSFCk8SVgW23NLvb5BwctvWcZZHfxRD6HudP8gAo": { label: "Jupiter Team Hot Multisig (4/7)", kind: "multisig", category: "multisig", mint: JUP_MINT, source: JUP_ACCOUNTABILITY_URL },
};

export interface RawHolder { tokenAccount: string; amount: bigint; owner: string | null; ownerProgram: string | null; ownerExecutable: boolean; }
export interface ClassifiedHolder extends RawHolder { kind: HolderKind; category: HolderCategory | null; label: string | null; source?: string; }

function safeOffCurve(addr: string): boolean {
  try { return isOffCurveAddress(solAddress(addr)); } catch { return false; }
}

/** Classify a holder by its owner wallet: known LP / treasury / multisig / protocol wallet, owner-program match, executable, off-curve PDA, else EOA. */
export function classifyHolder(h: RawHolder, mint?: string): ClassifiedHolder {
  const o = h.owner;
  if (!o) return { ...h, kind: "eoa", category: null, label: null };
  const known = KNOWN_WALLETS[o];
  if (known && (!known.mint || !mint || known.mint === mint)) {
    return { ...h, kind: known.kind, category: known.category, label: known.label, ...(known.source ? { source: known.source } : {}) };
  }
  if (LP_PROGRAMS[o]) return { ...h, kind: "lp", category: "lp", label: LP_PROGRAMS[o] };
  if (PROTOCOL_PROGRAMS[o]) return { ...h, kind: "program", category: PROTOCOL_PROGRAM_CATEGORIES[o] ?? "protocol", label: PROTOCOL_PROGRAMS[o] };
  const prog = h.ownerProgram;
  if (prog && LP_PROGRAMS[prog]) return { ...h, kind: "lp", category: "lp", label: LP_PROGRAMS[prog] };
  if (prog && PROTOCOL_PROGRAMS[prog]) return { ...h, kind: "program", category: PROTOCOL_PROGRAM_CATEGORIES[prog] ?? "protocol", label: PROTOCOL_PROGRAMS[prog] };
  if (h.ownerExecutable) return { ...h, kind: "program", category: "protocol", label: "Program account" };
  if (safeOffCurve(o)) {
    // Owner is a PDA (no private key). If it holds data for a program we don't know, it's program-controlled.
    const label = prog && prog !== SYSTEM_PROGRAM ? "Program PDA (unrecognized program)" : "PDA (unrecognized)";
    return { ...h, kind: "pda", category: null, label };
  }
  return { ...h, kind: "eoa", category: null, label: null };
}

const pctOf = (amount: bigint, total: bigint) => (total > 0n ? Number((amount * 1_000_000n) / total) / 10_000 : 0);
const round2 = (n: number) => Math.round(n * 100) / 100;
const sum = (xs: bigint[]) => xs.reduce((s, x) => s + x, 0n);

export interface AnalyzeInput {
  mint: string;
  supplyRaw: bigint;
  decimals: number;
  mintAuthority: string | null;
  freezeAuthority: string | null;
  tokenProgram: "spl-token" | "token-2022";
  holders: RawHolder[];
  ownerResolutionPartial?: boolean;
}

/** Deterministic metrics + scoring (pure; unit-tested). */
export function analyzeHolders(inp: AnalyzeInput): Omit<HolderRiskResult, "cached" | "latencyMs"> {
  const flags: string[] = [];
  const hard: string[] = [];
  let score = 0;
  const { mint, supplyRaw: total, decimals } = inp;

  // ---- authorities ----
  const lst = VERIFIED_LST_MINT_AUTHORITIES[mint];
  const isIssuer = ISSUER_STABLECOINS.has(mint);
  if (inp.mintAuthority) {
    if (lst && inp.mintAuthority === lst.mintAuthority) flags.push("VERIFIED_LST_MINT");
    else if (isIssuer) flags.push("MINT_AUTHORITY_ISSUER");
    else { flags.push("MINT_AUTHORITY_ACTIVE"); score += 20; if (lst) flags.push("LST_MINT_AUTHORITY_MISMATCH"); }
  }
  if (inp.freezeAuthority) {
    if (isIssuer) flags.push("FREEZE_AUTHORITY_ISSUER");
    else { flags.push("FREEZE_AUTHORITY_ACTIVE"); score += 20; }
  }

  const classified = inp.holders.map((h) => classifyHolder(h, mint)).sort((a, b) => (b.amount > a.amount ? 1 : b.amount < a.amount ? -1 : 0));
  const div = 10 ** decimals;
  const ui = (amt: bigint) => Number(amt) / div;
  const topHolders: HolderRow[] = classified.slice(0, 10).map((h) => ({
    tokenAccount: h.tokenAccount,
    owner: h.owner,
    uiAmount: ui(h.amount),
    pct: round2(pctOf(h.amount, total)),
    isPoolOrProgram: h.kind !== "eoa",
    label: h.label,
  }));
  const supply = { raw: total.toString(), uiAmount: ui(total), decimals };
  const lpAccts = classified.filter((h) => h.kind === "lp");
  const emptyConc = { top1Pct: null, top5Pct: null, top10Pct: null, top20Pct: null, top1EoaPct: null, top5EoaPct: null, top10EoaPct: null, hhiEoa: null };
  const base = {
    mint,
    tokenProgram: inp.tokenProgram,
    mintAuthority: inp.mintAuthority,
    freezeAuthority: inp.freezeAuthority,
    supply,
    holdersAnalyzed: classified.length,
  };

  if (mint === SOL_MINT) {
    // Native mint (wSOL) reports supply 0 by design; there is no issuer or holder-rug risk to score.
    return {
      ...base,
      verdict: "SAFE",
      riskScore: 0,
      flags: ["NATIVE_SOL_MINT"],
      concentration: emptyConc,
      whales: { eoaOver2Pct: 0, eoaOver5Pct: 0, eoaOver10Pct: 0 },
      lp: { detectedInTop20: lpAccts.length, totalLpPct: 0, accounts: lpAccts.map((h) => ({ tokenAccount: h.tokenAccount, owner: h.owner, label: h.label ?? "LP", pct: 0 })) },
      topHolders: topHolders.map((t) => ({ ...t, pct: 0 })),
    };
  }
  if (total === 0n) {
    hard.push("ZERO_SUPPLY");
    return {
      ...base,
      verdict: "BLOCK",
      riskScore: 100,
      flags: [...hard, ...flags],
      concentration: emptyConc,
      whales: { eoaOver2Pct: 0, eoaOver5Pct: 0, eoaOver10Pct: 0 },
      lp: { detectedInTop20: lpAccts.length, totalLpPct: 0, accounts: [] },
      topHolders,
    };
  }

  const amounts = classified.map((h) => h.amount);
  const eoa = classified.filter((h) => h.kind === "eoa");
  const eoaAmts = eoa.map((h) => h.amount);
  const topPct = (xs: bigint[], n: number) => round2(pctOf(sum(xs.slice(0, n)), total));
  const eoaPcts = eoaAmts.map((a) => pctOf(a, total));
  const concentration = {
    top1Pct: topPct(amounts, 1),
    top5Pct: topPct(amounts, 5),
    top10Pct: topPct(amounts, 10),
    top20Pct: topPct(amounts, 20),
    top1EoaPct: topPct(eoaAmts, 1),
    top5EoaPct: topPct(eoaAmts, 5),
    top10EoaPct: topPct(eoaAmts, 10),
    hhiEoa: Math.round(eoaPcts.reduce((s, p) => s + p * p, 0)),
  };
  const whales = {
    eoaOver2Pct: eoaPcts.filter((p) => p > 2).length,
    eoaOver5Pct: eoaPcts.filter((p) => p > 5).length,
    eoaOver10Pct: eoaPcts.filter((p) => p > 10).length,
  };
  const lp = {
    detectedInTop20: lpAccts.length,
    totalLpPct: round2(pctOf(sum(lpAccts.map((h) => h.amount)), total)),
    accounts: lpAccts.map((h) => ({ tokenAccount: h.tokenAccount, owner: h.owner, label: h.label ?? "LP", pct: round2(pctOf(h.amount, total)) })),
  };
  const nonLpKnown = classified.filter((h) => h.kind === "program" || h.kind === "treasury" || h.kind === "multisig");
  const knownHoldings = {
    totalPct: round2(pctOf(sum(nonLpKnown.map((h) => h.amount)), total)),
    accounts: nonLpKnown.map((h) => ({
      tokenAccount: h.tokenAccount,
      owner: h.owner,
      pct: round2(pctOf(h.amount, total)),
      category: h.category ?? "protocol",
      label: h.label ?? "Protocol account",
      ...(h.source ? { source: h.source } : {}),
    })),
  };

  // ---- holder scoring (EOA-only, so DEX pools / protocol vaults aren't treated as whales) ----
  const top1 = concentration.top1EoaPct;
  if (top1 > 50) { hard.push("SINGLE_EOA_OVER_50PCT"); }
  else if (top1 > 25) { flags.push("SINGLE_EOA_OVER_25PCT"); score += 40; }
  else if (top1 > 10) { flags.push("SINGLE_EOA_OVER_10PCT"); score += 20; }
  if (concentration.top5EoaPct > 70) { flags.push("EXTREME_TOP5_EOA_CONCENTRATION"); score += 30; }
  if (concentration.top10EoaPct > 50) { flags.push("HIGH_TOP10_EOA_CONCENTRATION"); score += 20; }
  else if (concentration.top10EoaPct > 30) { flags.push("ELEVATED_TOP10_EOA_CONCENTRATION"); score += 10; }
  if (whales.eoaOver5Pct >= 3) { flags.push("MULTIPLE_WHALES_OVER_5PCT"); score += 10; }
  const bigPda = classified.find((h) => h.kind === "pda" && pctOf(h.amount, total) > 10);
  if (bigPda) { flags.push("LARGE_UNRECOGNIZED_PDA_HOLDER"); score += 10; }
  // Unrecognized PDAs (e.g. multisig / treasury / lock vaults) are excluded from EOA metrics, but a large
  // combined share is still controlled supply, so surface it.
  const pdaPct = pctOf(sum(classified.filter((h) => h.kind === "pda").map((h) => h.amount)), total);
  if (pdaPct > 40) { flags.push("HIGH_UNRECOGNIZED_PDA_CONCENTRATION"); score += 15; }
  if (lp.detectedInTop20 === 0 && !lst && !isIssuer) { flags.push("NO_RECOGNIZED_LP_IN_TOP20"); score += 10; }
  else if (lp.detectedInTop20 > 0) flags.push("LP_DETECTED");
  if (isIssuer) {
    // Fiat-backed issuer stablecoins are redeemable 1:1; holder concentration (exchanges, issuer treasury)
    // doesn't create dump risk, so concentration flags stay informational and are not scored.
    flags.push("ISSUER_STABLECOIN");
    score = 0;
  }
  if (inp.ownerResolutionPartial) { flags.push("OWNER_RESOLUTION_PARTIAL"); score += 10; }

  score += hard.length * 50;
  const riskScore = Math.min(100, score);
  const verdict: HolderRiskVerdict = hard.length > 0 || riskScore >= 70 ? "BLOCK" : riskScore >= 30 ? "CAUTION" : "SAFE";
  return { ...base, verdict, riskScore, flags: [...hard, ...flags], concentration, whales, lp, knownHoldings, topHolders };
}

export class HolderRiskInputError extends Error {
  constructor(public readonly code: string, message: string) { super(message); }
}

type ParsedMint = { value: null | { owner: string; data: { parsed?: { type: string; info: { supply?: string; decimals?: number; mintAuthority?: string | null; freezeAuthority?: string | null } } } | [string, string] } };
type Largest = { value: { address: string; amount: string }[] };
type MultiParsed = { value: (null | { owner: string; data: { parsed?: { info?: { owner?: string } } } | [string, string] })[] };
type MultiRaw = { value: (null | { owner: string; executable: boolean })[] };

export async function runHolderRisk(cfg: Config, input: HolderRiskInput): Promise<HolderRiskResult> {
  const started = performance.now();
  const req = HolderRiskRequest.parse(input);
  const key = cacheKey("holder-risk", cfg.network, req.mint);
  const hit = await cacheGet<HolderRiskResult>(key);
  if (hit) return { ...hit, cached: true, latencyMs: Math.round(performance.now() - started) };

  const signal = deadline(Math.max(cfg.preflightBudgetMs * 4, 4000));
  // Round trip 1
  const [mintInfo, largest] = await Promise.all([
    rpc<ParsedMint>(cfg, "getAccountInfo", [req.mint, { encoding: "jsonParsed", commitment: "confirmed" }], signal),
    rpc<Largest>(cfg, "getTokenLargestAccounts", [req.mint, { commitment: "confirmed" }], signal).catch((e: Error) => {
      // invalid / non-mint accounts make this call error out; decide after we see the account
      return { value: [], error: e } as Largest & { error?: Error };
    }),
  ]);
  const v = mintInfo.value;
  const parsed = v && !Array.isArray(v.data) ? v.data.parsed : undefined;
  if (!v || !parsed || parsed.type !== "mint") throw new HolderRiskInputError("NOT_A_MINT", "Address is not an SPL / Token-2022 mint account on " + cfg.network);
  const largestErr = (largest as Largest & { error?: Error }).error;
  if (largestErr) throw largestErr;
  const info = parsed.info;
  const supplyRaw = BigInt(info.supply ?? "0");
  const decimals = info.decimals ?? 0;

  const top = largest.value.slice(0, 20).filter((a) => a.amount !== "0");
  let ownerResolutionPartial = false;
  const holders: RawHolder[] = top.map((a) => ({ tokenAccount: a.address, amount: BigInt(a.amount), owner: null, ownerProgram: null, ownerExecutable: false }));
  if (top.length) {
    try {
      // Round trip 2: token accounts -> owner wallets
      const tok = await rpc<MultiParsed>(cfg, "getMultipleAccounts", [top.map((a) => a.address), { encoding: "jsonParsed", commitment: "confirmed" }], signal);
      tok.value.forEach((acc, i) => {
        const d = acc && !Array.isArray(acc.data) ? acc.data : undefined;
        holders[i].owner = d?.parsed?.info?.owner ?? null;
      });
      const uniq = [...new Set(holders.map((h) => h.owner).filter((o): o is string => Boolean(o)))];
      // Round trip 3: owners -> owning program + executable (zero-length data slice keeps it tiny)
      if (uniq.length) {
        const own = await rpc<MultiRaw>(cfg, "getMultipleAccounts", [uniq, { encoding: "base64", dataSlice: { offset: 0, length: 0 }, commitment: "confirmed" }], signal);
        const byOwner = new Map(uniq.map((o, i) => [o, own.value[i]] as const));
        for (const h of holders) {
          const a = h.owner ? byOwner.get(h.owner) : null;
          h.ownerProgram = a?.owner ?? null;
          h.ownerExecutable = Boolean(a?.executable);
        }
      }
      if (holders.some((h) => !h.owner)) ownerResolutionPartial = true;
    } catch (e) {
      console.warn("[holder-risk] owner resolution failed:", (e as Error).message?.slice(0, 200));
      ownerResolutionPartial = true;
    }
  }

  const analysis = analyzeHolders({
    mint: req.mint,
    supplyRaw,
    decimals,
    mintAuthority: info.mintAuthority ?? null,
    freezeAuthority: info.freezeAuthority ?? null,
    tokenProgram: v.owner === TOKEN_2022_PROGRAM ? "token-2022" : "spl-token",
    holders,
    ownerResolutionPartial,
  });
  const result: HolderRiskResult = { ...analysis, cached: false, latencyMs: 0 };
  if (!ownerResolutionPartial) await cacheSet(key, result, cfg.cacheTtlSeconds);
  result.latencyMs = Math.round(performance.now() - started);
  return result;
}
