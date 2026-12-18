/**
 * Per-request config built from Cloudflare Worker bindings (c.env).
 * Never read process.env at module top level on Workers; secrets (HELIUS_API_KEY,
 * SOLANA_RPC_URL, JUPITER_API_KEY) arrive as Wrangler secrets and are never logged.
 * Note: api.mainnet-beta.solana.com returns 403 to Cloudflare Workers egress, so the
 * keyless fallback is PublicNode (free public RPC). Set SOLANA_RPC_URL for production.
 */
import type { RateLimiterDO } from "./durable/rateLimiter.js";
import { getAddress } from "viem";
import { CDP_FACILITATOR_URL, PAYAI_FACILITATOR_URL, facilitatorUrls, resolveProvider, type FacilitatorSettings } from "./facilitator.js";

export const CAIP2 = {
  mainnet: "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
  devnet: "solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1",
} as const;
export type SolanaCaip2 = (typeof CAIP2)[keyof typeof CAIP2];

export const USDC_MINT: Record<SolanaCaip2, string> = {
  [CAIP2.mainnet]: "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
  [CAIP2.devnet]: "4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU",
};

/** Base mainnet (EVM) CAIP-2 id; USDC there uses EIP-3009 transferWithAuthorization. */
export const BASE_MAINNET = "eip155:8453" as const;
export const BASE_USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913";

export const SERVICE_NAME = "Viper402";
export const VERSION = "1.5.0";

export interface Env {
  RATE_LIMITER: DurableObjectNamespace<RateLimiterDO>;
  SOLANA_NETWORK?: string;
  SOLANA_PAY_TO?: string;
  /** Optional Base (EVM) address that receives Base USDC payments. Unset = Solana-only paywall. */
  BASE_PAY_TO?: string;
  FACILITATOR_URL?: string;
  /** payai | cdp | dual. Unset: payai, or dual (CDP first, PayAI failover) when both CDP keys are set. */
  FACILITATOR_PROVIDER?: string;
  /** Optional Coinbase CDP Facilitator credentials (Wrangler secrets). */
  CDP_API_KEY_ID?: string;
  CDP_API_KEY_SECRET?: string;
  /** Optional override of the CDP facilitator base URL. */
  CDP_FACILITATOR_URL?: string;
  HELIUS_API_KEY?: string;
  HELIUS_RPC_URL?: string;
  /** Any standard Solana JSON-RPC endpoint (Alchemy, QuickNode, Shyft, Helius, ...). */
  SOLANA_RPC_URL?: string;
  /** Optional Base (eip155:8453) JSON-RPC endpoint for on-chain bridge permission checks. */
  BASE_RPC_URL?: string;
  JUPITER_API_URL?: string;
  JUPITER_API_KEY?: string;
  FREE_TIER_DAILY_LIMIT?: string;
  /** IPv6 prefix length used to bucket the free tier (default 64). */
  FREE_TIER_IPV6_PREFIX?: string;
  CACHE_TTL_SECONDS?: string;
  PUBLIC_BASE_URL?: string;
  SERVICE_NAME?: string;
  PREFLIGHT_BUDGET_MS?: string;
  SWAP_TIMEOUT_MS?: string;
  /** Optional GoPlus Security API credentials (Wrangler secrets) for authenticated, higher-limit token_security calls. */
  GOPLUS_APP_KEY?: string;
  GOPLUS_APP_SECRET?: string;
}

const BASE58_ADDR = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const EVM_ADDR = /^0x[0-9a-fA-F]{40}$/;

function int(raw: string | undefined, def: number): number {
  const n = raw ? Number.parseInt(raw, 10) : NaN;
  return Number.isFinite(n) ? n : def;
}
function resolveNetwork(raw: string | undefined): SolanaCaip2 {
  const v = (raw ?? "mainnet").trim();
  if (v === CAIP2.devnet || v.toLowerCase() === "devnet") return CAIP2.devnet;
  if (v === CAIP2.mainnet || ["mainnet", "mainnet-beta"].includes(v.toLowerCase())) return CAIP2.mainnet;
  throw new Error("SOLANA_NETWORK must be 'mainnet', 'devnet' or a Solana CAIP-2 id");
}

export interface Config {
  network: SolanaCaip2;
  usdcMint: string;
  payTo: string;
  /** Base mainnet EVM payTo (checksummed), or "" when Base USDC payments are disabled. */
  basePayTo: string;
  /** PayAI facilitator URL (FACILITATOR_URL). */
  facilitatorUrl: string;
  /** Facilitator selection; carries CDP secrets, never serialize it. */
  facilitator: FacilitatorSettings;
  /** Public facilitator URLs in precedence order. */
  facilitatorUrls: string[];
  /** Resolved Solana JSON-RPC URL (never exposed in responses). */
  rpcUrl: string;
  /** Resolved Base JSON-RPC URL (never exposed in responses). */
  baseRpcUrl: string;
  rpcProvider: "custom" | "helius" | "public";
  /** True when Helius-only APIs (DAS getAsset, getPriorityFeeEstimate) are expected to work. */
  hasHeliusDas: boolean;
  jupiterApiUrl: string;
  jupiterApiKey?: string;
  freeTierDailyLimit: number;
  freeTierIpv6Prefix: number;
  cacheTtlSeconds: number;
  publicBaseUrl: string;
  serviceName: string;
  preflightBudgetMs: number;
  swapTimeoutMs: number;
  /** Optional GoPlus credentials; secret, never serialize. */
  goplus?: { appKey: string; appSecret: string };
  priceUsd: { preflight: string; buildSafeSwap: string; batchPreflight: string; holderRisk: string; simulateTx: string; basePreflight: string };
}

const memo = new WeakMap<object, Config>();

/** Build (and memoize per env object) the typed config. */
export function loadConfig(env: Env, requestUrl?: string): Config {
  const hit = memo.get(env);
  if (hit) return hit;
  const network = resolveNetwork(env.SOLANA_NETWORK);
  const payTo = (env.SOLANA_PAY_TO ?? "").trim();
  if (payTo && !BASE58_ADDR.test(payTo)) throw new Error("SOLANA_PAY_TO is not a valid base58 Solana address");
  const basePayToRaw = (env.BASE_PAY_TO ?? "").trim();
  if (basePayToRaw && !EVM_ADDR.test(basePayToRaw)) throw new Error("BASE_PAY_TO is not a valid 0x-prefixed EVM address");
  const basePayTo = basePayToRaw ? getAddress(basePayToRaw) : "";
  const key = (env.HELIUS_API_KEY ?? "").trim();
  const explicit = (env.SOLANA_RPC_URL ?? "").trim() || (env.HELIUS_RPC_URL ?? "").trim();
  const host = network === CAIP2.mainnet ? "mainnet.helius-rpc.com" : "devnet.helius-rpc.com";
  const publicRpc = network === CAIP2.mainnet ? "https://solana-rpc.publicnode.com" : "https://api.devnet.solana.com";
  const rpcUrl = explicit || (key ? "https://" + host + "/?api-key=" + key : publicRpc);
  const rpcProvider: Config["rpcProvider"] = explicit ? "custom" : key ? "helius" : "public";
  let isHeliusHost = false;
  try { const h = new URL(rpcUrl).hostname.toLowerCase(); isHeliusHost = h === "helius-rpc.com" || h.endsWith(".helius-rpc.com") || h.endsWith(".helius.xyz"); } catch { /* invalid URL: treat as non-Helius */ }
  const publicBase = (env.PUBLIC_BASE_URL?.trim() || (requestUrl ? new URL(requestUrl).origin : "http://localhost:8787")).replace(/\/+$/, "");
  const payaiUrl = (env.FACILITATOR_URL?.trim() || PAYAI_FACILITATOR_URL).replace(/\/+$/, "");
  const cdpApiKeyId = env.CDP_API_KEY_ID?.trim() || undefined;
  const cdpApiKeySecret = env.CDP_API_KEY_SECRET?.trim() || undefined;
  const facilitator: FacilitatorSettings = {
    provider: resolveProvider(env.FACILITATOR_PROVIDER, Boolean(cdpApiKeyId && cdpApiKeySecret)),
    payaiUrl,
    cdpUrl: (env.CDP_FACILITATOR_URL?.trim() || CDP_FACILITATOR_URL).replace(/\/+$/, ""),
    cdpApiKeyId,
    cdpApiKeySecret,
  };
  const cfg: Config = {
    network,
    usdcMint: USDC_MINT[network],
    payTo,
    basePayTo,
    facilitatorUrl: payaiUrl,
    facilitator,
    facilitatorUrls: facilitatorUrls(facilitator),
    rpcUrl,
    baseRpcUrl: (env.BASE_RPC_URL?.trim() || "https://mainnet.base.org").replace(/\/+$/, ""),
    rpcProvider,
    hasHeliusDas: isHeliusHost || (Boolean(key) && !explicit),
    jupiterApiUrl: (env.JUPITER_API_URL?.trim() || "https://lite-api.jup.ag/swap/v1").replace(/\/+$/, ""),
    jupiterApiKey: env.JUPITER_API_KEY?.trim() || undefined,
    freeTierDailyLimit: int(env.FREE_TIER_DAILY_LIMIT, 15),
    freeTierIpv6Prefix: int(env.FREE_TIER_IPV6_PREFIX, 64),
    cacheTtlSeconds: int(env.CACHE_TTL_SECONDS, 15),
    publicBaseUrl: publicBase,
    serviceName: env.SERVICE_NAME?.trim() || SERVICE_NAME,
    preflightBudgetMs: int(env.PREFLIGHT_BUDGET_MS, 900),
    swapTimeoutMs: int(env.SWAP_TIMEOUT_MS, 4000),
    goplus: env.GOPLUS_APP_KEY?.trim() && env.GOPLUS_APP_SECRET?.trim() ? { appKey: env.GOPLUS_APP_KEY.trim(), appSecret: env.GOPLUS_APP_SECRET.trim() } : undefined,
    priceUsd: { preflight: "$0.01", buildSafeSwap: "$0.015", batchPreflight: "$0.04", holderRisk: "$0.025", simulateTx: "$0.02", basePreflight: "$0.01" },
  };
  if (env.PUBLIC_BASE_URL) memo.set(env, cfg); // only memoize when base URL doesn't depend on the request
  return cfg;
}
