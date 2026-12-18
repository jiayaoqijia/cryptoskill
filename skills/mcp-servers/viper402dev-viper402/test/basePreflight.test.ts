import { test } from "node:test";
import assert from "node:assert/strict";
import app from "../src/index.js";
import { BASE_LZ_ENDPOINT_V2, BASE_STANDARD_BRIDGE, runBasePreflight, scoreBaseToken } from "../src/services/basePreflight.js";
import { createHash } from "node:crypto";

const SOL_PAY_TO = "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF";
const BASE_PAY_TO = "0x45E1fF583b212444f95bce73aCd1F6ec33EC7FCB";
const TOKEN = "0x532f27101965dd16442E59d40670FaF5eBB142E4";
const USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913";

const mkEnv = (extra: Record<string, unknown> = {}) => ({
  SOLANA_PAY_TO: SOL_PAY_TO,
  BASE_PAY_TO,
  PUBLIC_BASE_URL: "https://api.viper402.dev",
  SOLANA_RPC_URL: "https://rpc.invalid.example",
  RATE_LIMITER: {
    idFromName: (n: string) => n,
    get: () => ({ checkAndIncrement: async (limit: number) => ({ allowed: true, remaining: limit - 1 }), claim: async () => true, checkNonce: async () => true }),
  },
  ...extra,
}) as never;
const ctx = { waitUntil() {}, passThroughOnException() {} } as never;
const post = (body: unknown, headers: Record<string, string> = { "X-Viper402-Free-Tier": "1" }) =>
  app.fetch(new Request("https://api.viper402.dev/v1/base/preflight", { method: "POST", headers: { "content-type": "application/json", "cf-connecting-ip": "203.0.113.9", ...headers }, body: JSON.stringify(body) }), mkEnv(), ctx);

// ---------- fixtures ----------
const gpClean = (o: Record<string, unknown> = {}) => ({
  token_name: "Brett", token_symbol: "BRETT", total_supply: "10000000000", holder_count: "900000",
  is_honeypot: "0", buy_tax: "0", sell_tax: "0", transfer_tax: "0", is_open_source: "1", is_proxy: "0", is_mintable: "0",
  can_take_back_ownership: "0", hidden_owner: "0", owner_change_balance: "0", selfdestruct: "0", is_blacklisted: "0",
  cannot_sell_all: "0", cannot_buy: "0", transfer_pausable: "0", trading_cooldown: "0", is_anti_whale: "0", external_call: "0",
  owner_address: "0x0000000000000000000000000000000000000000", owner_percent: "0", creator_percent: "0", slippage_modifiable: "0",
  honeypot_with_same_creator: "0", lp_holder_count: "28",
  holders: [
    { address: "0x1111111111111111111111111111111111111111", is_contract: 0, percent: "0.12", is_locked: 0 },
    { address: "0xpool000000000000000000000000000000000001", is_contract: 1, percent: "0.30", is_locked: 0 },
    { address: "0x2222222222222222222222222222222222222222", is_contract: 0, percent: "0.05", is_locked: 0 },
  ],
  lp_holders: [{ address: "0x000000000000000000000000000000000000dead", percent: "0.9", is_locked: 1 }],
  dex: [{ name: "UniswapV3", liquidity: "100000", pair: "0xpair00000000000000000000000000000000001" }],
  ...o,
});
const hpClean = (o: Record<string, unknown> = {}) => ({
  token: { name: "Brett", symbol: "BRETT", decimals: 18, totalHolders: 900000 },
  summary: { risk: "low", riskLevel: 1, flags: [] },
  simulationSuccess: true,
  honeypotResult: { isHoneypot: false },
  simulationResult: { buyTax: 0, sellTax: 0, transferTax: 0, buyGas: "200000", sellGas: "150000" },
  contractCode: { openSource: true, rootOpenSource: true, isProxy: false, hasProxyCalls: false },
  pair: { pair: { name: "Uniswap V3: WETH-BRETT", address: "0xpair00000000000000000000000000000000001", type: "UniswapV3" }, liquidity: 800000, createdAtTimestamp: "1709041137" },
  router: "0x2626664c2603336E57B271c5C0b26F421741e481",
  ...o,
});
const dsPairs = (liq: number[] = [600000, 400000], addr = TOKEN) => liq.map((usd, i) => ({
  chainId: "base", dexId: i === 0 ? "uniswap" : "aerodrome", url: "https://dexscreener.com/base/0xpair" + i, pairAddress: "0xpair" + i,
  baseToken: { address: addr, name: "Brett", symbol: "BRETT" }, quoteToken: { address: "0x4200000000000000000000000000000000000006", symbol: "WETH" },
  priceUsd: "0.0026", volume: { h24: 50000 }, liquidity: { usd }, fdv: 26000000, marketCap: 26000000, pairCreatedAt: 1709041137000,
}));

type Upstream = { gp?: unknown; gpCode?: number; gpCodeOnce?: number; hp?: unknown; hpStatus?: number; ds?: unknown; ds429?: boolean; gt?: unknown; hpPairs?: unknown; hpHolders?: unknown; baseRpc?: RpcResponder; fallbackRpc?: RpcResponder; fail?: ("gp" | "hp" | "ds" | "gt")[] };
type RpcCall = { id: number; params: [{ to: string; data: string }, string] };
/** Returns a JSON body, or a Response to simulate an HTTP / body failure. */
type RpcResponder = (calls: RpcCall[]) => unknown;
function mockUpstreams(u: Upstream) {
  const real = globalThis.fetch;
  const seen: string[] = [];
  const rpcCalls: string[] = [];
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (url.startsWith("https://mainnet.base.org") || url.startsWith("https://base-rpc.publicnode.com")) {
      rpcCalls.push(url);
      const responder = url.startsWith("https://base-rpc.publicnode.com") ? u.fallbackRpc : u.baseRpc;
      if (!responder) return new Response("rpc unavailable", { status: 503 });
      const out = responder(JSON.parse(String(init?.body ?? "[]")));
      return out instanceof Response ? out : Response.json(out);
    }
    if (/gopluslabs|honeypot\.is|dexscreener|geckoterminal/.test(url)) seen.push(url);
    if (url.startsWith("https://api.gopluslabs.io/")) {
      if (u.fail?.includes("gp")) throw new TypeError("network");
      const addr = new URL(url).searchParams.get("contract_addresses")!;
      if (u.gpCodeOnce !== undefined && seen.filter((x) => x.includes("gopluslabs")).length === 1) return Response.json({ code: u.gpCodeOnce, message: "too many requests", result: {} });
      if (u.gpCode !== undefined && u.gpCode !== 1) return Response.json({ code: u.gpCode, message: "too many requests", result: {} });
      return Response.json({ code: 1, message: "OK", result: u.gp === null ? {} : { [addr]: u.gp ?? gpClean() } });
    }
    if (url.startsWith("https://api.honeypot.is/v1/GetPairs")) return u.hpPairs === undefined ? new Response("bad gateway", { status: 502 }) : Response.json(u.hpPairs);
    if (url.startsWith("https://api.honeypot.is/v1/TopHolders")) return u.hpHolders === undefined ? new Response("bad gateway", { status: 502 }) : Response.json(u.hpHolders);
    if (url.startsWith("https://api.honeypot.is/")) {
      if (u.fail?.includes("hp")) return new Response("bad gateway", { status: 502 });
      if (u.hpStatus === 404) return Response.json({ code: 404, error: "Token not found" }, { status: 404 });
      return Response.json(u.hp ?? hpClean());
    }
    if (url.startsWith("https://api.dexscreener.com/")) {
      if (u.fail?.includes("ds")) throw new DOMException("timed out", "TimeoutError");
      if (u.ds429) return new Response("error code: 1015", { status: 429 });
      return Response.json({ schemaVersion: "1.0.0", pairs: u.ds === undefined ? dsPairs() : u.ds });
    }
    if (url.startsWith("https://facilitator.payai.network/")) return real(input as never);
    if (url.startsWith("https://api.geckoterminal.com/")) {
      if (u.fail?.includes("gt") || u.gt === undefined) return new Response("rate limited", { status: 429 });
      return Response.json(u.gt);
    }
    throw new Error("unexpected fetch in test: " + url);
  }) as typeof fetch;
  return { seen, rpcCalls, restore: () => { globalThis.fetch = real; } };
}
async function run(u: Upstream, body: unknown = { address: TOKEN }, env: Record<string, unknown> = {}) {
  const m = mockUpstreams(u);
  const logs: string[] = [];
  const ow = console.warn, oe = console.error;
  console.warn = (...a: unknown[]) => { logs.push(a.map(String).join(" ")); };
  console.error = (...a: unknown[]) => { logs.push(a.map(String).join(" ")); };
  try {
    const r = Object.keys(env).length
      ? await app.fetch(new Request("https://api.viper402.dev/v1/base/preflight", { method: "POST", headers: { "content-type": "application/json", "cf-connecting-ip": "203.0.113.9", "X-Viper402-Free-Tier": "1" }, body: JSON.stringify(body) }), mkEnv(env), ctx)
      : await post(body);
    return { status: r.status, json: (await r.json()) as Record<string, any>, seen: m.seen, rpcCalls: m.rpcCalls, logs, headers: r.headers };
  } finally { console.warn = ow; console.error = oe; m.restore(); }
}

// ---------- input validation ----------
test("base preflight: invalid / missing address => 400 INVALID_ADDRESS, no upstream calls", async () => {
  for (const body of [{ address: "0x1234" }, { address: "0xZZ2f27101965dd16442E59d40670FaF5eBB142E4" }, { address: TOKEN + "00" }, {}, { address: 123 }, { mint: TOKEN }]) {
    const r = await run({}, body);
    assert.equal(r.status, 400, JSON.stringify(body));
    assert.equal(r.json.error, "INVALID_ADDRESS");
    assert.equal(r.seen.length, 0);
  }
  const bad = await run({}, { address: TOKEN, amountUsd: -5 });
  assert.equal(bad.status, 400);
  assert.equal(bad.json.error, "INVALID_AMOUNT");
  const arr = await run({}, [TOKEN]);
  assert.equal(arr.status, 400);
});

test("base preflight: token alias accepted; address normalized to lowercase; all 3 sources fetched for chain 8453", async () => {
  const r = await run({}, { token: TOKEN });
  assert.equal(r.status, 200);
  assert.equal(r.json.address, TOKEN.toLowerCase());
  assert.equal(r.json.chain, "base");
  assert.ok(r.seen.some((u) => u.includes("token_security/8453?contract_addresses=" + TOKEN.toLowerCase())));
  assert.ok(r.seen.some((u) => u.includes("IsHoneypot") && u.includes("chainID=8453")));
  assert.ok(r.seen.some((u) => u.includes("/latest/dex/tokens/")));
  assert.equal(r.headers.get("X-Viper402-Tier"), "free");
});

// ---------- verdicts ----------
test("base preflight: clean token => SAFE with full structured report", async () => {
  const r = await run({}, { address: TOKEN, amountUsd: 1000 });
  assert.equal(r.status, 200);
  const j = r.json;
  assert.equal(j.verdict, "SAFE");
  assert.ok(j.riskScore <= 24);
  assert.deepEqual(j.flags, []);
  for (const k of ["verdict", "riskScore", "chain", "address", "token", "flags", "taxes", "contract", "liquidity", "holders", "execution", "sources", "latencyMs", "cached"]) assert.ok(k in j, k);
  assert.equal(j.token.symbol, "BRETT");
  assert.equal(j.taxes.buyPct, 0);
  assert.equal(j.liquidity.totalUsd, 1000000);
  assert.equal(j.liquidity.topPairUsd, 600000);
  assert.equal(j.liquidity.primaryDex, "uniswap");
  assert.equal(j.liquidity.lpLockedOrBurnedPct, 90);
  assert.equal(j.holders.top10Pct, 47);
  assert.equal(j.holders.top10EoaPct, 17, "contracts / pools excluded from EOA concentration");
  assert.equal(j.contract.ownershipRenounced, true);
  assert.equal(j.execution.simulationSuccess, true);
  assert.equal(j.execution.amountUsd, 1000);
  assert.ok(j.execution.estPriceImpactPct > 0 && j.execution.estPriceImpactPct < 1);
  assert.ok(j.execution.recommendedSlippageBps >= 50);
  assert.equal(j.sources.goplus.status, "ok");
  assert.equal(j.cached, false);
});

test("base preflight: proxy + mintable + moderate tax + low liquidity => CAUTION", async () => {
  const r = await run({ gp: gpClean({ is_proxy: "1", is_mintable: "1", buy_tax: "0.05", sell_tax: "0.05" }), hp: hpClean({ simulationResult: { buyTax: 5, sellTax: 5, transferTax: 0 } }), ds: dsPairs([15000]) });
  assert.equal(r.json.verdict, "CAUTION");
  for (const f of ["UPGRADEABLE_PROXY", "MINTABLE", "MODERATE_TAX", "LOW_LIQUIDITY"]) assert.ok(r.json.flags.includes(f), f);
  assert.ok(r.json.riskScore >= 25 && r.json.riskScore <= 79);
  assert.equal(r.json.taxes.sellPct, 5);
});

test("base preflight: unverified source, blacklist, pausable and high EOA concentration => CAUTION", async () => {
  const holders = [{ address: "0x3333333333333333333333333333333333333333", is_contract: 0, percent: "0.45", is_locked: 0 }];
  const r = await run({ gp: gpClean({ is_open_source: "0", is_blacklisted: "1", transfer_pausable: "1", holders }) });
  assert.equal(r.json.verdict, "CAUTION");
  for (const f of ["UNVERIFIED_SOURCE", "BLACKLIST", "TRANSFER_PAUSABLE", "HIGH_HOLDER_CONCENTRATION"]) assert.ok(r.json.flags.includes(f), f);
});

test("base preflight: Honeypot.is honeypot => BLOCK", async () => {
  const r = await run({ hp: hpClean({ honeypotResult: { isHoneypot: true, honeypotReason: "sell reverted" }, simulationSuccess: true }) });
  assert.equal(r.json.verdict, "BLOCK");
  assert.ok(r.json.flags.includes("HONEYPOT"));
  assert.ok(r.json.riskScore >= 80);
  assert.equal(r.json.execution.honeypotReason, "sell reverted");
});

test("base preflight: GoPlus hard flags each => BLOCK", async () => {
  const cases: [Record<string, unknown>, string][] = [
    [{ is_honeypot: "1" }, "HONEYPOT"],
    [{ cannot_sell_all: "1" }, "CANNOT_SELL_ALL"],
    [{ owner_change_balance: "1" }, "OWNER_CAN_CHANGE_BALANCE"],
    [{ selfdestruct: "1" }, "SELFDESTRUCT"],
    [{ sell_tax: "0.2" }, "SELL_TAX_GTE_15"],
    [{ buy_tax: "0.15" }, "BUY_TAX_GTE_15"],
  ];
  for (const [o, f] of cases) {
    const r = await run({ gp: gpClean(o) });
    assert.equal(r.json.verdict, "BLOCK", f);
    assert.ok(r.json.flags.includes(f), f);
    assert.equal(r.json.flags[0], f, "block flags listed first");
  }
});

test("base preflight: Honeypot.is sell tax >= 15% => BLOCK even when GoPlus shows 0", async () => {
  const r = await run({ hp: hpClean({ simulationResult: { buyTax: 1, sellTax: 25, transferTax: 0 } }) });
  assert.equal(r.json.verdict, "BLOCK");
  assert.equal(r.json.taxes.sellPct, 25);
  assert.equal(r.json.taxes.source, "max(goplus, honeypot.is)");
});

test("base preflight: liquidity < $1k or no Base pairs => BLOCK", async () => {
  const thin = await run({ ds: dsPairs([400, 200]) });
  assert.equal(thin.json.verdict, "BLOCK");
  assert.ok(thin.json.flags.includes("LIQUIDITY_LT_1K"));
  const none = await run({ ds: null });
  assert.equal(none.json.verdict, "BLOCK");
  assert.ok(none.json.flags.includes("NO_LIQUIDITY"));
  const otherChain = await run({ ds: dsPairs([5_000_000]).map((p) => ({ ...p, chainId: "ethereum" })) });
  assert.ok(otherChain.json.flags.includes("NO_LIQUIDITY"), "non-Base pairs are ignored");
});

test("base preflight: unknown address (no GoPlus data, Honeypot.is 404, no pairs) => BLOCK TOKEN_NOT_FOUND", async () => {
  const r = await run({ gp: null, hpStatus: 404, ds: null }, { address: "0x1234567890abcdef1234567890abcdef12345678" });
  assert.equal(r.status, 200);
  assert.equal(r.json.verdict, "BLOCK");
  assert.ok(r.json.flags.includes("TOKEN_NOT_FOUND"));
  assert.ok(!r.json.flags.includes("INCOMPLETE_COVERAGE"));
});

test("base preflight: canonical USDC (proxy + blacklist + mintable) is SAFE with notes, not BLOCK/CAUTION", async () => {
  const r = await run({ gp: gpClean({ token_symbol: "USDC", is_proxy: "1", is_blacklisted: "1", is_mintable: "1", transfer_pausable: "1", owner_address: "0x4fc7850364958d97b4d3f5a08f79db2493f8ca44" }), ds: dsPairs([400, 300], USDC) }, { address: USDC });
  assert.equal(r.json.verdict, "SAFE");
  assert.ok(r.json.riskScore <= 5);
  assert.equal(r.json.token.canonical, true);
  assert.ok(r.json.notes.length >= 2);
  assert.ok(!r.json.flags.includes("LIQUIDITY_LT_1K"), "canonical tokens skip the thin-liquidity block");
  const pure = scoreBaseToken("0x4200000000000000000000000000000000000006", gpClean(), "ok", hpClean(), "ok", dsPairs(), "ok");
  assert.equal(pure.token.canonical, true);
  assert.equal(pure.verdict, "SAFE");
});

test("base preflight: canonical token still BLOCKs on a confirmed honeypot", () => {
  const s = scoreBaseToken(USDC, gpClean({ is_honeypot: "1" }), "ok", hpClean(), "ok", dsPairs(), "ok");
  assert.equal(s.verdict, "BLOCK");
});

// ---------- upstream degradation ----------
test("base preflight: DexScreener down => CAUTION INCOMPLETE_COVERAGE using Honeypot.is pair liquidity", async () => {
  const r = await run({ fail: ["ds"] });
  assert.equal(r.status, 200);
  assert.equal(r.json.verdict, "CAUTION");
  assert.ok(r.json.flags.includes("INCOMPLETE_COVERAGE"));
  assert.equal(r.json.liquidity.totalUsd, 800000);
  assert.equal(r.json.liquidity.source, "honeypot.is");
  assert.ok(["timeout", "rate_limited"].includes(r.json.sources.dexscreener.status));
});

test("base preflight: GoPlus rate-limited => CAUTION with Honeypot.is verdict still applied", async () => {
  const r = await run({ gpCode: 4029 });
  assert.equal(r.status, 200);
  assert.equal(r.json.sources.goplus.status, "rate_limited");
  assert.equal(r.json.verdict, "CAUTION");
  assert.ok(r.json.flags.includes("INCOMPLETE_COVERAGE"));
  const hon = await run({ gpCode: 4029, hp: hpClean({ honeypotResult: { isHoneypot: true } }) });
  assert.equal(hon.json.verdict, "BLOCK");
});

test("base preflight: Honeypot.is down => CAUTION, GoPlus BLOCK flags still applied", async () => {
  const r = await run({ fail: ["hp"] });
  assert.equal(r.json.verdict, "CAUTION");
  assert.equal(r.json.sources.honeypotIs.status, "error");
  const b = await run({ fail: ["hp"], gp: gpClean({ cannot_sell_all: "1" }) });
  assert.equal(b.json.verdict, "BLOCK");
});

test("base preflight: both security sources down => 502 UPSTREAM_ERROR (never a paid empty answer)", async () => {
  const r = await run({ fail: ["gp", "hp"] });
  assert.equal(r.status, 502);
  assert.equal(r.json.error, "UPSTREAM_ERROR");
});

test("base preflight: large trade vs thin pool => HIGH_PRICE_IMPACT CAUTION", async () => {
  const r = await run({ ds: dsPairs([40000]) }, { address: TOKEN, amountUsd: 5000 });
  assert.equal(r.json.verdict, "CAUTION");
  assert.ok(r.json.flags.includes("HIGH_PRICE_IMPACT"));
  assert.ok(r.json.execution.estPriceImpactPct > 5);
});

test("base preflight: DexScreener 429 (Cloudflare 1015) => GeckoTerminal fallback keeps full coverage", async () => {
  const gt = { data: [
    { attributes: { address: "0xgtpool1", name: "BRETT / WETH 1%", reserve_in_usd: "700000.5", volume_usd: { h24: "40000" }, pool_created_at: "2024-05-06T05:23:31Z", token_price_usd: "0.0026", fdv_usd: "26000000", market_cap_usd: "26000000" },
      relationships: { dex: { data: { id: "aerodrome-slipstream" } }, base_token: { data: { id: "base_" + TOKEN.toLowerCase() } }, quote_token: { data: { id: "base_0x4200000000000000000000000000000000000006" } } } },
    { attributes: { address: "0xgtpool2", name: "BRETT / USDC", reserve_in_usd: "100000" }, relationships: { dex: { data: { id: "uniswap_v3" } }, base_token: { data: { id: "base_" + TOKEN.toLowerCase() } } } },
  ] };
  const r = await run({ ds429: true, gt });
  assert.equal(r.status, 200);
  assert.equal(r.json.verdict, "SAFE");
  assert.equal(r.json.liquidity.source, "geckoterminal");
  assert.equal(r.json.liquidity.totalUsd, 800000.5);
  assert.equal(r.json.liquidity.primaryDex, "aerodrome-slipstream");
  assert.equal(r.json.liquidity.topPair.quoteSymbol, "WETH");
  assert.equal(r.json.sources.dexscreener.servedBy, "geckoterminal");
  assert.ok(r.seen.some((u) => u.includes("/tokens/v1/base/")), "chain-scoped DexScreener endpoint tried before GeckoTerminal");
  const allDown = await run({ ds429: true });
  assert.equal(allDown.json.sources.dexscreener.status, "rate_limited");
  assert.equal(allDown.json.verdict, "CAUTION");
  assert.equal(allDown.json.liquidity.source, "honeypot.is");
});

test("base preflight: all DEX aggregators throttled => Honeypot.is GetPairs liquidity; GoPlus down => Honeypot.is top holders", async () => {
  const hpPairs = [
    { ChainID: 8453, Pair: { Name: "Uniswap V3: WETH-BRETT", Tokens: ["0x4200000000000000000000000000000000000006", TOKEN.toLowerCase()], Address: "0xp1" }, Liquidity: 843386.04, CreatedAtTimestamp: 1709041137 },
    { ChainID: 8453, Pair: { Name: "BaseSwap: WETH-BRETT", Tokens: ["0x4200000000000000000000000000000000000006", TOKEN.toLowerCase()], Address: "0xp2" }, Liquidity: 491.08, CreatedAtTimestamp: 1709667515 },
  ];
  const hpHolders = { totalSupply: "1000", holders: [
    { address: "0x7061f0B28F5a95AaE717905Bb59AA4e08C165268", balance: "450", isContract: false },
    { address: "0x00000000000000000000000000000000000000c1", balance: "300", isContract: true },
  ] };
  const r = await run({ ds429: true, hpPairs, hpHolders, gpCode: 4029 });
  assert.equal(r.status, 200);
  assert.equal(r.json.liquidity.source, "honeypot.is");
  assert.equal(r.json.sources.dexscreener.servedBy, "honeypot.is");
  assert.equal(r.json.liquidity.totalUsd, 843877.12);
  assert.equal(r.json.liquidity.primaryDex, "uniswap-v3");
  assert.equal(r.json.liquidity.volume24hUsd, null, "no volume data from Honeypot.is pairs");
  assert.equal(r.json.liquidity.topPair.quoteSymbol, "WETH");
  assert.equal(r.json.holders.source, "honeypot.is");
  assert.equal(r.json.holders.top10Pct, 75);
  assert.equal(r.json.holders.top10EoaPct, null, "no EOA classification without GoPlus");
  assert.ok(!r.json.flags.includes("HIGH_HOLDER_CONCENTRATION"));
  assert.ok(r.json.flags.includes("INCOMPLETE_COVERAGE"), "GoPlus contract permissions still missing");
  assert.equal(r.json.verdict, "CAUTION");
});

test("base preflight: GoPlus 4029 once => retried and recovered (full coverage SAFE)", async () => {
  const r = await run({ gpCodeOnce: 4029 });
  assert.equal(r.json.sources.goplus.status, "ok");
  assert.equal(r.json.verdict, "SAFE");
  assert.equal(r.seen.filter((u) => u.includes("gopluslabs")).length, 2);
});

test("base preflight: throttled GoPlus / liquidity fall back to last-good cache (status stale), report cache hit marks cached", async () => {
  const store = new Map<string, string>();
  const g = globalThis as { caches?: unknown };
  const prev = g.caches;
  g.caches = { default: {
    match: async (req: Request) => (store.has(req.url) ? new Response(store.get(req.url)) : undefined),
    put: async (req: Request, res: Response) => { store.set(req.url, await res.text()); },
  } };
  try {
    const first = await run({});
    assert.equal(first.json.cached, false);
    assert.equal(first.json.verdict, "SAFE");
    const second = await run({ fail: ["gp", "hp", "ds"] });
    assert.equal(second.json.cached, true, "15s report cache served without upstream calls");
    assert.equal(second.seen.length, 0);
    for (const k of [...store.keys()]) if (k.includes("base-preflight-v1")) store.delete(k);
    const third = await run({ gpCode: 4029, ds429: true });
    assert.equal(third.status, 200);
    assert.equal(third.json.sources.goplus.status, "stale");
    assert.equal(third.json.sources.dexscreener.status, "stale");
    assert.ok(typeof third.json.sources.goplus.staleAgeS === "number");
    assert.equal(third.json.verdict, "SAFE", "stale-but-recent coverage is not INCOMPLETE");
    assert.ok(third.json.notes.some((n: string) => n.includes("last-good cache")));
  } finally { g.caches = prev; }
});

test("base preflight: optional GOPLUS_APP_KEY / GOPLUS_APP_SECRET => signed token exchange + bare access-token header", async () => {
  const real = globalThis.fetch;
  const calls: { url: string; headers: Record<string, string>; body?: string }[] = [];
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    calls.push({ url, headers: Object.fromEntries(new Headers(init?.headers).entries()), body: init?.body ? String(init.body) : undefined });
    if (url === "https://api.gopluslabs.io/api/v1/token") return Response.json({ code: 1, message: "OK", result: { access_token: "tok-abc", expires_in: 7200 } });
    if (url.startsWith("https://api.gopluslabs.io/api/v1/token_security/")) return Response.json({ code: 1, message: "OK", result: { [TOKEN.toLowerCase()]: gpClean() } });
    if (url.startsWith("https://api.honeypot.is/")) return Response.json(hpClean());
    if (url.startsWith("https://api.dexscreener.com/")) return Response.json({ pairs: dsPairs() });
    throw new Error("unexpected " + url);
  }) as typeof fetch;
  try {
    const r = await runBasePreflight({ cacheTtlSeconds: 15, goplus: { appKey: "KEY123", appSecret: "SECRET456" } } as never, { address: TOKEN });
    assert.equal(r.verdict, "SAFE");
    const tok = calls.find((c) => c.url.endsWith("/api/v1/token"))!;
    const body = JSON.parse(tok.body!) as { app_key: string; sign: string; time: number };
    assert.equal(body.app_key, "KEY123");
    assert.equal(body.sign, createHash("sha1").update("KEY123" + body.time + "SECRET456").digest("hex"));
    const ts = calls.find((c) => c.url.includes("token_security"))!;
    assert.equal(ts.headers.authorization, "tok-abc");
  } finally { globalThis.fetch = real; }
});

// ---------- x402 ----------
test("x402: unpaid POST /v1/base/preflight => 402 with Solana USDC + Base USDC at 10000", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const r = await post({ address: TOKEN }, {});
  assert.equal(r.status, 402);
  const pr = JSON.parse(atob(r.headers.get("PAYMENT-REQUIRED")!)) as { x402Version: number; accepts: { network: string; payTo: string; amount: string; asset: string }[] };
  assert.equal(pr.x402Version, 2);
  assert.equal(pr.accepts.length, 2);
  assert.deepEqual(pr.accepts.map((a) => [a.network, a.payTo, a.amount]), [
    ["solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp", SOL_PAY_TO, "10000"],
    ["eip155:8453", BASE_PAY_TO, "10000"],
  ]);
  assert.equal(pr.accepts[1].asset.toLowerCase(), USDC.toLowerCase());
});

test("discovery: 6 paid endpoints across /health, /.well-known/x402 and /openapi.json; version 1.5.0", async () => {
  const get = async (p: string) => (await app.fetch(new Request("https://api.viper402.dev" + p), mkEnv(), ctx)).json() as Promise<Record<string, any>>;
  const h = await get("/health");
  assert.equal(h.version, "1.5.0");
  assert.equal(h.paidEndpoints.length, 6);
  assert.ok(h.paidEndpoints.some((e: { path: string; price: string }) => e.path === "/v1/base/preflight" && e.price === "$0.01"));
  const wk = await get("/.well-known/x402");
  assert.equal(wk.endpoints.length, 6);
  assert.ok(wk.resources.includes("https://api.viper402.dev/v1/base/preflight"));
  const oa = await get("/openapi.json");
  assert.equal(oa.info.version, "1.5.0");
  assert.equal(oa.paths["/v1/base/preflight"].post["x-payment-info"].price.amount, "0.01");
  assert.equal(Object.keys(oa.paths).filter((p) => p.startsWith("/v1/")).length, 6);
});

const VIRTUAL = "0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b";
const padAddr = (a: string) => "0x" + a.toLowerCase().replace(/^0x/, "").padStart(64, "0");
const padBool = (b: boolean) => "0x" + (b ? "1" : "0").padStart(64, "0");

test("base preflight: VIRTUAL standard Base bridge (OptimismMintableERC20 + LZ OFT) downgrades OWNER_CAN_CHANGE_BALANCE to CAUTION", async () => {
  const r = await run({
    gp: gpClean({
      token_name: "Virtual Protocol", token_symbol: "VIRTUAL",
      owner_change_balance: "1", is_mintable: "1", hidden_owner: "1",
      owner_address: "0x0000000000000000000000000000000000000000",
    }),
    ds: dsPairs([5_000_000], VIRTUAL),
    baseRpc: (calls) => calls.map((c) => {
      switch (c.id) {
        case 1: return { jsonrpc: "2.0", id: c.id, result: padAddr(BASE_STANDARD_BRIDGE) }; // BRIDGE()
        case 2: return { jsonrpc: "2.0", id: c.id, error: { code: 3, message: "execution reverted" } }; // l2Bridge()
        case 3: return { jsonrpc: "2.0", id: c.id, result: padAddr("0x44ff8620b8ca30902395a7bd3f2407e1a091bf73") }; // REMOTE_TOKEN()
        case 4: return { jsonrpc: "2.0", id: c.id, result: padAddr("0x44ff8620b8ca30902395a7bd3f2407e1a091bf73") }; // l1Token()
        case 5: return { jsonrpc: "2.0", id: c.id, result: padAddr("0x0000000000000000000000000000000000000000") }; // owner() renounced
        case 6: return { jsonrpc: "2.0", id: c.id, result: padBool(true) }; // supportsInterface(IOptimismMintableERC20)
        case 7: return { jsonrpc: "2.0", id: c.id, result: padBool(true) }; // supportsInterface(ILegacyMintableERC20)
        case 8: return { jsonrpc: "2.0", id: c.id, result: padAddr(BASE_LZ_ENDPOINT_V2) }; // endpoint()
        default: return { jsonrpc: "2.0", id: c.id, error: { code: 3, message: "reverted" } };
      }
    }),
  }, { address: VIRTUAL });

  assert.equal(r.status, 200);
  assert.equal(r.json.verdict, "CAUTION");
  assert.equal(r.json.riskScore, 37); // STANDARD_BRIDGE_MINT_BURN (10) + MINTABLE (12) + HIDDEN_OWNER (15)
  assert.ok(r.json.flags.includes("STANDARD_BRIDGE_MINT_BURN"));
  assert.ok(r.json.flags.includes("MINTABLE"));
  assert.ok(r.json.flags.includes("HIDDEN_OWNER"));
  assert.ok(!r.json.flags.includes("OWNER_CAN_CHANGE_BALANCE"));
  assert.equal(r.json.bridge.standard, "optimism-mintable-erc20");
  assert.equal(r.json.bridge.bridgeAddress, BASE_STANDARD_BRIDGE);
  assert.equal(r.json.bridge.bridgeLabel, "Base L2StandardBridge");
  assert.equal(r.json.bridge.layerZeroEndpoint, BASE_LZ_ENDPOINT_V2);
  assert.equal(r.json.bridge.layerZeroLabel, "LayerZero V2 Endpoint");
  assert.equal(r.json.bridge.mintBurnRestrictedToStandardBridge, true);
});

test("base preflight: non-bridge owner_change_balance stays BLOCK", async () => {
  const nonBridge = "0x1111111111111111111111111111111111111112";
  const r = await run({
    gp: gpClean({ owner_change_balance: "1", owner_address: "0x9999999999999999999999999999999999999999" }),
    ds: dsPairs([500_000], nonBridge),
    baseRpc: (calls) => calls.map((c) => (
      c.id === 5
        ? { jsonrpc: "2.0", id: c.id, result: padAddr("0x9999999999999999999999999999999999999999") }
        : { jsonrpc: "2.0", id: c.id, error: { code: 3, message: "execution reverted" } }
    )),
  }, { address: nonBridge });

  assert.equal(r.status, 200);
  assert.equal(r.json.verdict, "BLOCK");
  assert.ok(r.json.flags.includes("OWNER_CAN_CHANGE_BALANCE"));
  assert.ok(!r.json.flags.includes("STANDARD_BRIDGE_MINT_BURN"));
  assert.equal(r.json.bridge.mintBurnRestrictedToStandardBridge, false);
});

test("base preflight: contract claiming standard bridge with active owner or proxy still fails closed to BLOCK", () => {
  const bridge = {
    standard: "optimism-mintable-erc20" as const,
    bridgeAddress: BASE_STANDARD_BRIDGE,
    bridgeLabel: "Base L2StandardBridge",
    remoteToken: "0x44ff8620b8ca30902395a7bd3f2407e1a091bf73",
    onChainOwner: "0x9999999999999999999999999999999999999999",
    ownerRenouncedOrAbsent: false,
    layerZeroEndpoint: null,
    layerZeroLabel: null,
    mintBurnRestrictedToStandardBridge: false,
  };
  const rActive = scoreBaseToken(
    VIRTUAL,
    gpClean({ owner_change_balance: "1", owner_address: "0x9999999999999999999999999999999999999999" }),
    "ok", hpClean(), "ok", dsPairs([500_000], VIRTUAL), "ok", "dexscreener", null, bridge,
  );
  assert.equal(rActive.verdict, "BLOCK");
  assert.ok(rActive.flags.includes("OWNER_CAN_CHANGE_BALANCE"));

  // Even if on-chain owner is zero, an upgradeable proxy must stay BLOCK
  const bridgeZero = { ...bridge, onChainOwner: "0x0000000000000000000000000000000000000000", ownerRenouncedOrAbsent: true, mintBurnRestrictedToStandardBridge: true };
  const rProxy = scoreBaseToken(
    VIRTUAL,
    gpClean({ owner_change_balance: "1", is_proxy: "1" }),
    "ok", hpClean(), "ok", dsPairs([500_000], VIRTUAL), "ok", "dexscreener", null, bridgeZero,
  );
  assert.equal(rProxy.verdict, "BLOCK");
  assert.ok(rProxy.flags.includes("OWNER_CAN_CHANGE_BALANCE"));
});

// ---------- Base bridge RPC fallback (PublicNode) ----------
const virtualRpc = (calls: RpcCall[]) => calls.map((c) => {
  switch (c.id) {
    case 1: return { jsonrpc: "2.0", id: c.id, result: padAddr(BASE_STANDARD_BRIDGE) };
    case 2: return { jsonrpc: "2.0", id: c.id, error: { code: 3, message: "execution reverted" } };
    case 3: return { jsonrpc: "2.0", id: c.id, result: padAddr("0x44ff8620b8ca30902395a7bd3f2407e1a091bf73") };
    case 4: return { jsonrpc: "2.0", id: c.id, result: padAddr("0x44ff8620b8ca30902395a7bd3f2407e1a091bf73") };
    case 5: return { jsonrpc: "2.0", id: c.id, result: padAddr("0x0000000000000000000000000000000000000000") };
    case 6: return { jsonrpc: "2.0", id: c.id, result: padBool(true) };
    case 7: return { jsonrpc: "2.0", id: c.id, result: padBool(true) };
    case 8: return { jsonrpc: "2.0", id: c.id, result: padAddr(BASE_LZ_ENDPOINT_V2) };
    default: return { jsonrpc: "2.0", id: c.id, error: { code: 3, message: "reverted" } };
  }
});
const virtualGp = () => gpClean({
  token_name: "Virtual Protocol", token_symbol: "VIRTUAL",
  owner_change_balance: "1", is_mintable: "1", hidden_owner: "1",
  owner_address: "0x0000000000000000000000000000000000000000",
});
// Distinct addresses per case so the 15s report cache never serves another case's answer.
const fbAddr = (n: number) => "0x" + n.toString(16).padStart(2, "0").repeat(20);
const bridgeLogs = (logs: string[]) => logs.filter((l) => l.includes("base bridge check"));

test("bridge fallback: primary success => no fallback call, bridgeCheck ok on mainnet.base.org", async () => {
  const a = VIRTUAL;
  const r = await run({ gp: virtualGp(), ds: dsPairs([5_000_000], a), baseRpc: virtualRpc, fallbackRpc: () => { throw new Error("fallback must not be called"); } }, { address: a });
  assert.equal(r.json.verdict, "CAUTION");
  assert.equal(r.json.riskScore, 37);
  assert.deepEqual(r.rpcCalls, ["https://mainnet.base.org"]);
  assert.deepEqual(r.json.bridgeCheck, { status: "ok", endpoint: "mainnet.base.org", fallbackUsed: false, failures: [] });
  assert.equal(bridgeLogs(r.logs).length, 0);
});

const primaryFailures: [string, () => unknown, Record<string, unknown>][] = [
  ["http 403", () => new Response("forbidden", { status: 403 }), { reason: "http_error", httpStatus: 403 }],
  ["http 503", () => new Response("unavailable", { status: 503 }), { reason: "http_error", httpStatus: 503 }],
  ["invalid JSON", () => new Response("<html>blocked</html>", { status: 200, headers: { "content-type": "text/html" } }), { reason: "invalid_json" }],
  ["non-array JSON-RPC error object", () => ({ jsonrpc: "2.0", id: null, error: { code: -32000, message: "batch not allowed" } }), { reason: "non_array_response" }],
];
for (const [i, [name, fail, expected]] of primaryFailures.entries()) {
  test("bridge fallback: primary " + name + " => PublicNode fallback gives VIRTUAL CAUTION 37 and records the failure", async () => {
    const a = fbAddr(0xa0 + i);
    const r = await run({ gp: virtualGp(), ds: dsPairs([5_000_000], a), baseRpc: fail, fallbackRpc: virtualRpc }, { address: a });
    assert.equal(r.status, 200);
    assert.equal(r.json.verdict, "CAUTION");
    assert.equal(r.json.riskScore, 37);
    assert.ok(r.json.flags.includes("STANDARD_BRIDGE_MINT_BURN"));
    assert.equal(r.json.bridge.mintBurnRestrictedToStandardBridge, true);
    assert.deepEqual(r.rpcCalls, ["https://mainnet.base.org", "https://base-rpc.publicnode.com"]);
    assert.equal(r.json.bridgeCheck.status, "ok");
    assert.equal(r.json.bridgeCheck.endpoint, "base-rpc.publicnode.com");
    assert.equal(r.json.bridgeCheck.fallbackUsed, true);
    assert.equal(r.json.bridgeCheck.failures.length, 1);
    assert.equal(r.json.bridgeCheck.failures[0].endpoint, "mainnet.base.org");
    for (const [k, v] of Object.entries(expected)) assert.equal(r.json.bridgeCheck.failures[0][k], v, k);
    const logs = bridgeLogs(r.logs);
    assert.ok(logs.some((l) => l.includes("primary RPC failed") && l.includes("mainnet.base.org") && l.includes(String(expected.reason))), JSON.stringify(logs));
    assert.ok(logs.some((l) => l.includes("fallback RPC used") && l.includes("base-rpc.publicnode.com")), JSON.stringify(logs));
  });
}

test("bridge fallback: primary network error => PublicNode fallback succeeds", async () => {
  const a = fbAddr(0xb1);
  const r = await run({ gp: virtualGp(), ds: dsPairs([5_000_000], a), baseRpc: () => { throw new TypeError("fetch failed"); }, fallbackRpc: virtualRpc }, { address: a });
  assert.equal(r.json.verdict, "CAUTION");
  assert.equal(r.json.riskScore, 37);
  assert.deepEqual(r.json.bridgeCheck.failures, [{ endpoint: "mainnet.base.org", reason: "network_error", errorType: "TypeError" }]);
  assert.equal(r.json.bridgeCheck.fallbackUsed, true);
});

test("bridge fallback: primary timeout => PublicNode fallback succeeds", async () => {
  const a = fbAddr(0xb2);
  const r = await run({ gp: virtualGp(), ds: dsPairs([5_000_000], a), baseRpc: () => { throw new DOMException("timed out", "TimeoutError"); }, fallbackRpc: virtualRpc }, { address: a });
  assert.equal(r.json.verdict, "CAUTION");
  assert.equal(r.json.riskScore, 37);
  assert.deepEqual(r.json.bridgeCheck.failures, [{ endpoint: "mainnet.base.org", reason: "timeout", errorType: "TimeoutError" }]);
});

test("bridge fallback: both endpoints fail => fail-closed BLOCK 100 and bridgeCheck explains why", async () => {
  const a = fbAddr(0xc1);
  const r = await run({
    gp: virtualGp(), ds: dsPairs([5_000_000], a),
    baseRpc: () => new Response("forbidden", { status: 403 }),
    fallbackRpc: () => new Response("rate limited", { status: 429 }),
  }, { address: a });
  assert.equal(r.status, 200);
  assert.equal(r.json.verdict, "BLOCK");
  assert.equal(r.json.riskScore, 100);
  assert.ok(r.json.flags.includes("OWNER_CAN_CHANGE_BALANCE"));
  assert.ok(!r.json.flags.includes("STANDARD_BRIDGE_MINT_BURN"));
  assert.equal(r.json.bridge, undefined);
  assert.deepEqual(r.json.bridgeCheck, {
    status: "failed", endpoint: null, fallbackUsed: false,
    failures: [
      { endpoint: "mainnet.base.org", reason: "http_error", httpStatus: 403 },
      { endpoint: "base-rpc.publicnode.com", reason: "http_error", httpStatus: 429 },
    ],
  });
  const logs = bridgeLogs(r.logs);
  assert.ok(logs.some((l) => l.includes("fallback RPC failed") && l.includes("base-rpc.publicnode.com")), JSON.stringify(logs));
  assert.ok(logs.some((l) => l.includes("all RPC endpoints failed")), JSON.stringify(logs));
});

test("bridge fallback: primary already PublicNode => called once, failure stays fail-closed", async () => {
  const a = fbAddr(0xc2);
  const r = await run({ gp: virtualGp(), ds: dsPairs([5_000_000], a), fallbackRpc: () => new Response("forbidden", { status: 403 }) },
    { address: a }, { BASE_RPC_URL: "https://base-rpc.publicnode.com/" });
  assert.equal(r.json.verdict, "BLOCK");
  assert.deepEqual(r.rpcCalls, ["https://base-rpc.publicnode.com"]);
  assert.deepEqual(r.json.bridgeCheck, { status: "failed", endpoint: null, fallbackUsed: false, failures: [{ endpoint: "base-rpc.publicnode.com", reason: "http_error", httpStatus: 403 }] });
});

test("bridge fallback: configured primary with credentials in URL => only host is reported or logged", async () => {
  const a = fbAddr(0xc3);
  const r = await run({ gp: virtualGp(), ds: dsPairs([5_000_000], a), fallbackRpc: virtualRpc }, { address: a },
    { BASE_RPC_URL: "https://user:secretpw@rpc.example.test/v2/SECRETKEY?apikey=SECRETKEY2" });
  assert.equal(r.json.verdict, "CAUTION");
  assert.equal(r.json.bridgeCheck.endpoint, "base-rpc.publicnode.com");
  assert.equal(r.json.bridgeCheck.failures[0].endpoint, "rpc.example.test");
  const dump = JSON.stringify(r.json) + r.logs.join("\n");
  for (const secret of ["secretpw", "SECRETKEY", "SECRETKEY2"]) assert.ok(!dump.includes(secret), secret);
});

test("bridge fallback: non-bridge token answered by fallback still stays BLOCK (no loosened scoring)", async () => {
  const a = fbAddr(0xd1);
  const r = await run({
    gp: gpClean({ owner_change_balance: "1", owner_address: "0x9999999999999999999999999999999999999999" }),
    ds: dsPairs([500_000], a),
    baseRpc: () => new Response("forbidden", { status: 403 }),
    fallbackRpc: (calls) => calls.map((c) => c.id === 5
      ? { jsonrpc: "2.0", id: c.id, result: padAddr("0x9999999999999999999999999999999999999999") }
      : { jsonrpc: "2.0", id: c.id, error: { code: 3, message: "execution reverted" } }),
  }, { address: a });
  assert.equal(r.json.verdict, "BLOCK");
  assert.ok(r.json.flags.includes("OWNER_CAN_CHANGE_BALANCE"));
  assert.equal(r.json.bridge.mintBurnRestrictedToStandardBridge, false);
  assert.equal(r.json.bridgeCheck.fallbackUsed, true);
});

test("bridge fallback: no bridge check when owner_change_balance is not flagged => no bridgeCheck field, no RPC calls", async () => {
  const r = await run({}, { address: fbAddr(0xd2) });
  assert.equal(r.json.bridgeCheck, undefined);
  assert.equal(r.rpcCalls.length, 0);
});
