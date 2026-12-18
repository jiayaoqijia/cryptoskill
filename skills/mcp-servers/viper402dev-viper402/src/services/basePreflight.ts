/**
 * POST /v1/base/preflight: Base (eip155:8453) ERC-20 pre-trade safety preflight.
 * Three independent public sources are fetched in parallel with short timeouts:
 *   - GoPlus Security token_security (contract permissions, taxes, holders, LP holders)
 *   - Honeypot.is v2 (live buy/sell simulation, taxes, main pair)
 *   - DexScreener (Base pairs: liquidity, volume, FDV, price, pair age)
 * Any single source can fail and the report degrades to CAUTION (INCOMPLETE_COVERAGE); if BOTH security
 * sources fail the call returns 502 so a paid request is never settled for an empty answer.
 */
import type { Config } from "../config.js";
import { cacheGet, cacheKey, cacheSet } from "./cache.js";
import { fetchJson, UpstreamError } from "./upstream.js";

export const EVM_ADDRESS_RE = /^0x[0-9a-fA-F]{40}$/;
const UPSTREAM_TIMEOUT_MS = 4500;

export class BasePreflightInputError extends Error {
  constructor(public readonly code: string, message: string) { super(message); }
}

/** Canonical Base blue chips: centralization controls (proxy / blacklist / mint) are expected, not red flags. */
export const BASE_CANONICAL: Record<string, { symbol: string; note: string }> = {
  "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": { symbol: "USDC", note: "Native USDC (Circle); upgradeable proxy with issuer mint/blacklist controls by design." },
  "0x4200000000000000000000000000000000000006": { symbol: "WETH", note: "Canonical OP Stack wrapped ether predeploy." },
  "0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf": { symbol: "cbBTC", note: "Coinbase Wrapped BTC; custodial issuer controls by design." },
  "0xd9aaec86b65d86f6a7b5b1b0c42ffa531710b6ca": { symbol: "USDbC", note: "Bridged USDC (legacy Base bridge token)." },
  "0x50c5725949a6f0c72e6c4a641f24049a917db0cb": { symbol: "DAI", note: "Bridged DAI (canonical bridge)." },
  "0x2ae3f1ec7f1f5012cfeab0185bfc7aa3cf0dec22": { symbol: "cbETH", note: "Coinbase Wrapped Staked ETH; issuer controls by design." },
  "0xc1cba3fcea344f92d9239c08c0568f6f2f0ee452": { symbol: "wstETH", note: "Lido wrapped staked ETH (bridged)." },
  "0x60a3e35cc302bfa44cb288bc5a4f316fdb1adb42": { symbol: "EURC", note: "Circle EURC; upgradeable proxy with issuer controls by design." },
};

const BURN_ADDRS = new Set(["0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"]);
export const BASE_STANDARD_BRIDGE = "0x4200000000000000000000000000000000000010";
export const BASE_LZ_ENDPOINT_V2 = "0x1a44076050125825900e736c501f859c50fe728c";
const BRIDGE_RPC_TIMEOUT_MS = 2500;

export interface BaseBridgeClassification {
  standard: "optimism-mintable-erc20" | null;
  bridgeAddress: string | null;
  bridgeLabel: string | null;
  remoteToken: string | null;
  onChainOwner: string | null;
  ownerRenouncedOrAbsent: boolean | null;
  layerZeroEndpoint: string | null;
  layerZeroLabel: string | null;
  mintBurnRestrictedToStandardBridge: boolean;
}

function decodeAbiAddress(hex: unknown): string | null {
  if (typeof hex !== "string" || !/^0x[0-9a-fA-F]{64}$/.test(hex)) return null;
  return ("0x" + hex.slice(26)).toLowerCase();
}

function decodeAbiBool(hex: unknown): boolean {
  if (typeof hex !== "string" || !/^0x[0-9a-fA-F]{64}$/.test(hex)) return false;
  try { return BigInt(hex) === 1n; } catch { return false; }
}

export const BASE_RPC_DEFAULT = "https://mainnet.base.org";
export const BASE_RPC_FALLBACK = "https://base-rpc.publicnode.com";
const BRIDGE_RPC_FALLBACK_TIMEOUT_MS = 2000;

export type BaseBridgeCheckFailureReason = "http_error" | "timeout" | "network_error" | "invalid_json" | "non_array_response";

export interface BaseBridgeCheckFailure {
  /** Host only; paths, query strings and credentials are never included. */
  endpoint: string;
  reason: BaseBridgeCheckFailureReason;
  httpStatus?: number;
  errorType?: string;
}

/** Outcome of the on-chain bridge permission check (reported as `bridgeCheck`). */
export interface BaseBridgeCheckStatus {
  status: "ok" | "failed";
  /** Host of the RPC endpoint that answered, or null when every endpoint failed. */
  endpoint: string | null;
  fallbackUsed: boolean;
  failures: BaseBridgeCheckFailure[];
}

export interface BaseBridgeInspection {
  classification: BaseBridgeClassification | null;
  check: BaseBridgeCheckStatus;
}

function rpcHost(url: string): string {
  try {
    const u = new URL(url);
    return u.host.toLowerCase() || "invalid-url";
  } catch {
    return "invalid-url";
  }
}

function sameRpcEndpoint(a: string, b: string): boolean {
  try {
    const ua = new URL(a), ub = new URL(b);
    return ua.origin.toLowerCase() === ub.origin.toLowerCase() && ua.pathname.replace(/\/+$/, "") === ub.pathname.replace(/\/+$/, "") && ua.search === ub.search;
  } catch {
    return a.replace(/\/+$/, "") === b.replace(/\/+$/, "");
  }
}

type BatchResult = { ok: true; batch: { id?: number; result?: unknown; error?: unknown }[] } | { ok: false; failure: BaseBridgeCheckFailure };

async function fetchBridgeBatch(addr: string, rpcUrl: string, timeoutMs: number): Promise<BatchResult> {
  const endpoint = rpcHost(rpcUrl);
  const calls = [
    { id: 1, data: "0xee9a31a2" }, // BRIDGE()
    { id: 2, data: "0x628b6910" }, // l2Bridge()
    { id: 3, data: "0xd6c0b2c4" }, // REMOTE_TOKEN()
    { id: 4, data: "0xc01e1bd6" }, // l1Token()
    { id: 5, data: "0x8da5cb5b" }, // owner()
    { id: 6, data: "0x01ffc9a7ec4fc8e300000000000000000000000000000000000000000000000000000000" }, // supportsInterface(IOptimismMintableERC20)
    { id: 7, data: "0x01ffc9a71d1d8b6300000000000000000000000000000000000000000000000000000000" }, // supportsInterface(ILegacyMintableERC20)
    { id: 8, data: "0x5e280f11" }, // endpoint() (LayerZero V2 OFT)
  ];
  let res: Response;
  try {
    res = await fetch(rpcUrl, {
      method: "POST",
      headers: { "content-type": "application/json", ...UA },
      body: JSON.stringify(calls.map((c) => ({ jsonrpc: "2.0", id: c.id, method: "eth_call", params: [{ to: addr, data: c.data }, "latest"] }))),
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (e) {
    const name = (e as { name?: string } | null)?.name ?? "Error";
    const timeout = name === "TimeoutError" || name === "AbortError";
    return { ok: false, failure: { endpoint, reason: timeout ? "timeout" : "network_error", errorType: name } };
  }
  if (!res.ok) return { ok: false, failure: { endpoint, reason: "http_error", httpStatus: res.status } };
  let json: unknown;
  try {
    json = await res.json();
  } catch (e) {
    const name = (e as { name?: string } | null)?.name ?? "Error";
    if (name === "TimeoutError" || name === "AbortError") return { ok: false, failure: { endpoint, reason: "timeout", errorType: name } };
    return { ok: false, failure: { endpoint, reason: "invalid_json", errorType: name } };
  }
  if (!Array.isArray(json)) return { ok: false, failure: { endpoint, reason: "non_array_response" } };
  return { ok: true, batch: json as { id?: number; result?: unknown; error?: unknown }[] };
}

function classifyBridgeBatch(batch: { id?: number; result?: unknown; error?: unknown }[]): BaseBridgeClassification {
  const byId = new Map(batch.map((item) => [item.id, item] as const));

  const bridgeAddress = decodeAbiAddress(byId.get(1)?.result) ?? decodeAbiAddress(byId.get(2)?.result);
  const remoteToken = decodeAbiAddress(byId.get(3)?.result) ?? decodeAbiAddress(byId.get(4)?.result);
  const supportsOpt = decodeAbiBool(byId.get(6)?.result) || decodeAbiBool(byId.get(7)?.result);
  const layerZeroEndpoint = decodeAbiAddress(byId.get(8)?.result);

  const ownerItem = byId.get(5);
  const decodedOwner = decodeAbiAddress(ownerItem?.result);
  let onChainOwner: string | null = null;
  let ownerRenouncedOrAbsent: boolean | null = false;
  if (decodedOwner !== null) {
    onChainOwner = decodedOwner;
    ownerRenouncedOrAbsent = BURN_ADDRS.has(decodedOwner);
  } else if (ownerItem?.error) {
    // Pure OptimismMintableERC20 does not inherit Ownable, so owner() reverts.
    onChainOwner = null;
    ownerRenouncedOrAbsent = true;
  }

  const isCanonicalBridge = bridgeAddress === BASE_STANDARD_BRIDGE;
  const hasRemoteToken = Boolean(remoteToken && !BURN_ADDRS.has(remoteToken));
  const standard = isCanonicalBridge && hasRemoteToken && supportsOpt ? "optimism-mintable-erc20" : null;
  return {
    standard,
    bridgeAddress,
    bridgeLabel: isCanonicalBridge ? "Base L2StandardBridge" : null,
    remoteToken,
    onChainOwner,
    ownerRenouncedOrAbsent,
    layerZeroEndpoint,
    layerZeroLabel: layerZeroEndpoint === BASE_LZ_ENDPOINT_V2 ? "LayerZero V2 Endpoint" : null,
    mintBurnRestrictedToStandardBridge: Boolean(standard === "optimism-mintable-erc20" && ownerRenouncedOrAbsent === true),
  };
}

function logBridgeFailure(addr: string, role: "primary" | "fallback", f: BaseBridgeCheckFailure): void {
  console.warn("viper402 base bridge check: " + role + " RPC failed", JSON.stringify({
    token: addr, endpoint: f.endpoint, reason: f.reason,
    ...(f.httpStatus !== undefined ? { httpStatus: f.httpStatus } : {}),
    ...(f.errorType ? { errorType: f.errorType } : {}),
  }));
}

/**
 * On-chain Base RPC check for standard OptimismMintableERC20 bridge permissions.
 * Batches 8 read-only eth_calls into one HTTP round trip. Tries the configured primary RPC first; if that fails
 * (non-OK status, network error, timeout, invalid JSON, or a non-array response) it retries once against
 * https://base-rpc.publicnode.com, unless the primary already is that endpoint. Fails closed (classification null)
 * when every endpoint fails; every failure is logged and reported in `check`.
 */
export async function inspectBaseBridgeDetailed(addr: string, rpcUrl = BASE_RPC_DEFAULT): Promise<BaseBridgeInspection> {
  const failures: BaseBridgeCheckFailure[] = [];
  const primary = await fetchBridgeBatch(addr, rpcUrl, BRIDGE_RPC_TIMEOUT_MS);
  if (primary.ok) {
    return { classification: classifyBridgeBatch(primary.batch), check: { status: "ok", endpoint: rpcHost(rpcUrl), fallbackUsed: false, failures } };
  }
  failures.push(primary.failure);
  logBridgeFailure(addr, "primary", primary.failure);

  if (!sameRpcEndpoint(rpcUrl, BASE_RPC_FALLBACK)) {
    const fb = await fetchBridgeBatch(addr, BASE_RPC_FALLBACK, BRIDGE_RPC_FALLBACK_TIMEOUT_MS);
    if (fb.ok) {
      console.warn("viper402 base bridge check: fallback RPC used", JSON.stringify({ token: addr, endpoint: rpcHost(BASE_RPC_FALLBACK), primary: rpcHost(rpcUrl) }));
      return { classification: classifyBridgeBatch(fb.batch), check: { status: "ok", endpoint: rpcHost(BASE_RPC_FALLBACK), fallbackUsed: true, failures } };
    }
    failures.push(fb.failure);
    logBridgeFailure(addr, "fallback", fb.failure);
  }
  console.error("viper402 base bridge check: all RPC endpoints failed; failing closed", JSON.stringify({ token: addr, failures }));
  return { classification: null, check: { status: "failed", endpoint: null, fallbackUsed: false, failures } };
}

/** Backwards-compatible wrapper: returns the classification, or null when every RPC endpoint failed. */
export async function inspectBaseBridge(addr: string, rpcUrl = BASE_RPC_DEFAULT): Promise<BaseBridgeClassification | null> {
  return (await inspectBaseBridgeDetailed(addr, rpcUrl)).classification;
}

type Verdict = "SAFE" | "CAUTION" | "BLOCK";
type SourceStatus = "ok" | "stale" | "not_found" | "error" | "timeout" | "rate_limited";

// ---------- upstream shapes (only the fields we read) ----------
type GpHolder = { address?: string; tag?: string; is_contract?: number; percent?: string; is_locked?: number };
type GpDex = { name?: string; liquidity?: string; pair?: string };
export type GoPlusToken = Partial<Record<
  "token_name" | "token_symbol" | "total_supply" | "holder_count" | "is_honeypot" | "buy_tax" | "sell_tax" | "transfer_tax" |
  "is_open_source" | "is_proxy" | "is_mintable" | "can_take_back_ownership" | "hidden_owner" | "owner_change_balance" |
  "selfdestruct" | "is_blacklisted" | "cannot_sell_all" | "cannot_buy" | "transfer_pausable" | "trading_cooldown" |
  "is_anti_whale" | "external_call" | "owner_address" | "creator_address" | "owner_percent" | "creator_percent" |
  "slippage_modifiable" | "personal_slippage_modifiable" | "trust_list" | "honeypot_with_same_creator" | "lp_holder_count", string | null>> & {
  is_in_cex?: { listed?: string; cex_list?: string[] };
  holders?: GpHolder[]; lp_holders?: GpHolder[]; dex?: GpDex[];
};
type GoPlusResponse = { code?: number; message?: string; result?: Record<string, GoPlusToken> };
export type HoneypotResponse = {
  token?: { name?: string; symbol?: string; decimals?: number; totalHolders?: number };
  summary?: { risk?: string; riskLevel?: number; flags?: unknown[] };
  simulationSuccess?: boolean;
  simulationError?: string;
  honeypotResult?: { isHoneypot?: boolean; honeypotReason?: string };
  simulationResult?: { buyTax?: number; sellTax?: number; transferTax?: number; buyGas?: string; sellGas?: string };
  contractCode?: { openSource?: boolean; rootOpenSource?: boolean; isProxy?: boolean; hasProxyCalls?: boolean };
  pair?: { pair?: { name?: string; address?: string; type?: string }; liquidity?: number; createdAtTimestamp?: string };
  router?: string;
};
type DsPair = {
  chainId?: string; dexId?: string; url?: string; pairAddress?: string; labels?: string[];
  baseToken?: { address?: string; name?: string; symbol?: string }; quoteToken?: { address?: string; symbol?: string };
  priceUsd?: string; volume?: { h24?: number }; liquidity?: { usd?: number }; fdv?: number; marketCap?: number; pairCreatedAt?: number;
};
type DsResponse = { pairs?: DsPair[] | null };

// ---------- helpers ----------
const num = (v: unknown): number | null => {
  if (v === null || v === undefined || v === "") return null;
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? n : null;
};
const flag = (v: unknown): boolean | null => (v === "1" || v === 1 ? true : v === "0" || v === 0 ? false : null);
const round = (n: number | null, d = 2) => (n === null ? null : Math.round(n * 10 ** d) / 10 ** d);

function statusOf(e: unknown): SourceStatus {
  if (e instanceof UpstreamError) {
    if (e.status === 404) return "not_found";
    if (e.status === 429) return "rate_limited";
    if (/timeout/.test(e.message)) return "timeout";
  }
  return "error";
}

async function timed<T>(fn: () => Promise<T>): Promise<{ value?: T; status: SourceStatus; ms: number; error?: string }> {
  const t0 = Date.now();
  try {
    return { value: await fn(), status: "ok", ms: Date.now() - t0 };
  } catch (e) {
    return { status: statusOf(e), ms: Date.now() - t0, error: (e as Error).message.slice(0, 160) };
  }
}

const UA = { accept: "application/json", "user-agent": "Viper402/1.5 (+https://viper402.dev)" };

let goplusToken: { value: string; exp: number; key: string } | null = null;
/** Optional authenticated GoPlus access (GOPLUS_APP_KEY / GOPLUS_APP_SECRET): sign = sha1(app_key + time + app_secret). */
async function goplusAuthHeader(cfg: Config): Promise<Record<string, string>> {
  const creds = cfg.goplus;
  if (!creds) return {};
  if (goplusToken && goplusToken.key === creds.appKey && goplusToken.exp > Date.now() + 60_000) return { authorization: goplusToken.value };
  try {
    const time = Math.floor(Date.now() / 1000);
    const digest = await crypto.subtle.digest("SHA-1", new TextEncoder().encode(creds.appKey + time + creds.appSecret));
    const sign = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
    const r = await fetchJson<{ code?: number; result?: { access_token?: string; expires_in?: number } }>("https://api.gopluslabs.io/api/v1/token",
      { method: "POST", headers: { ...UA, "content-type": "application/json" }, body: JSON.stringify({ app_key: creds.appKey, sign, time }), signal: AbortSignal.timeout(2500) }, "goplus:token");
    const tok = r.result?.access_token;
    if (r.code !== 1 || !tok) return {};
    goplusToken = { value: tok, exp: Date.now() + Math.max(300, Math.min(r.result?.expires_in ?? 3600, 86400)) * 1000, key: creds.appKey };
    return { authorization: tok };
  } catch {
    return {}; // fall back to anonymous access
  }
}

async function fetchGoPlusOnce(cfg: Config, addr: string): Promise<GoPlusToken | null> {
  const r = await fetchJson<GoPlusResponse>("https://api.gopluslabs.io/api/v1/token_security/8453?contract_addresses=" + addr,
    { headers: { ...UA, ...(await goplusAuthHeader(cfg)) }, signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS) }, "goplus");
  if (r.code !== 1) throw new UpstreamError("goplus", "code " + r.code + " " + (r.message ?? ""), r.code === 4029 ? 429 : undefined);
  const res = r.result ?? {};
  return res[addr] ?? Object.values(res)[0] ?? null; // {} => token unknown to GoPlus
}

const sleep = (ms: number) => new Promise((res) => setTimeout(res, ms));

/** GoPlus throttles shared egress IPs (code 4029): retry once after a short backoff. */
async function fetchGoPlus(cfg: Config, addr: string): Promise<GoPlusToken | null> {
  try {
    return await fetchGoPlusOnce(cfg, addr);
  } catch (e) {
    if (e instanceof UpstreamError && e.status === 429) { await sleep(350); return fetchGoPlusOnce(cfg, addr); }
    throw e;
  }
}

type HpHolders = { totalSupply?: string; holders?: { address?: string; balance?: string; alias?: string; isContract?: boolean }[] };
/** Honeypot.is top holders, mapped onto the GoPlus holder shape (percent as a fraction string). Used when GoPlus is unavailable. */
async function fetchHoneypotHolders(addr: string): Promise<GpHolder[]> {
  const r = await fetchJson<HpHolders>("https://api.honeypot.is/v1/TopHolders?address=" + addr + "&chainID=8453", { headers: UA, signal: AbortSignal.timeout(2500) }, "honeypot.is:holders");
  let total = 0n;
  try { total = BigInt(r.totalSupply ?? "0"); } catch { total = 0n; }
  if (total <= 0n) return [];
  return (r.holders ?? []).slice(0, 10).map((h) => {
    let pct = 0;
    try { pct = Number((BigInt(h.balance ?? "0") * 1_000_000n) / total) / 1_000_000; } catch { pct = 0; }
    return { address: h.address, tag: h.alias || "", is_contract: h.isContract ? 1 : 0, percent: String(pct), is_locked: 0 };
  });
}

async function fetchHoneypot(addr: string): Promise<HoneypotResponse> {
  return fetchJson<HoneypotResponse>("https://api.honeypot.is/v2/IsHoneypot?address=" + addr + "&chainID=8453",
    { headers: UA, signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS) }, "honeypot.is");
}

type GtPool = {
  attributes?: { address?: string; name?: string; reserve_in_usd?: string; volume_usd?: { h24?: string }; pool_created_at?: string; token_price_usd?: string; fdv_usd?: string; market_cap_usd?: string };
  relationships?: { dex?: { data?: { id?: string } }; base_token?: { data?: { id?: string } }; quote_token?: { data?: { id?: string } } };
};

/** Map GeckoTerminal pools onto the DexScreener pair shape so scoring stays source-agnostic. */
function fromGecko(addr: string, pools: GtPool[]): DsPair[] {
  return pools.map((p) => {
    const a = p.attributes ?? {};
    const baseAddr = (p.relationships?.base_token?.data?.id ?? "").replace(/^base_/, "");
    const quoteAddr = (p.relationships?.quote_token?.data?.id ?? "").replace(/^base_/, "");
    const [baseSym, quoteSym] = (a.name ?? "").split(" / ").map((x) => x.split(" ")[0]);
    const isBase = baseAddr.toLowerCase() === addr;
    return {
      chainId: "base", dexId: p.relationships?.dex?.data?.id ?? undefined, pairAddress: a.address, url: a.address ? "https://www.geckoterminal.com/base/pools/" + a.address : undefined,
      baseToken: { address: isBase ? baseAddr : quoteAddr, symbol: isBase ? baseSym : quoteSym },
      quoteToken: { address: isBase ? quoteAddr : baseAddr, symbol: isBase ? quoteSym : baseSym },
      priceUsd: a.token_price_usd, volume: { h24: num(a.volume_usd?.h24) ?? undefined }, liquidity: { usd: num(a.reserve_in_usd) ?? undefined },
      fdv: num(a.fdv_usd) ?? undefined, marketCap: num(a.market_cap_usd) ?? undefined,
      pairCreatedAt: a.pool_created_at ? Date.parse(a.pool_created_at) : undefined,
    };
  });
}

type HpPair = { ChainID?: number; Pair?: { Name?: string; Tokens?: string[]; Address?: string }; Liquidity?: number; CreatedAtTimestamp?: number };
/** Map Honeypot.is GetPairs onto the DexScreener pair shape (no volume / price data). */
function fromHoneypotPairs(addr: string, pairs: HpPair[]): DsPair[] {
  return pairs.filter((p) => !p.ChainID || p.ChainID === 8453).map((p) => {
    const name = p.Pair?.Name ?? "";
    const dex = name.split(":")[0]?.trim().toLowerCase().replace(/\s+/g, "-") || undefined;
    const other = (p.Pair?.Tokens ?? []).find((t) => t.toLowerCase() !== addr);
    const syms = (name.split(":")[1] ?? "").trim().split("-");
    return {
      chainId: "base", dexId: dex, pairAddress: p.Pair?.Address, url: undefined,
      baseToken: { address: addr }, quoteToken: { address: other, symbol: syms.length === 2 ? syms.find((x, i) => (p.Pair?.Tokens?.[i] ?? "").toLowerCase() !== addr) : undefined },
      liquidity: { usd: num(p.Liquidity) ?? undefined },
      pairCreatedAt: num(p.CreatedAtTimestamp) !== null ? num(p.CreatedAtTimestamp)! * 1000 : undefined,
    };
  });
}

const LIQ_TIMEOUT_MS = 3000;
/**
 * Base DEX pairs. DexScreener (all pairs) first; its Cloudflare edge rate-limits shared Worker egress (HTTP 429 / 1015),
 * so fall back to DexScreener's chain-scoped endpoint, then GeckoTerminal.
 */
async function fetchLiquidity(addr: string): Promise<{ pairs: DsPair[]; source: string }> {
  const errors: unknown[] = [];
  try {
    const r = await fetchJson<DsResponse>("https://api.dexscreener.com/latest/dex/tokens/" + addr, { headers: UA, signal: AbortSignal.timeout(LIQ_TIMEOUT_MS) }, "dexscreener");
    return { pairs: (r.pairs ?? []).filter((p) => p && p.chainId === "base"), source: "dexscreener" };
  } catch (e) { errors.push(e); }
  try {
    const r = await fetchJson<DsPair[] | null>("https://api.dexscreener.com/tokens/v1/base/" + addr, { headers: UA, signal: AbortSignal.timeout(LIQ_TIMEOUT_MS) }, "dexscreener");
    return { pairs: (Array.isArray(r) ? r : []).filter((p) => p && p.chainId === "base"), source: "dexscreener" };
  } catch (e) { errors.push(e); }
  try {
    const r = await fetchJson<{ data?: GtPool[] }>("https://api.geckoterminal.com/api/v2/networks/base/tokens/" + addr + "/pools?page=1", { headers: UA, signal: AbortSignal.timeout(LIQ_TIMEOUT_MS) }, "geckoterminal");
    return { pairs: fromGecko(addr, r.data ?? []), source: "geckoterminal" };
  } catch (e) {
    // GeckoTerminal answers 404 for tokens it has never indexed: no pools.
    if (e instanceof UpstreamError && e.status === 404) return { pairs: [], source: "geckoterminal" };
    errors.push(e);
  }
  try {
    const r = await fetchJson<HpPair[] | null>("https://api.honeypot.is/v1/GetPairs?address=" + addr + "&chainID=8453", { headers: UA, signal: AbortSignal.timeout(LIQ_TIMEOUT_MS) }, "honeypot.is:pairs");
    return { pairs: fromHoneypotPairs(addr, Array.isArray(r) ? r : []), source: "honeypot.is" };
  } catch (e) { errors.push(e); }
  const rl = errors.some((e) => e instanceof UpstreamError && e.status === 429);
  const msg = errors.map((e) => (e as Error).message.replace(/\s+/g, " ").slice(0, 70)).join(" | ");
  throw new UpstreamError("liquidity", msg, rl ? 429 : (errors[0] as UpstreamError)?.status);
}

// ---------- last-good fallback ----------
/** How long a last-good upstream payload may stand in when a source is rate-limited / down (per Cloudflare colo). */
const STALE_TTL_SECONDS = 3600;
type Stale<T> = { at: number; value: T };

/**
 * Runs a source; on success stores a last-good copy, on failure serves that copy (status "stale") if it is < 1h old.
 * Shared Worker egress IPs get throttled by GoPlus (4029) and DexScreener / GeckoTerminal (Cloudflare 1015).
 */
async function withLastGood<T>(name: string, addr: string, fn: () => Promise<T>): Promise<{ value?: T; status: SourceStatus; ms: number; error?: string; staleAgeS?: number }> {
  const r = await timed(fn);
  const key = cacheKey("base-src-v1", name, addr);
  if (r.status === "ok") {
    if (r.value !== null && r.value !== undefined) await cacheSet(key, { at: Date.now(), value: r.value } satisfies Stale<T>, STALE_TTL_SECONDS);
    return r;
  }
  if (r.status === "not_found") return r;
  const hit = await cacheGet<Stale<T>>(key);
  if (hit && Date.now() - hit.at < STALE_TTL_SECONDS * 1000) return { value: hit.value, status: "stale", ms: r.ms, error: r.error, staleAgeS: Math.round((Date.now() - hit.at) / 1000) };
  return r;
}

// ---------- report ----------
export interface BasePreflightReport {
  verdict: Verdict;
  riskScore: number;
  chain: "base";
  chainId: 8453;
  address: string;
  token: { name: string | null; symbol: string | null; decimals: number | null; totalSupply: string | null; priceUsd: number | null; fdvUsd: number | null; marketCapUsd: number | null; canonical: boolean; canonicalNote?: string };
  flags: string[];
  notes: string[];
  taxes: { buyPct: number | null; sellPct: number | null; transferPct: number | null; source: string | null; goplus: { buyPct: number | null; sellPct: number | null }; honeypotIs: { buyPct: number | null; sellPct: number | null; transferPct: number | null } };
  contract: Record<string, boolean | string | null>;
  bridge?: BaseBridgeClassification;
  /** Present when the on-chain bridge check ran: which RPC endpoint answered, and any endpoint failures. */
  bridgeCheck?: BaseBridgeCheckStatus;
  liquidity: { totalUsd: number | null; topPairUsd: number | null; volume24hUsd: number | null; pairCount: number; primaryDex: string | null; topPair: { dex: string | null; pairAddress: string | null; quoteSymbol: string | null; url: string | null; createdAt: string | null; ageDays: number | null } | null; lpHolderCount: number | null; lpLockedOrBurnedPct: number | null; source: string | null };
  holders: { source: string | null; count: number | null; top10Pct: number | null; top10EoaPct: number | null; ownerPct: number | null; creatorPct: number | null; top: { address: string; pct: number; isContract: boolean; isLocked: boolean; tag: string | null }[] };
  execution: { simulationSuccess: boolean | null; honeypot: boolean | null; honeypotReason: string | null; buyGas: string | null; sellGas: string | null; router: string | null; amountUsd: number | null; estPriceImpactPct: number | null; recommendedSlippageBps: number | null };
  sources: Record<"goplus" | "honeypotIs" | "dexscreener", { status: SourceStatus; ms: number; servedBy?: string; staleAgeS?: number; error?: string }>;
  latencyMs: number;
  cached: boolean;
}

/** Pure scoring over raw upstream payloads (exported for tests). */
export function scoreBaseToken(
  address: string,
  gp: GoPlusToken | null | undefined, gpStatus: SourceStatus,
  hp: HoneypotResponse | null | undefined, hpStatus: SourceStatus,
  pairs: DsPair[] | null | undefined, dsStatus: SourceStatus, liqSourceName = "dexscreener",
  fallbackHolders?: GpHolder[] | null,
  bridge?: BaseBridgeClassification | null,
): Omit<BasePreflightReport, "execution" | "latencyMs" | "cached" | "sources"> & { _hp: HoneypotResponse | null; _gp: GoPlusToken | null } {
  const addr = address.toLowerCase();
  const canon = BASE_CANONICAL[addr];
  const block: string[] = [];
  const caution: string[] = [];
  const notes: string[] = [];
  let score = 0;
  const add = (list: string[], f: string, w: number) => { if (!list.includes(f)) { list.push(f); score += w; } };

  const okish = (st: SourceStatus) => st === "ok" || st === "stale";
  const g = okish(gpStatus) && gp ? gp : null;
  const h = okish(hpStatus) && hp ? hp : null;
  const ds = okish(dsStatus) ? pairs ?? [] : null;

  // ---- taxes (GoPlus: fraction strings; Honeypot.is: percent numbers) ----
  const gpBuy = g ? (num(g.buy_tax) === null ? null : num(g.buy_tax)! * 100) : null;
  const gpSell = g ? (num(g.sell_tax) === null ? null : num(g.sell_tax)! * 100) : null;
  const hs = h?.simulationSuccess ? h.simulationResult : undefined;
  const hpBuy = num(hs?.buyTax), hpSell = num(hs?.sellTax), hpXfer = num(hs?.transferTax);
  const maxOf = (...v: (number | null)[]) => { const f = v.filter((x): x is number => x !== null); return f.length ? Math.max(...f) : null; };
  const buyPct = maxOf(gpBuy, hpBuy), sellPct = maxOf(gpSell, hpSell);
  const xferPct = maxOf(g ? (num(g.transfer_tax) === null ? null : num(g.transfer_tax)! * 100) : null, hpXfer);

  // ---- contract ----
  const c = {
    verified: g ? flag(g.is_open_source) : h?.contractCode?.openSource ?? null,
    proxy: g ? flag(g.is_proxy) : h?.contractCode?.isProxy ?? null,
    mintable: g ? flag(g.is_mintable) : null,
    ownerAddress: g?.owner_address ?? null,
    ownershipRenounced: g?.owner_address ? BURN_ADDRS.has(g.owner_address.toLowerCase()) : null,
    hiddenOwner: g ? flag(g.hidden_owner) : null,
    canTakeBackOwnership: g ? flag(g.can_take_back_ownership) : null,
    ownerChangeBalance: g ? flag(g.owner_change_balance) : null,
    selfdestruct: g ? flag(g.selfdestruct) : null,
    blacklist: g ? flag(g.is_blacklisted) : null,
    transferPausable: g ? flag(g.transfer_pausable) : null,
    tradingCooldown: g ? flag(g.trading_cooldown) : null,
    antiWhale: g ? flag(g.is_anti_whale) : null,
    slippageModifiable: g ? flag(g.slippage_modifiable) : null,
    externalCall: g ? flag(g.external_call) : null,
    cannotSellAll: g ? flag(g.cannot_sell_all) : null,
    cannotBuy: g ? flag(g.cannot_buy) : null,
    creatorAddress: g?.creator_address ?? null,
    goplusTrustList: g ? flag(g.trust_list) : null,
    cexListed: g ? flag(g.is_in_cex?.listed) : null,
  };

  // ---- liquidity ----
  const sorted = (ds ?? []).slice().sort((a, b) => (b.liquidity?.usd ?? 0) - (a.liquidity?.usd ?? 0));
  const top = sorted[0];
  let totalUsd: number | null = ds ? sorted.reduce((s, p) => s + (num(p.liquidity?.usd) ?? 0), 0) : null;
  let topPairUsd: number | null = ds ? num(top?.liquidity?.usd) ?? 0 : null;
  let liqSource: string | null = ds ? liqSourceName : null;
  if (totalUsd === null && h?.pair && num(h.pair.liquidity) !== null) {
    totalUsd = topPairUsd = num(h.pair.liquidity); liqSource = "honeypot.is";
  }
  const volByDex = new Map<string, number>();
  for (const p of sorted) volByDex.set(p.dexId ?? "unknown", (volByDex.get(p.dexId ?? "unknown") ?? 0) + (num(p.liquidity?.usd) ?? 0));
  const primaryDex = [...volByDex.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
  const createdMs = num(top?.pairCreatedAt) ?? (num(h?.pair?.createdAtTimestamp) !== null ? num(h?.pair?.createdAtTimestamp)! * 1000 : null);
  const lpHolders = g?.lp_holders ?? [];
  const lpLocked = g && lpHolders.length
    ? lpHolders.reduce((s, x) => s + ((x.is_locked === 1 || BURN_ADDRS.has((x.address ?? "").toLowerCase())) ? (num(x.percent) ?? 0) : 0), 0) * 100
    : null;
  const tokenPair = sorted.find((p) => p.baseToken?.address?.toLowerCase() === addr);

  // ---- holders ----
  const pairAddrs = new Set<string>([...sorted.map((p) => (p.pairAddress ?? "").toLowerCase()), ...(g?.dex ?? []).map((d) => (d.pair ?? "").toLowerCase())]);
  const holderList = g?.holders ?? fallbackHolders ?? undefined;
  const holders = (holderList ?? []).slice(0, 10).map((x) => ({
    address: (x.address ?? "").toLowerCase(), pct: round((num(x.percent) ?? 0) * 100, 3) ?? 0,
    isContract: x.is_contract === 1, isLocked: x.is_locked === 1, tag: x.tag || null,
  }));
  const top10Pct = holderList ? round(holders.reduce((s, x) => s + x.pct, 0)) : null;
  // Honeypot.is holder data has no reliable contract / LP classification, so EOA concentration is only derived from GoPlus.
  const top10EoaPct = g?.holders
    ? round(holders.filter((x) => !x.isContract && !x.isLocked && !pairAddrs.has(x.address) && !BURN_ADDRS.has(x.address)).reduce((s, x) => s + x.pct, 0))
    : null;

  // ---- rules ----
  const notFound = (!okish(gpStatus) || !gp) && hpStatus === "not_found" && ds !== null && sorted.length === 0;
  if (notFound) add(block, "TOKEN_NOT_FOUND", 90);
  const hpHoney = h?.honeypotResult?.isHoneypot === true;
  if (flag(g?.is_honeypot) === true || hpHoney) add(block, "HONEYPOT", 100);
  if (c.cannotSellAll) add(block, "CANNOT_SELL_ALL", 90);
  const gpOwnerRenouncedOrEmpty = !c.ownerAddress || BURN_ADDRS.has(c.ownerAddress.toLowerCase());
  const standardBridgeDowngrade = Boolean(
    bridge?.mintBurnRestrictedToStandardBridge &&
    gpOwnerRenouncedOrEmpty &&
    c.verified === true &&
    c.proxy !== true &&
    c.canTakeBackOwnership !== true,
  );
  if (c.ownerChangeBalance) {
    if (standardBridgeDowngrade) {
      add(caution, "STANDARD_BRIDGE_MINT_BURN", 10);
      notes.push(
        "GoPlus reports owner_change_balance, but on-chain checks confirm standard OptimismMintableERC20 mint/burn restricted to " +
        (bridge!.bridgeLabel ?? "Base L2StandardBridge") + " (" + bridge!.bridgeAddress + ") with no active contract owner. Downgraded from BLOCK to CAUTION."
      );
      if (bridge?.layerZeroEndpoint === BASE_LZ_ENDPOINT_V2) {
        notes.push(
          "Contract also integrates LayerZero V2 OFT via " + bridge.layerZeroLabel + " (" + bridge.layerZeroEndpoint + "); OFT burns only from msg.sender and contract owner() is renounced."
        );
      }
    } else {
      add(block, "OWNER_CAN_CHANGE_BALANCE", 90);
      notes.push("GoPlus reports a privileged address can modify holder balances (also seen on bridged mint/burn tokens); fail-closed BLOCK unless you accept that trust assumption.");
    }
  }
  if (c.selfdestruct) add(block, "SELFDESTRUCT", 90);
  if (c.cannotBuy) add(block, "CANNOT_BUY", 80);
  if (buyPct !== null && buyPct >= 15) add(block, "BUY_TAX_GTE_15", 85);
  if (sellPct !== null && sellPct >= 15) add(block, "SELL_TAX_GTE_15", 85);
  if (!canon && totalUsd !== null && totalUsd < 1000) add(block, totalUsd <= 0 ? "NO_LIQUIDITY" : "LIQUIDITY_LT_1K", 80);

  if (canon) {
    notes.push(canon.note);
    if (c.proxy) notes.push("Upgradeable proxy (expected for this canonical asset).");
    if (c.blacklist || c.transferPausable || c.mintable) notes.push("Issuer mint / pause / blacklist controls exist (expected for this canonical asset).");
  } else {
    if (c.proxy) add(caution, "UPGRADEABLE_PROXY", 15);
    if (c.mintable) add(caution, "MINTABLE", 12);
    if (c.transferPausable) add(caution, "TRANSFER_PAUSABLE", 12);
    if (c.blacklist) add(caution, "BLACKLIST", 10);
    if (c.verified === false) add(caution, "UNVERIFIED_SOURCE", 20);
    if (c.hiddenOwner) add(caution, "HIDDEN_OWNER", 15);
    if (c.canTakeBackOwnership) add(caution, "CAN_TAKE_BACK_OWNERSHIP", 15);
    if (c.tradingCooldown) add(caution, "TRADING_COOLDOWN", 8);
    if (c.slippageModifiable) add(caution, "TAX_MODIFIABLE", 12);
    if (c.externalCall) add(caution, "EXTERNAL_CALL", 5);
    if (c.antiWhale) notes.push("Anti-whale max-tx / max-wallet limits are present.");
    if (g && flag(g.honeypot_with_same_creator) === true) add(caution, "CREATOR_DEPLOYED_HONEYPOT", 20);
    if (h && h.simulationSuccess === false && !hpHoney && !notFound) add(caution, "SIMULATION_FAILED", 15);
    const maxTax = maxOf(buyPct, sellPct, xferPct);
    if (maxTax !== null && maxTax >= 3 && maxTax < 15) add(caution, "MODERATE_TAX", 12);
    if (totalUsd !== null && totalUsd >= 1000 && totalUsd < 25000) add(caution, "LOW_LIQUIDITY", 15);
    if (top10EoaPct !== null && top10EoaPct > 40) add(caution, "HIGH_HOLDER_CONCENTRATION", 15);
    if (createdMs !== null && Date.now() - createdMs < 24 * 3600 * 1000) add(caution, "NEW_PAIR_LT_24H", 10);
  }
  const missing = [!okish(gpStatus) && !notFound ? "goplus" : null, !okish(hpStatus) && !notFound ? "honeypot.is" : null, !okish(dsStatus) ? "dexscreener/geckoterminal" : null].filter(Boolean);
  const stale = [gpStatus === "stale" ? "goplus" : null, hpStatus === "stale" ? "honeypot.is" : null, dsStatus === "stale" ? "liquidity" : null].filter(Boolean);
  if (stale.length) notes.push("Served from last-good cache (< 1h old) because the live source was throttled: " + stale.join(", ") + ".");
  if (missing.length) { add(caution, "INCOMPLETE_COVERAGE", 10); notes.push("Unavailable sources: " + missing.join(", ") + "."); }
  if (totalUsd === null) add(caution, "LIQUIDITY_UNKNOWN", 10);

  const verdict: Verdict = block.length ? "BLOCK" : caution.length ? "CAUTION" : "SAFE";
  let riskScore = Math.min(100, score);
  if (verdict === "BLOCK") riskScore = Math.max(80, riskScore);
  else if (verdict === "CAUTION") riskScore = Math.min(79, Math.max(25, riskScore));
  else riskScore = Math.min(canon ? 5 : 24, riskScore);

  const totalSupply = g?.total_supply ?? null;
  return {
    verdict, riskScore, chain: "base", chainId: 8453, address: addr,
    token: {
      name: g?.token_name ?? h?.token?.name ?? tokenPair?.baseToken?.name ?? null,
      symbol: g?.token_symbol ?? h?.token?.symbol ?? tokenPair?.baseToken?.symbol ?? null,
      decimals: num(h?.token?.decimals),
      totalSupply,
      priceUsd: num(tokenPair?.priceUsd),
      fdvUsd: num(tokenPair?.fdv), marketCapUsd: num(tokenPair?.marketCap),
      canonical: Boolean(canon), ...(canon ? { canonicalNote: canon.note } : {}),
    },
    flags: [...block, ...caution], notes,
    taxes: {
      buyPct: round(buyPct), sellPct: round(sellPct), transferPct: round(xferPct),
      source: gpBuy !== null && hpBuy !== null ? "max(goplus, honeypot.is)" : gpBuy !== null ? "goplus" : hpBuy !== null ? "honeypot.is" : null,
      goplus: { buyPct: round(gpBuy), sellPct: round(gpSell) },
      honeypotIs: { buyPct: round(hpBuy), sellPct: round(hpSell), transferPct: round(hpXfer) },
    },
    contract: c,
    ...(bridge ? { bridge } : {}),
    liquidity: {
      totalUsd: round(totalUsd), topPairUsd: round(topPairUsd),
      // Honeypot.is pair data carries no volume: report null rather than 0.
      volume24hUsd: ds && liqSourceName !== "honeypot.is" ? round(sorted.reduce((s, p) => s + (num(p.volume?.h24) ?? 0), 0)) : null,
      pairCount: sorted.length, primaryDex,
      topPair: top ? {
        dex: top.dexId ?? null, pairAddress: top.pairAddress ?? null,
        quoteSymbol: (top.baseToken?.address?.toLowerCase() === addr ? top.quoteToken?.symbol : top.baseToken?.symbol) ?? null,
        url: top.url ?? null,
        createdAt: createdMs !== null ? new Date(createdMs).toISOString() : null,
        ageDays: createdMs !== null ? round((Date.now() - createdMs) / 86400000, 1) : null,
      } : h?.pair?.pair ? { dex: h.pair.pair.type ?? null, pairAddress: h.pair.pair.address ?? null, quoteSymbol: null, url: null, createdAt: createdMs !== null ? new Date(createdMs).toISOString() : null, ageDays: createdMs !== null ? round((Date.now() - createdMs) / 86400000, 1) : null } : null,
      lpHolderCount: num(g?.lp_holder_count), lpLockedOrBurnedPct: round(lpLocked), source: liqSource,
    },
    holders: {
      source: g?.holders ? "goplus" : fallbackHolders ? "honeypot.is" : null,
      count: num(g?.holder_count) ?? num(h?.token?.totalHolders),
      top10Pct, top10EoaPct,
      ownerPct: g ? round((num(g.owner_percent) ?? 0) * 100, 3) : null,
      creatorPct: g ? round((num(g.creator_percent) ?? 0) * 100, 3) : null,
      top: holders,
    },
    _hp: h, _gp: g,
  };
}

export async function runBasePreflight(cfg: Config, body: unknown): Promise<BasePreflightReport> {
  const t0 = Date.now();
  const b = (body && typeof body === "object" && !Array.isArray(body) ? body : {}) as Record<string, unknown>;
  const raw = typeof b.address === "string" ? b.address : typeof b.token === "string" ? b.token : "";
  const address = raw.trim();
  if (!EVM_ADDRESS_RE.test(address)) throw new BasePreflightInputError("INVALID_ADDRESS", "address must be a 0x-prefixed 40-hex-character Base (EVM) token contract address.");
  let amountUsd: number | null = null;
  if (b.amountUsd !== undefined && b.amountUsd !== null) {
    const a = Number(b.amountUsd);
    if (!Number.isFinite(a) || a <= 0 || a > 1e9) throw new BasePreflightInputError("INVALID_AMOUNT", "amountUsd must be a positive number.");
    amountUsd = a;
  }
  const addr = address.toLowerCase();
  const key = cacheKey("base-preflight-v1", addr);
  type Cached = Omit<BasePreflightReport, "execution" | "latencyMs" | "cached"> & { _exec: Omit<BasePreflightReport["execution"], "amountUsd" | "estPriceImpactPct" | "recommendedSlippageBps"> };
  let core = await cacheGet<Cached>(key);
  const cached = Boolean(core);
  if (!core) {
    const [gp, hp, ds] = await Promise.all([withLastGood("goplus", addr, () => fetchGoPlus(cfg, addr)), withLastGood("honeypot", addr, () => fetchHoneypot(addr)), withLastGood("liquidity", addr, () => fetchLiquidity(addr))]);
    const gpStatus: SourceStatus = gp.status === "ok" && !gp.value ? "not_found" : gp.status;
    const usable = (st: SourceStatus) => st === "ok" || st === "stale";
    if (!usable(gp.status) && !usable(hp.status) && hp.status !== "not_found") {
      throw new UpstreamError("base-security", "GoPlus (" + gp.status + ") and Honeypot.is (" + hp.status + ") both unavailable", 502);
    }
    // GoPlus down: still get holder concentration from Honeypot.is top holders.
    const hpHolders = !usable(gp.status) && usable(hp.status) ? await fetchHoneypotHolders(addr).catch(() => null) : null;
    // When GoPlus flags owner_change_balance on a non-canonical token, verify on-chain whether mint/burn is restricted to Base's standard bridge.
    let bridgeInspection: BaseBridgeInspection | null = null;
    if (usable(gp.status) && flag(gp.value?.owner_change_balance) === true && !BASE_CANONICAL[addr]) {
      try {
        bridgeInspection = await inspectBaseBridgeDetailed(addr, cfg.baseRpcUrl);
      } catch (e) {
        const errorType = (e as { name?: string } | null)?.name ?? "Error";
        console.error("viper402 base bridge check: unexpected error; failing closed", JSON.stringify({ token: addr, errorType }));
        bridgeInspection = { classification: null, check: { status: "failed", endpoint: null, fallbackUsed: false, failures: [{ endpoint: rpcHost(cfg.baseRpcUrl), reason: "network_error", errorType }] } };
      }
    }
    const bridge = bridgeInspection?.classification ?? null;
    const s = scoreBaseToken(addr, gp.value, gpStatus, hp.value, hp.status, ds.value?.pairs, ds.status, ds.value?.source, hpHolders, bridge);
    const { _hp, _gp, ...scored } = s;
    const rest = bridgeInspection ? { ...scored, bridgeCheck: bridgeInspection.check } : scored;
    void _gp;
    core = {
      ...rest,
      sources: {
        goplus: { status: gpStatus, ms: gp.ms, ...(gp.staleAgeS !== undefined ? { staleAgeS: gp.staleAgeS } : {}), ...(gp.error ? { error: gp.error } : {}) },
        honeypotIs: { status: hp.status, ms: hp.ms, ...(hp.staleAgeS !== undefined ? { staleAgeS: hp.staleAgeS } : {}), ...(hp.error && hp.status !== "not_found" ? { error: hp.error } : {}) },
        dexscreener: { status: ds.status, ms: ds.ms, ...(ds.value ? { servedBy: ds.value.source } : {}), ...(ds.staleAgeS !== undefined ? { staleAgeS: ds.staleAgeS } : {}), ...(ds.error ? { error: ds.error } : {}) },
      },
      _exec: {
        simulationSuccess: _hp?.simulationSuccess ?? null,
        honeypot: _hp?.honeypotResult?.isHoneypot ?? (flag(s._gp?.is_honeypot) ?? null),
        honeypotReason: _hp?.honeypotResult?.honeypotReason ?? null,
        buyGas: _hp?.simulationResult?.buyGas ?? null, sellGas: _hp?.simulationResult?.sellGas ?? null,
        router: _hp?.router ?? null,
      },
    };
    // Only cache complete-ish answers; a degraded upstream should be retried soon.
    if (gp.status === "ok" && (hp.status === "ok" || hp.status === "not_found") && ds.status === "ok") await cacheSet(key, core, cfg.cacheTtlSeconds);
  }
  const { _exec, ...report } = core;
  const pool = report.liquidity.topPairUsd;
  // Constant-product approximation: impact ~= trade / (pool side liquidity) where side ~= pool / 2.
  const impact = amountUsd !== null && pool && pool > 0 ? Math.min(100, (amountUsd / (pool / 2 + amountUsd)) * 100) : null;
  const sellTax = report.taxes.sellPct ?? 0, buyTax = report.taxes.buyPct ?? 0;
  const slippageBps = impact !== null ? Math.min(5000, Math.max(50, Math.ceil(impact * 100 * 1.5 + Math.max(buyTax, sellTax) * 100 + 50))) : null;
  const flags = report.flags.slice();
  let { verdict, riskScore } = report;
  if (impact !== null && impact >= 5 && !report.token.canonical && verdict !== "BLOCK") {
    flags.push("HIGH_PRICE_IMPACT");
    verdict = "CAUTION"; riskScore = Math.min(79, Math.max(25, riskScore + 10));
  }
  return {
    ...report, verdict, riskScore, flags,
    execution: { ..._exec, amountUsd, estPriceImpactPct: round(impact, 3), recommendedSlippageBps: slippageBps },
    latencyMs: Date.now() - t0,
    cached,
  };
}
