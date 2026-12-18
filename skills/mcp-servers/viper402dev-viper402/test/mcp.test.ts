import { test } from "node:test";
import assert from "node:assert/strict";
import app from "../src/index.js";
import { buildTools } from "../mcp-server/src/tools.js";
import web from "../web/src/index.js";

const SOL_PAY_TO = "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF";
const BASE_PAY_TO = "0x45E1fF583b212444f95bce73aCd1F6ec33EC7FCB";
const JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN";

/** In-memory stand-in for the per-IP free-tier Durable Object, counting calls per bucket. */
function mkLimiter(limitDefault = 15) {
  const counts = new Map<string, number>();
  const calls: string[] = [];
  const binding = {
    idFromName: (n: string) => n,
    get: (n: string) => ({
      checkAndIncrement: async (limit: number = limitDefault) => {
        calls.push(n);
        const used = counts.get(n) ?? 0;
        if (used >= limit) return { allowed: false, used, remaining: 0 };
        counts.set(n, used + 1);
        return { allowed: true, used: used + 1, remaining: limit - used - 1 };
      },
      checkNonce: async () => true,
    }),
  };
  return { binding, counts, calls };
}

const mkEnv = (limiter = mkLimiter(), extra: Record<string, unknown> = {}) => ({
  SOLANA_PAY_TO: SOL_PAY_TO,
  BASE_PAY_TO,
  PUBLIC_BASE_URL: "https://api.viper402.dev",
  SOLANA_RPC_URL: "https://rpc.invalid.example",
  RATE_LIMITER: limiter.binding,
  ...extra,
}) as never;
const ctx = { waitUntil() {}, passThroughOnException() {} } as never;

const MCP_HEADERS = { "content-type": "application/json", accept: "application/json, text/event-stream", "cf-connecting-ip": "203.0.113.50" };
const mcp = (body: unknown, headers: Record<string, string> = {}, env = mkEnv(), method = "POST") =>
  app.fetch(
    new Request("https://api.viper402.dev/mcp", {
      method,
      headers: { ...MCP_HEADERS, ...headers },
      ...(method === "POST" ? { body: typeof body === "string" ? body : JSON.stringify(body) } : {}),
    }),
    env,
    ctx,
  );
const rpc = (method: string, params?: unknown, id: unknown = 1) => ({ jsonrpc: "2.0", id, method, ...(params !== undefined ? { params } : {}) });


test("initialize: returns serverInfo viper402, echoes supported protocol, tools capability, no quota", async () => {
  const lim = mkLimiter();
  const res = await mcp(rpc("initialize", { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "t", version: "0" } }), {}, mkEnv(lim));
  assert.equal(res.status, 200);
  assert.match(res.headers.get("content-type") ?? "", /application\/json/);
  assert.equal(res.headers.get("mcp-protocol-version"), "2025-06-18");
  assert.equal(res.headers.get("access-control-allow-origin"), "*");
  const body = (await res.json()) as any;
  assert.equal(body.jsonrpc, "2.0");
  assert.equal(body.id, 1);
  assert.equal(body.result.protocolVersion, "2025-06-18");
  assert.equal(body.result.serverInfo.name, "viper402");
  assert.equal(typeof body.result.serverInfo.version, "string");
  assert.ok(body.result.capabilities.tools);
  assert.equal(lim.calls.length, 0);
});

test("initialize: unknown or missing protocol falls back to 2025-03-26", async () => {
  for (const params of [{ protocolVersion: "1999-01-01" }, {}, undefined]) {
    const body = (await (await mcp(rpc("initialize", params))).json()) as any;
    assert.equal(body.result.protocolVersion, "2025-03-26");
  }
  const body = (await (await mcp(rpc("initialize", { protocolVersion: "2025-11-25" }))).json()) as any;
  assert.equal(body.result.protocolVersion, "2025-11-25");
});

test("notifications/initialized and other notifications: 202 with empty body, no quota", async () => {
  const lim = mkLimiter();
  for (const method of ["notifications/initialized", "notifications/cancelled"]) {
    const res = await mcp({ jsonrpc: "2.0", method }, {}, mkEnv(lim));
    assert.equal(res.status, 202);
    assert.equal(await res.text(), "");
  }
  // client response to a server request
  assert.equal((await mcp({ jsonrpc: "2.0", id: 5, result: {} }, {}, mkEnv(lim))).status, 202);
  assert.equal(lim.calls.length, 0);
});

test("ping: empty result, no quota", async () => {
  const lim = mkLimiter();
  const res = await mcp(rpc("ping", undefined, "p1"), {}, mkEnv(lim));
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), { jsonrpc: "2.0", id: "p1", result: {} });
  assert.equal(lim.calls.length, 0);
});

test("tools/list: same six tools, descriptions and schemas as the stdio viper402-mcp package; no quota", async () => {
  const lim = mkLimiter();
  const res = await mcp(rpc("tools/list"), {}, mkEnv(lim));
  assert.equal(res.status, 200);
  const body = (await res.json()) as any;
  const expected = buildTools(async () => ({ content: [] })).map((t) => ({
    name: t.name, title: t.title, description: t.description, inputSchema: t.inputSchema, ...(t.annotations ? { annotations: t.annotations } : {}),
  }));
  assert.deepEqual(body.result.tools, JSON.parse(JSON.stringify(expected)));
  assert.deepEqual(body.result.tools.map((t: any) => t.name), ["preflight_token", "batch_preflight_tokens", "holder_risk", "simulate_tx", "build_safe_swap", "base_preflight_token"]);
  assert.equal(lim.calls.length, 0);
});

test("handshake methods never return 402 even with the paywall configured", async () => {
  for (const m of [rpc("initialize", {}), rpc("ping"), rpc("tools/list")]) {
    const res = await mcp(m);
    assert.notEqual(res.status, 402);
    assert.equal(res.headers.get("payment-required"), null);
  }
});

test("tools/call: consumes exactly 1 free-tier call from the caller's IP bucket (shared with /v1/*)", async () => {
  const lim = mkLimiter();
  const env = mkEnv(lim);
  const res = await mcp(rpc("tools/call", { name: "preflight_token", arguments: { mint: JUP } }), {}, env);
  assert.equal(res.status, 200);
  const body = (await res.json()) as any;
  assert.equal(body.result.content[0].type, "text");
  assert.equal(res.headers.get("x-viper402-tier"), "free");
  assert.equal(res.headers.get("x-ratelimit-limit"), "15");
  assert.equal(res.headers.get("x-ratelimit-remaining"), "14");
  assert.deepEqual(lim.calls, ["ip:203.0.113.50"]);
  // the same bucket is used by opt-in free /v1/* calls
  await app.fetch(new Request("https://api.viper402.dev/v1/preflight", { method: "POST", headers: { "content-type": "application/json", "cf-connecting-ip": "203.0.113.50", "x-viper402-free-tier": "1" }, body: JSON.stringify({ mint: JUP }) }), env, ctx);
  assert.deepEqual(lim.calls, ["ip:203.0.113.50", "ip:203.0.113.50"]);
});

test("tools/call: validation errors are JSON-RPC -32602 and consume no quota", async () => {
  const lim = mkLimiter();
  const env = mkEnv(lim);
  const cases: [unknown, RegExp][] = [
    [{ name: "preflight_token", arguments: {} }, /mint is required/],
    [{ name: "preflight_token", arguments: { mint: "not-base58-0OIl" } }, /invalid format/],
    [{ name: "preflight_token", arguments: { mint: JUP, bogus: 1 } }, /unknown argument/],
    [{ name: "base_preflight_token", arguments: { address: "0x123" } }, /invalid format/],
    [{ name: "batch_preflight_tokens", arguments: { mints: [] } }, /at least 1/],
    [{ name: "no_such_tool", arguments: {} }, /Unknown tool/],
    [{ arguments: {} }, /params\.name/],
    [{ name: "preflight_token", arguments: [] }, /arguments must be an object/],
  ];
  for (const [params, re] of cases) {
    const res = await mcp(rpc("tools/call", params), {}, env);
    assert.equal(res.status, 200);
    const body = (await res.json()) as any;
    assert.equal(body.error?.code, -32602, JSON.stringify(body));
    assert.match(body.error.message, re);
  }
  assert.equal(lim.calls.length, 0);
});

test("tools/call: service-level input errors come back as isError tool results", async () => {
  // passes the MCP schema but is rejected by the service (e.g. simulate_tx with undecodable base64)
  const res = await mcp(rpc("tools/call", { name: "simulate_tx", arguments: { transaction: "!!!!" } }));
  const body = (await res.json()) as any;
  assert.equal(body.result.isError, true, JSON.stringify(body));
});

test("tools/call: free tier exhausted -> isError tool result with payment instructions, HTTP 200 (not 402)", async () => {
  const lim = mkLimiter();
  lim.counts.set("ip:203.0.113.50", 15);
  const res = await mcp(rpc("tools/call", { name: "base_preflight_token", arguments: { address: "0x532f27101965dd16442E59d40670FaF5eBB142E4" } }), {}, mkEnv(lim));
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("x-ratelimit-remaining"), "0");
  const body = (await res.json()) as any;
  assert.equal(body.result.isError, true);
  const payload = JSON.parse(body.result.content[0].text);
  assert.equal(payload.error, "FREE_TIER_EXHAUSTED");
  assert.match(payload.message, /15 calls per IP/);
  assert.match(payload.message, /https:\/\/api\.viper402\.dev\/v1\/base\/preflight/);
  assert.match(payload.message, /x402 V2/);
  assert.match(payload.message, /USDC on Solana or Base/);
  // handshake still works when exhausted
  assert.equal((await mcp(rpc("tools/list"), {}, mkEnv(lim))).status, 200);
});

test("tools/call: limiter unavailable -> no free call granted (fails closed like /v1/*)", async () => {
  const env = mkEnv(mkLimiter(), { RATE_LIMITER: { idFromName: (n: string) => n, get: () => ({ checkAndIncrement: async () => { throw new Error("down"); } }) } });
  const body = (await (await mcp(rpc("tools/call", { name: "holder_risk", arguments: { mint: JUP } }), {}, env)).json()) as any;
  assert.equal(body.result.isError, true);
  assert.match(body.result.content[0].text, /FREE_TIER_EXHAUSTED/);
});

test("unknown method -> -32601; bad JSON -> -32700 / 400; batches -> 400", async () => {
  let body = (await (await mcp(rpc("resources/list"))).json()) as any;
  assert.equal(body.error.code, -32601);
  let res = await mcp("{not json");
  assert.equal(res.status, 400);
  assert.equal(((await res.json()) as any).error.code, -32700);
  res = await mcp([rpc("ping")]);
  assert.equal(res.status, 400);
  res = await mcp(rpc("ping"), { "content-type": "text/plain" });
  assert.equal(res.status, 415);
  res = await mcp(rpc("ping"), { "mcp-protocol-version": "1999-01-01" });
  assert.equal(res.status, 400);
  res = await mcp(rpc("ping"), { "mcp-protocol-version": "2025-06-18" });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("mcp-protocol-version"), "2025-06-18");
});

test("GET and DELETE /mcp -> 405 with Allow: POST, OPTIONS", async () => {
  for (const method of ["GET", "DELETE", "PUT"]) {
    const res = await mcp(null, {}, mkEnv(), method);
    assert.equal(res.status, 405, method);
    assert.equal(res.headers.get("allow"), "POST, OPTIONS");
    assert.equal(res.headers.get("access-control-allow-origin"), "*");
  }
});

test("CORS: preflight allows MCP headers; responses expose MCP-Protocol-Version", async () => {
  const res = await app.fetch(new Request("https://api.viper402.dev/mcp", { method: "OPTIONS", headers: { origin: "https://example.com", "access-control-request-method": "POST", "access-control-request-headers": "content-type,mcp-protocol-version" } }), mkEnv(), ctx);
  assert.ok(res.status === 204 || res.status === 200, String(res.status));
  assert.equal(res.headers.get("access-control-allow-origin"), "*");
  assert.match(res.headers.get("access-control-allow-headers") ?? "", /MCP-Protocol-Version/i);
  const post = await mcp(rpc("ping"), { origin: "https://example.com" });
  assert.equal(post.headers.get("access-control-allow-origin"), "*");
  assert.match(post.headers.get("access-control-expose-headers") ?? "", /MCP-Protocol-Version/i);
});

test("/.well-known/mcp.json advertises the hosted endpoints", async () => {
  const res = await app.fetch(new Request("https://api.viper402.dev/.well-known/mcp.json"), mkEnv(), ctx);
  assert.equal(res.status, 200);
  const body = (await res.json()) as any;
  assert.deepEqual(body.endpoints, ["https://api.viper402.dev/mcp", "https://viper402.dev/mcp"]);
  assert.equal(body.transport, "streamable-http");
});

test("existing routes unchanged: unpaid /v1/preflight still 402, /health ok", async () => {
  const res = await app.fetch(new Request("https://api.viper402.dev/v1/preflight", { method: "POST", headers: { "content-type": "application/json" }, body: "{}" }), mkEnv(), ctx);
  assert.equal(res.status, 402);
  assert.equal((await app.fetch(new Request("https://api.viper402.dev/health"), mkEnv(), ctx)).status, 200);
});

test("web worker proxies /mcp and /.well-known/mcp.json to the API, leaves other paths to assets", async () => {
  const seen: { url: string; method: string; body: string }[] = [];
  const saved = globalThis.fetch;
  globalThis.fetch = (async (input: any, init: any = {}) => {
    seen.push({ url: String(input), method: init.method, body: init.body ? new TextDecoder().decode(init.body) : "" });
    return new Response("{}", { status: 200, headers: { "content-type": "application/json" } });
  }) as typeof fetch;
  try {
    const assets: string[] = [];
    const env = { ASSETS: { fetch: async (r: Request) => { assets.push(new URL(r.url).pathname); return new Response("asset"); } } };
    const init = JSON.stringify(rpc("initialize", {}));
    let res = await web.fetch(new Request("https://viper402.dev/mcp", { method: "POST", headers: MCP_HEADERS, body: init }), env);
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("x-viper402-mcp-upstream"), "https://api.viper402.dev");
    res = await web.fetch(new Request("https://viper402.dev/mcp", { method: "GET" }), env);
    res = await web.fetch(new Request("https://viper402.dev/.well-known/mcp.json"), env);
    assert.deepEqual(seen.map((s) => s.method + " " + s.url), ["POST https://api.viper402.dev/mcp", "GET https://api.viper402.dev/mcp", "GET https://api.viper402.dev/.well-known/mcp.json"]);
    assert.equal(seen[0]!.body, init);
    await web.fetch(new Request("https://viper402.dev/"), env);
    await web.fetch(new Request("https://viper402.dev/.well-known/mcp-registry-auth"), env);
    assert.deepEqual(assets, ["/", "/.well-known/mcp-registry-auth"]);
    res = await web.fetch(new Request("https://www.viper402.dev/mcp", { method: "POST", body: init }), env);
    assert.equal(res.status, 301);
  } finally {
    globalThis.fetch = saved;
  }
});
