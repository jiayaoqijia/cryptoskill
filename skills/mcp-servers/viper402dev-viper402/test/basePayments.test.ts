import { test } from "node:test";
import assert from "node:assert/strict";
import app from "../src/index.js";
import { loadConfig } from "../src/config.js";

const SOL_PAY_TO = "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF";
const BASE_PAY_TO = "0x45E1fF583b212444f95bce73aCd1F6ec33EC7FCB";
const SOL_NET = "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp";
const BASE_NET = "eip155:8453";
const SOL_USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";
const BASE_USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913";
const MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN";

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

type Accept = { scheme: string; network: string; amount: string; asset: string; payTo: string; extra?: Record<string, unknown> };
const decodePR = (r: Response) => {
  const hdr = r.headers.get("PAYMENT-REQUIRED");
  assert.ok(hdr, "PAYMENT-REQUIRED header present");
  return JSON.parse(atob(hdr!)) as { x402Version: number; accepts: Accept[]; error?: string };
};
const post = (path: string, body: unknown, headers: Record<string, string> = {}, env = mkEnv()) =>
  app.fetch(new Request("https://api.viper402.dev" + path, { method: "POST", headers: { "content-type": "application/json", "cf-connecting-ip": "203.0.113.77", ...headers }, body: JSON.stringify(body) }), env, ctx);

const ROUTES: [string, string, unknown][] = [
  ["/v1/preflight", "10000", { mint: MINT }],
  ["/v1/batch-preflight", "40000", { mints: [MINT] }],
  ["/v1/holder-risk", "25000", { mint: MINT }],
  ["/v1/simulate-tx", "20000", { transaction: "AAAA" }],
  ["/v1/build-safe-swap", "15000", { userPublicKey: SOL_PAY_TO, inputMint: SOL_USDC, outputMint: MINT, amountLamports: "1000000" }],
];

test("config: BASE_PAY_TO is checksummed; invalid BASE_PAY_TO is rejected", () => {
  assert.equal(loadConfig({ BASE_PAY_TO: BASE_PAY_TO.toLowerCase() } as never).basePayTo, BASE_PAY_TO);
  assert.equal(loadConfig({} as never).basePayTo, "");
  assert.throws(() => loadConfig({ BASE_PAY_TO: "0x1234" } as never), /BASE_PAY_TO/);
});

test("x402 dual-rail: all 5 endpoints advertise Solana USDC + Base USDC with exact amounts", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  for (const [path, amount, body] of ROUTES) {
    const r = await post(path, body);
    assert.equal(r.status, 402, path);
    const pr = decodePR(r);
    assert.equal(pr.x402Version, 2, path);
    assert.equal(pr.accepts.length, 2, path + " accepts has 2 entries");
    const [sol, base] = pr.accepts;
    assert.equal(sol.network, SOL_NET, path);
    assert.equal(sol.payTo, SOL_PAY_TO, path);
    assert.equal(sol.asset, SOL_USDC, path);
    assert.equal(sol.amount, amount, path);
    assert.equal(base.scheme, "exact", path);
    assert.equal(base.network, BASE_NET, path);
    assert.equal(base.payTo, BASE_PAY_TO, path);
    assert.equal(base.asset.toLowerCase(), BASE_USDC.toLowerCase(), path);
    assert.equal(base.amount, amount, path);
    assert.equal(base.extra?.name, "USD Coin", path);
    assert.equal(base.extra?.version, "2", path);
  }
});

test("x402: without BASE_PAY_TO the challenge stays Solana-only", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const r = await post("/v1/preflight", { mint: MINT }, {}, mkEnv({ BASE_PAY_TO: undefined }));
  assert.equal(r.status, 402);
  const pr = decodePR(r);
  assert.equal(pr.accepts.length, 1);
  assert.equal(pr.accepts[0].network, SOL_NET);
});

test("discovery: /health and /.well-known/x402 list both payment networks; version 1.4.0", async () => {
  const get = (p: string) => app.fetch(new Request("https://api.viper402.dev" + p), mkEnv(), ctx);
  const h = (await (await get("/health")).json()) as { version: string; paymentNetworks: { network: string; payTo: string }[] };
  assert.equal(h.version, "1.4.0");
  assert.deepEqual(h.paymentNetworks.map((n) => [n.network, n.payTo]), [[SOL_NET, SOL_PAY_TO], [BASE_NET, BASE_PAY_TO]]);
  const wk = (await (await get("/.well-known/x402")).json()) as { payment: { network: string; networks: { network: string }[] } };
  assert.equal(wk.payment.network, SOL_NET);
  assert.deepEqual(wk.payment.networks.map((n) => n.network), [SOL_NET, BASE_NET]);
});

// ---------- Base payment verification / settlement routing (facilitator mocked) ----------
type Call = { url: string; body: Record<string, unknown> };
function mockFacilitator(opts: { verifyValid?: boolean } = {}) {
  const calls: Call[] = [];
  const real = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (url.startsWith("https://facilitator.payai.network/supported")) return real(input as never, init);
    if (url.startsWith("https://facilitator.payai.network/verify") || url.startsWith("https://facilitator.payai.network/settle")) {
      calls.push({ url, body: JSON.parse(String(init?.body ?? "{}")) });
      if (url.endsWith("/verify")) {
        const ok = opts.verifyValid ?? true;
        return Response.json(ok ? { isValid: true, payer: "0x1111111111111111111111111111111111111111" } : { isValid: false, invalidReason: "invalid_exact_evm_payload_signature" });
      }
      return Response.json({ success: true, transaction: "0x" + "ab".repeat(32), network: BASE_NET, payer: "0x1111111111111111111111111111111111111111" });
    }
    // Any other upstream (Solana RPC / Jupiter) fails fast so handlers return errors without real network I/O.
    throw new Error("unexpected fetch in test: " + url);
  }) as typeof fetch;
  return { calls, restore: () => { globalThis.fetch = real; } };
}

async function basePaymentHeader(path: string, body: unknown): Promise<{ header: string; accepted: Accept }> {
  const r = await post(path, body);
  const accepted = decodePR(r).accepts.find((a) => a.network === BASE_NET)!;
  assert.ok(accepted, "Base accepts entry");
  const payload = {
    x402Version: 2,
    accepted,
    payload: {
      signature: "0x" + "11".repeat(65),
      authorization: { from: "0x1111111111111111111111111111111111111111", to: accepted.payTo, value: accepted.amount, validAfter: "0", validBefore: String(Math.floor(Date.now() / 1000) + 60), nonce: "0x" + "22".repeat(32) },
    },
  };
  return { header: btoa(JSON.stringify(payload)), accepted };
}

test("x402 Base: PAYMENT-SIGNATURE for eip155:8453 is verified against the Base requirement via the facilitator", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const { header } = await basePaymentHeader("/v1/holder-risk", { mint: "not-a-mint" });
  const m = mockFacilitator();
  try {
    const r = await post("/v1/holder-risk", { mint: "not-a-mint" }, { "PAYMENT-SIGNATURE": header });
    // Invalid mint => handler 400, so the verified payment must NOT be settled (fail-closed, not charged).
    assert.equal(r.status, 400);
    const verify = m.calls.filter((c) => c.url.endsWith("/verify"));
    assert.equal(verify.length, 1, "facilitator /verify called once");
    const reqs = verify[0].body.paymentRequirements as Accept;
    assert.equal(reqs.network, BASE_NET);
    assert.equal(reqs.payTo, BASE_PAY_TO);
    assert.equal(reqs.amount, "25000");
    assert.equal(m.calls.filter((c) => c.url.endsWith("/settle")).length, 0, "no settlement on 4xx");
    assert.equal(r.headers.get("PAYMENT-RESPONSE"), null);
  } finally { m.restore(); }
});

test("x402 Base: invalid Base payment => 402, handler not run, nothing settled", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const { header } = await basePaymentHeader("/v1/preflight", { mint: MINT });
  const m = mockFacilitator({ verifyValid: false });
  try {
    const r = await post("/v1/preflight", { mint: MINT }, { "PAYMENT-SIGNATURE": header });
    assert.equal(r.status, 402);
    assert.equal(m.calls.filter((c) => c.url.endsWith("/verify")).length, 1);
    assert.equal(m.calls.filter((c) => c.url.endsWith("/settle")).length, 0);
  } finally { m.restore(); }
});

test("x402 Base: verified payment on a successful 2xx response is settled through the facilitator on eip155:8453", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const { header } = await basePaymentHeader("/v1/preflight", { mint: MINT });
  const m = mockFacilitator();
  try {
    // Upstream RPC / Jupiter are mocked to fail, but preflight degrades gracefully and still returns 200.
    const r = await post("/v1/preflight", { mint: MINT }, { "PAYMENT-SIGNATURE": header });
    assert.equal(r.status, 200);
    const verify = m.calls.filter((c) => c.url.endsWith("/verify"));
    const settle = m.calls.filter((c) => c.url.endsWith("/settle"));
    assert.equal(verify.length, 1, "Base payment verified");
    assert.equal((verify[0].body.paymentRequirements as Accept).network, BASE_NET);
    assert.equal(settle.length, 1, "settled once after 2xx");
    const sreq = settle[0].body.paymentRequirements as Accept;
    assert.equal(sreq.network, BASE_NET);
    assert.equal(sreq.payTo, BASE_PAY_TO);
    assert.equal(sreq.amount, "10000");
    const pr = r.headers.get("PAYMENT-RESPONSE");
    assert.ok(pr, "PAYMENT-RESPONSE header present");
    assert.equal((JSON.parse(atob(pr!)) as { network: string }).network, BASE_NET);
  } finally { m.restore(); }
});

test("x402 Base: a Base payment naming a different payTo does not match and is rejected with 402", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const { header } = await basePaymentHeader("/v1/holder-risk", { mint: MINT });
  const p = JSON.parse(atob(header));
  p.accepted.payTo = "0x2222222222222222222222222222222222222222";
  const m = mockFacilitator();
  try {
    const r = await post("/v1/holder-risk", { mint: MINT }, { "PAYMENT-SIGNATURE": btoa(JSON.stringify(p)) });
    assert.equal(r.status, 402);
    assert.equal(m.calls.length, 0, "facilitator not called for mismatched requirements");
  } finally { m.restore(); }
});
