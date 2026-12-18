import { Hono, type MiddlewareHandler } from "hono";
import { cors } from "hono/cors";
import { paymentMiddleware, x402ResourceServer } from "@x402/hono";
import { ExactSvmScheme } from "@x402/svm/exact/server";
import { ExactEvmScheme } from "@x402/evm/exact/server";
import { bazaarResourceServerExtension, declareDiscoveryExtension } from "@x402/extensions/bazaar";
import { ZodError } from "zod";
import { buildFacilitatorClients } from "./facilitator.js";
import { BASE_MAINNET, BASE_USDC, loadConfig, VERSION, type Config, type Env } from "./config.js";
import { basePreflightExample, basePreflightInputSchema, basePreflightOutputSchema, batchExample, batchInputSchema, batchOutputSchema, discoveryDocument, holderRiskExample, holderRiskInputSchema, holderRiskOutputSchema, openApiDocument, simulateTxExample, simulateTxInputSchema, simulateTxOutputSchema, preflightExample, preflightInputSchema, preflightOutputSchema, swapExample, swapInputSchema, swapOutputSchema } from "./catalog.js";
import { claimNonce, clientIp, freeTierKey, freeTierStub } from "./services/limiter.js";
import { runPreflight } from "./services/preflight.js";
import { runBatchPreflight } from "./services/batchPreflight.js";
import { HolderRiskInputError, runHolderRisk } from "./services/holderRisk.js";
import { runSimulateTx, SimulateTxInputError } from "./services/simulateTx.js";
import { BasePreflightInputError, runBasePreflight } from "./services/basePreflight.js";
import { buildSafeSwap, SwapBlockedError } from "./services/swapBuilder.js";
import { UpstreamError } from "./services/upstream.js";
import { handleMcp, mcpDiscoveryDocument } from "./mcpHttp.js";

/** True if the header is base64 (standard or URL-safe) decoding to a JSON object. */
function isWellFormedPaymentHeader(value: string): boolean {
  const v = value.trim();
  if (!v || v.length > 16384 || !/^[A-Za-z0-9+/_-]+={0,2}$/.test(v)) return false;
  try {
    const b64 = v.replace(/-/g, "+").replace(/_/g, "/");
    const bin = atob(b64 + "=".repeat((4 - (b64.length % 4)) % 4));
    const bytes = Uint8Array.from(bin, (ch) => ch.charCodeAt(0));
    const parsed = JSON.parse(new TextDecoder("utf-8", { fatal: true, ignoreBOM: false }).decode(bytes));
    return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed);
  } catch {
    return false;
  }
}

/**
 * Runs the x402 paywall. The @x402 middleware initializes the facilitator once per isolate and caches that
 * promise; on Workers a later request awaiting it can fail with a cross-request promise error and surface as
 * HTTP 500 "Internal Server Error" before the route handler runs. In that case (handler not yet entered),
 * rebuild the paywall for this request and retry once.
 */
async function runPaywall(paywall: MiddlewareHandler, c: Parameters<MiddlewareHandler>[0], next: Parameters<MiddlewareHandler>[1]): Promise<Response | void> {
  let handlerEntered = false;
  const guardedNext = (async () => {
    handlerEntered = true;
    await next();
  }) as typeof next;
  const isInitFailure = async (res: Response | void) => {
    if (handlerEntered || !res || res.status !== 500) return false;
    const body = await res.clone().text().catch(() => "");
    return body.includes("Internal Server Error");
  };
  let res: Response | void;
  try {
    res = (await paywall(c as never, guardedNext)) as Response | void;
  } catch (e) {
    if (handlerEntered) throw e;
    res = undefined;
    console.warn("[paywall] threw before handler:", (e as Error).message);
  }
  if (res === undefined ? !handlerEntered : await isInitFailure(res)) {
    const cfg = (c as unknown as { get(k: "cfg"): Config }).get("cfg");
    paywalls.clear();
    const fresh = getPaywall(cfg);
    if (fresh) return (await fresh(c as never, next)) as Response | void;
  }
  return res;
}

export { RateLimiterDO } from "./durable/rateLimiter.js";

type AppEnv = { Bindings: Env; Variables: { cfg: Config } };
const app = new Hono<AppEnv>();
let bootedAt = 0; // Workers freeze Date.now() at module scope; set on first request

// Config from per-request bindings (never process.env at module scope).
app.use("*", async (c, next) => {
  if (!bootedAt) bootedAt = Date.now();
  c.set("cfg", loadConfig(c.env, c.req.url));
  await next();
});

// ---------- CORS (public API, callable from browsers e.g. https://viper402.dev) ----------
// Registered before the free-tier gate so OPTIONS preflights never consume free-tier calls.
app.use(
  "*",
  cors({
    origin: "*",
    allowMethods: ["GET", "HEAD", "POST", "OPTIONS"],
    allowHeaders: ["Content-Type", "Accept", "Authorization", "PAYMENT-SIGNATURE", "X-PAYMENT", "Idempotency-Key", "X-Viper402-Free-Tier", "MCP-Protocol-Version", "Mcp-Session-Id", "Last-Event-ID"],
    exposeHeaders: [
      "MCP-Protocol-Version",
      "PAYMENT-REQUIRED",
      "PAYMENT-RESPONSE",
      "X-PAYMENT-RESPONSE",
      "X-RateLimit-Limit",
      "X-RateLimit-Remaining",
      "X-Viper402-Tier",
    ],
    maxAge: 86400,
  }),
);

// ---------- free routes ----------
app.get("/health", (c) => {
  const cfg = c.get("cfg");
  return c.json({
    status: "ok",
    service: cfg.serviceName,
    version: VERSION,
    uptime: Math.round((Date.now() - bootedAt) / 1000), // isolate uptime (Workers recycle isolates)
    network: cfg.network,
    paymentNetworks: paymentNetworks(cfg),
    paywall: cfg.payTo ? "x402-v2" : "free-tier-only",
    facilitator: cfg.facilitator.provider,
    rpc: cfg.rpcProvider,
    heliusApis: cfg.hasHeliusDas ? "enabled" : "off",
    paidEndpoints: [
      { method: "POST", path: "/v1/preflight", price: cfg.priceUsd.preflight },
      { method: "POST", path: "/v1/batch-preflight", price: cfg.priceUsd.batchPreflight },
      { method: "POST", path: "/v1/holder-risk", price: cfg.priceUsd.holderRisk },
      { method: "POST", path: "/v1/simulate-tx", price: cfg.priceUsd.simulateTx },
      { method: "POST", path: "/v1/build-safe-swap", price: cfg.priceUsd.buildSafeSwap },
      { method: "POST", path: "/v1/base/preflight", price: cfg.priceUsd.basePreflight, chain: "base" },
    ],
    scannedChains: ["solana", "base"],
  });
});
app.get("/", (c) => c.json(discoveryDocument(c.get("cfg"))));
app.get("/.well-known/x402", (c) => c.json(discoveryDocument(c.get("cfg"))));
// Hosted Streamable HTTP MCP (stateless). Not under /v1/*, so the x402 paywall never applies here;
// tools/call uses the IP-based free tier inside the handler (see src/mcpHttp.ts).
app.all("/mcp", (c) => handleMcp(c));
app.get("/.well-known/mcp.json", (c) => c.json(mcpDiscoveryDocument(c.get("cfg"))));
app.get("/openapi.json", (c) => c.json(openApiDocument(c.get("cfg"))));
// Browsers and directory scanners request /favicon.ico on the API host; point them at the site icon.
app.get("/favicon.ico", (c) => c.redirect("https://viper402.dev/favicon-192x192.png", 302));

// ---------- x402 V2 paywall, memoized per config key ----------
/** Payment rails advertised in 402 challenges: Solana USDC always (when payTo set), Base USDC when BASE_PAY_TO is set. */
function paymentNetworks(cfg: Config) {
  const nets: { network: string; asset: string; assetSymbol: string; payTo: string }[] = [];
  if (cfg.payTo) nets.push({ network: cfg.network, asset: cfg.usdcMint, assetSymbol: "USDC", payTo: cfg.payTo });
  if (cfg.payTo && cfg.basePayTo) nets.push({ network: BASE_MAINNET, asset: BASE_USDC, assetSymbol: "USDC", payTo: cfg.basePayTo });
  return nets;
}

const paywalls = new Map<string, MiddlewareHandler>();
function getPaywall(cfg: Config): MiddlewareHandler | null {
  if (!cfg.payTo) return null;
  const key = [cfg.network, cfg.payTo, cfg.basePayTo, cfg.facilitator.provider, ...cfg.facilitatorUrls, cfg.facilitator.cdpApiKeyId ?? "", cfg.serviceName].join("|");
  const cached = paywalls.get(key);
  if (cached) return cached;
  const resourceServer = new x402ResourceServer(buildFacilitatorClients(cfg.facilitator))
    .register(cfg.network, new ExactSvmScheme({ rpcUrl: cfg.rpcUrl }));
  // Base USDC (eip155:8453): the EVM exact scheme fills asset (Base USDC) and extra { name: "USD Coin", version: "2" }.
  if (cfg.basePayTo) resourceServer.register(BASE_MAINNET, new ExactEvmScheme());
  resourceServer.registerExtension(bazaarResourceServerExtension);
  // Solana stays the first accepts entry so existing Solana-only x402 clients keep working unchanged.
  const accept = (price: string) => [
    { scheme: "exact", price, network: cfg.network, payTo: cfg.payTo, maxTimeoutSeconds: 60 },
    ...(cfg.basePayTo ? [{ scheme: "exact", price, network: BASE_MAINNET, payTo: cfg.basePayTo, maxTimeoutSeconds: 60 }] : []),
  ];
  const mw = paymentMiddleware(
    {
      "POST /v1/preflight": {
        accepts: accept(cfg.priceUsd.preflight),
        description: "Solana pre-trade token safety + execution preflight (verdict, risk score, slippage, priority fee)",
        mimeType: "application/json",
        serviceName: cfg.serviceName,
        tags: ["solana", "trading", "safety", "agents"],
        extensions: declareDiscoveryExtension({
          bodyType: "json",
          input: { mint: preflightExample.mint, amountSol: 1, side: "buy" },
          inputSchema: preflightInputSchema as unknown as Record<string, unknown>,
          output: { example: preflightExample, schema: preflightOutputSchema as unknown as Record<string, unknown> },
        }),
      },
      "POST /v1/batch-preflight": {
        accepts: accept(cfg.priceUsd.batchPreflight),
        description: "Batch Solana pre-trade token safety preflight for up to 10 mints in one call (per-mint verdicts + SAFE/CAUTION/BLOCK summary)",
        mimeType: "application/json",
        serviceName: cfg.serviceName,
        tags: ["solana", "trading", "safety", "agents", "batch"],
        extensions: declareDiscoveryExtension({
          bodyType: "json",
          input: { mints: batchExample.results.map((r) => r.mint), amountSol: 1, side: "buy" },
          inputSchema: batchInputSchema as unknown as Record<string, unknown>,
          output: { example: batchExample, schema: batchOutputSchema as unknown as Record<string, unknown> },
        }),
      },
      "POST /v1/holder-risk": {
        accepts: accept(cfg.priceUsd.holderRisk),
        description: "Solana top-holder, whale & LP concentration risk: top 20 holders resolved on-chain, DEX pools / vaults excluded, EOA concentration, HHI, LP % and SAFE/CAUTION/BLOCK verdict",
        mimeType: "application/json",
        serviceName: cfg.serviceName,
        tags: ["solana", "trading", "safety", "agents", "holders", "whales"],
        extensions: declareDiscoveryExtension({
          bodyType: "json",
          input: { mint: holderRiskExample.mint },
          inputSchema: holderRiskInputSchema as unknown as Record<string, unknown>,
          output: { example: holderRiskExample, schema: holderRiskOutputSchema as unknown as Record<string, unknown> },
        }),
      },
      "POST /v1/simulate-tx": {
        accepts: accept(cfg.priceUsd.simulateTx),
        description: "Fail-closed Solana pre-sign transaction firewall: decodes a base64 legacy/v0 tx (ALTs resolved), flags drainer & takeover instructions (System Assign, SPL SetAuthority, delegate approvals, foreign CloseAccount), simulates on mainnet and returns SOL/token deltas with a SAFE/CAUTION/BLOCK verdict",
        mimeType: "application/json",
        serviceName: cfg.serviceName,
        tags: ["solana", "security", "simulation", "wallet", "agents", "firewall"],
        extensions: declareDiscoveryExtension({
          bodyType: "json",
          input: { transaction: "<base64 unsigned Solana transaction>", maxSolOut: 0.5 },
          inputSchema: simulateTxInputSchema as unknown as Record<string, unknown>,
          output: { example: simulateTxExample, schema: simulateTxOutputSchema as unknown as Record<string, unknown> },
        }),
      },
      "POST /v1/build-safe-swap": {
        accepts: accept(cfg.priceUsd.buildSafeSwap),
        description: "Preflight-gated Jupiter swap transaction, simulated via Helius before it is returned",
        mimeType: "application/json",
        serviceName: cfg.serviceName,
        tags: ["solana", "swap", "jupiter", "agents"],
        extensions: declareDiscoveryExtension({
          bodyType: "json",
          input: { userPublicKey: "<agent pubkey>", inputMint: "So11111111111111111111111111111111111111112", outputMint: preflightExample.mint, amountLamports: "100000000" },
          inputSchema: swapInputSchema as unknown as Record<string, unknown>,
          output: { example: swapExample, schema: swapOutputSchema as unknown as Record<string, unknown> },
        }),
      },
      "POST /v1/base/preflight": {
        accepts: accept(cfg.priceUsd.basePreflight),
        description: "Base (eip155:8453) ERC-20 pre-trade safety preflight: GoPlus contract permissions (proxy, mint, blacklist, pause, owner balance control, selfdestruct), Honeypot.is live buy/sell simulation and taxes, DexScreener Base liquidity / volume / pair age, holder concentration, SAFE/CAUTION/BLOCK verdict",
        mimeType: "application/json",
        serviceName: cfg.serviceName,
        tags: ["base", "evm", "erc20", "trading", "safety", "honeypot", "agents"],
        extensions: declareDiscoveryExtension({
          bodyType: "json",
          input: { address: basePreflightExample.address, amountUsd: 100 },
          inputSchema: basePreflightInputSchema as unknown as Record<string, unknown>,
          output: { example: basePreflightExample, schema: basePreflightOutputSchema as unknown as Record<string, unknown> },
        }),
      },
    },
    resourceServer,
  );
  paywalls.set(key, mw as unknown as MiddlewareHandler);
  return mw as unknown as MiddlewareHandler;
}

// ---------- paywall by default; opt-in free tier (Durable Object) ----------
const isTruthyOptIn = (v: string | undefined) => v !== undefined && ["1", "true"].includes(v.trim().toLowerCase());
/** The 15/day free tier is opt-in: header X-Viper402-Free-Tier: 1|true or query ?free=1|true. */
function wantsFreeTier(c: { req: { header(n: string): string | undefined; query(n: string): string | undefined } }): boolean {
  return isTruthyOptIn(c.req.header("x-viper402-free-tier")) || isTruthyOptIn(c.req.query("free"));
}

app.use("/v1/*", async (c, next) => {
  const cfg = c.get("cfg");
  const paywall = getPaywall(cfg);
  const payment = c.req.header("payment-signature");
  if (payment) {
    // Reject malformed PAYMENT-SIGNATURE headers up front so they never reach the x402 middleware.
    if (!isWellFormedPaymentHeader(payment)) {
      return c.json({ error: "INVALID_PAYMENT_HEADER", message: "PAYMENT-SIGNATURE must be base64-encoded JSON of an x402 payment payload." }, 400);
    }
    if (!(await claimNonce(c.env, "payment", payment))) {
      return c.json({ error: "PAYMENT_REPLAYED", message: "This payment payload was already submitted." }, 409);
    }
    return paywall ? runPaywall(paywall, c, next) : next();
  }
  // Unpaid requests go straight to the x402 paywall (HTTP 402) unless they opt in to the free tier.
  if (!wantsFreeTier(c)) {
    if (paywall) return runPaywall(paywall, c, next);
    return next(); // paywall not configured (no SOLANA_PAY_TO): serve without payment
  }
  const limit = cfg.freeTierDailyLimit;
  let allowed = false;
  let remaining = 0;
  try {
    const r = await freeTierStub(c.env, freeTierKey(clientIp(c), cfg.freeTierIpv6Prefix)).checkAndIncrement(limit);
    allowed = r.allowed;
    remaining = r.remaining;
  } catch (e) {
    console.warn("[free-tier] limiter unavailable:", (e as Error).message);
  }
  c.header("X-RateLimit-Limit", String(limit));
  c.header("X-RateLimit-Remaining", String(remaining));
  if (allowed) {
    c.header("X-Viper402-Tier", "free");
    return next();
  }
  if (paywall) return runPaywall(paywall, c, next);
  return c.json({ error: "FREE_TIER_EXHAUSTED", message: "Daily free tier used up; resets at 00:00 UTC." }, 429);
});

// ---------- paid routes ----------
app.post("/v1/preflight", async (c) => {
  const body = await c.req.json().catch(() => null);
  if (!body) return c.json({ error: "INVALID_JSON" }, 400);
  return c.json(await runPreflight(c.get("cfg"), body));
});

app.post("/v1/batch-preflight", async (c) => {
  const body = await c.req.json().catch(() => null);
  if (!body) return c.json({ error: "INVALID_JSON" }, 400);
  return c.json(await runBatchPreflight(c.get("cfg"), body));
});

app.post("/v1/holder-risk", async (c) => {
  const body = await c.req.json().catch(() => null);
  if (!body || typeof body !== "object") return c.json({ error: "INVALID_JSON" }, 400);
  return c.json(await runHolderRisk(c.get("cfg"), body));
});

app.post("/v1/simulate-tx", async (c) => {
  const body = await c.req.json().catch(() => null);
  if (!body || typeof body !== "object" || Array.isArray(body)) return c.json({ error: "INVALID_JSON" }, 400);
  return c.json(await runSimulateTx(c.get("cfg"), body));
});

app.post("/v1/build-safe-swap", async (c) => {
  const body = await c.req.json().catch(() => null);
  if (!body) return c.json({ error: "INVALID_JSON" }, 400);
  const idem = c.req.header("idempotency-key");
  if (idem && !(await claimNonce(c.env, "swap-idem", idem, 120))) return c.json({ error: "DUPLICATE_REQUEST" }, 409);
  return c.json(await buildSafeSwap(c.get("cfg"), body));
});

app.post("/v1/base/preflight", async (c) => {
  const body = await c.req.json().catch(() => null);
  if (!body || typeof body !== "object" || Array.isArray(body)) return c.json({ error: "INVALID_JSON" }, 400);
  return c.json(await runBasePreflight(c.get("cfg"), body));
});

app.notFound((c) => c.json({ error: "NOT_FOUND", catalog: new URL(c.req.url).origin + "/.well-known/x402" }, 404));

// Errors return 4xx/5xx; the x402 middleware only settles on 2xx, so failed calls aren't charged.
app.onError((err, c) => {
  if (err instanceof ZodError) return c.json({ error: "INVALID_REQUEST", issues: err.issues.map((i) => ({ path: i.path.join("."), message: i.message })) }, 400);
  if (err instanceof SwapBlockedError) return c.json(err.body, err.status);
  if (err instanceof SimulateTxInputError) return c.json({ error: err.code, message: err.message }, 400);
  if (err instanceof BasePreflightInputError) return c.json({ error: err.code, message: err.message }, 400);
  if (err instanceof HolderRiskInputError) return c.json({ error: err.code, message: err.message }, 400);
  if (err instanceof UpstreamError) {
    console.warn("[upstream]", err.source, err.status ?? "");
    return c.json({ error: "UPSTREAM_ERROR", source: err.source, message: err.message.slice(0, 300) }, 502);
  }
  console.error("[error]", (err as Error).message);
  return c.json({ error: "INTERNAL_ERROR" }, 500);
});

export default { fetch: app.fetch } satisfies ExportedHandler<Env>;
