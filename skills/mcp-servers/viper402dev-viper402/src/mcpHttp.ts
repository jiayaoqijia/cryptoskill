/**
 * Hosted MCP server over Streamable HTTP (stateless) at POST /mcp.
 *
 * Exposes the same six tools as the stdio package viper402-mcp (same names, titles, descriptions,
 * input schemas and validation, imported from mcp-server/src/tools.ts), but runs them in-process
 * against the API's own service functions instead of calling /v1/* over HTTP.
 *
 * Access rules:
 *  - initialize, notifications/*, ping and tools/list are free and never touch the free-tier counter or the paywall.
 *  - Each tools/call consumes 1 call from the caller's IP-based 15/day free tier (same Durable Object bucket as
 *    opt-in free /v1/* calls). Invalid arguments are rejected before any quota is consumed.
 *  - When the free tier is used up, the tool result is isError with payment instructions for the x402 V2 /v1/* API.
 *    The hosted endpoint itself never accepts payments and never returns HTTP 402.
 *
 * Transport (MCP Streamable HTTP, 2025-03-26 and later): JSON-RPC 2.0 over POST; responses are application/json
 * (allowed by the spec as an alternative to SSE). Notifications / client responses get 202 with no body.
 * No sessions are issued (stateless), so GET (server SSE stream) and DELETE (session termination) return 405.
 */
import type { Context } from "hono";
import { ZodError } from "zod";
import { VERSION, type Config, type Env } from "./config.js";
import { clientIp, freeTierKey, freeTierStub } from "./services/limiter.js";
import { runPreflight } from "./services/preflight.js";
import { runBatchPreflight } from "./services/batchPreflight.js";
import { HolderRiskInputError, runHolderRisk } from "./services/holderRisk.js";
import { runSimulateTx, SimulateTxInputError } from "./services/simulateTx.js";
import { BasePreflightInputError, runBasePreflight } from "./services/basePreflight.js";
import { buildSafeSwap, SwapBlockedError } from "./services/swapBuilder.js";
import { UpstreamError } from "./services/upstream.js";
import { buildTools } from "../mcp-server/src/tools.js";
import type { ToolDef, ToolResult } from "../mcp-server/src/rpc.js";

export const MCP_SERVER_INFO = { name: "viper402", version: VERSION } as const;
export const MCP_SUPPORTED_PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
export const MCP_DEFAULT_PROTOCOL = "2025-03-26";
const MAX_BODY_BYTES = 64 * 1024;

const PARSE_ERROR = -32700;
const INVALID_REQUEST = -32600;
const METHOD_NOT_FOUND = -32601;
const INVALID_PARAMS = -32602;
const INTERNAL_ERROR = -32603;

type Id = string | number | null;

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Expose-Headers": "MCP-Protocol-Version, X-RateLimit-Limit, X-RateLimit-Remaining, X-Viper402-Tier",
};

function json(body: unknown, status = 200, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...CORS_HEADERS, ...extra },
  });
}
const rpcResult = (id: Id, result: unknown, extra?: Record<string, string>) => json({ jsonrpc: "2.0", id, result }, 200, extra);
const rpcError = (id: Id, code: number, message: string, status = 200, data?: unknown) =>
  json({ jsonrpc: "2.0", id, error: { code, message, ...(data !== undefined ? { data } : {}) } }, status);

const textResult = (value: unknown, isError = false): ToolResult => ({
  content: [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }],
  ...(isError ? { isError: true } : {}),
});

/** Maps service errors to the same bodies the HTTP routes return. */
function toolError(e: unknown): ToolResult {
  if (e instanceof ZodError) {
    return textResult({ error: "INVALID_REQUEST", issues: e.issues.map((i) => ({ path: i.path.join("."), message: i.message })) }, true);
  }
  if (e instanceof SwapBlockedError) return textResult({ status: e.status, ...e.body }, true);
  if (e instanceof SimulateTxInputError || e instanceof BasePreflightInputError || e instanceof HolderRiskInputError) {
    return textResult({ error: e.code, message: e.message }, true);
  }
  if (e instanceof UpstreamError) {
    console.warn("[mcp][upstream]", e.source, e.status ?? "");
    return textResult({ error: "UPSTREAM_ERROR", source: e.source, message: e.message.slice(0, 300) }, true);
  }
  console.error("[mcp][error]", (e as Error)?.message);
  return textResult({ error: "INTERNAL_ERROR" }, true);
}

/** Tool name -> in-process runner. Paths match mcp-server/src/tools.ts. */
function runnerFor(cfg: Config, path: string): (args: Record<string, unknown>) => Promise<unknown> {
  switch (path) {
    case "/v1/preflight": return (a) => runPreflight(cfg, a as never);
    case "/v1/batch-preflight": return (a) => runBatchPreflight(cfg, a as never);
    case "/v1/holder-risk": return (a) => runHolderRisk(cfg, a as never);
    case "/v1/simulate-tx": return (a) => runSimulateTx(cfg, a as never);
    case "/v1/build-safe-swap": return (a) => buildSafeSwap(cfg, a as never);
    case "/v1/base/preflight": return (a) => runBasePreflight(cfg, a);
    default: throw new Error("No runner for " + path);
  }
}

let cachedTools: { cfgless: ToolDef[]; paths: Map<string, string> } | null = null;
function toolDefs(): ToolDef[] {
  if (!cachedTools) {
    // buildTools only needs the caller for run(); hosted calls dispatch in-process instead.
    cachedTools = { cfgless: buildTools(async () => textResult("")), paths: new Map() };
  }
  return cachedTools.cfgless;
}

export function mcpToolList() {
  return toolDefs().map((t) => ({
    name: t.name,
    title: t.title,
    description: t.description,
    inputSchema: t.inputSchema,
    ...(t.annotations ? { annotations: t.annotations } : {}),
  }));
}

const TOOL_PATHS: Record<string, string> = {
  preflight_token: "/v1/preflight",
  batch_preflight_tokens: "/v1/batch-preflight",
  holder_risk: "/v1/holder-risk",
  simulate_tx: "/v1/simulate-tx",
  build_safe_swap: "/v1/build-safe-swap",
  base_preflight_token: "/v1/base/preflight",
};

function paymentInstructions(cfg: Config, path: string): string {
  const base = cfg.publicBaseUrl.replace(/\/+$/, "");
  const rails = cfg.basePayTo ? "USDC on Solana or Base" : "USDC on Solana";
  return (
    "Daily free tier of " + cfg.freeTierDailyLimit + " calls per IP is used up (resets at 00:00 UTC). " +
    "To keep going, call the paid x402 V2 API directly: POST " + base + path + " and pay per call in " + rails + ". " +
    "Unpaid requests there return HTTP 402 with a PAYMENT-REQUIRED header describing the payment. " +
    "The local MCP server (npx -y viper402-mcp) can also pay per call when SOLANA_PRIVATE_KEY is set."
  );
}

interface FreeTierOutcome { allowed: boolean; remaining: number; limit: number }
async function consumeFreeTier(env: Env, cfg: Config, req: { header(n: string): string | undefined }): Promise<FreeTierOutcome> {
  const limit = cfg.freeTierDailyLimit;
  try {
    const r = await freeTierStub(env, freeTierKey(clientIp({ req }), cfg.freeTierIpv6Prefix)).checkAndIncrement(limit);
    return { allowed: r.allowed, remaining: r.remaining, limit };
  } catch (e) {
    // Same as the /v1/* free tier: if the limiter is unavailable, no free call is granted.
    console.warn("[mcp][free-tier] limiter unavailable:", (e as Error).message);
    return { allowed: false, remaining: 0, limit };
  }
}

type McpContext = Context<{ Bindings: Env; Variables: { cfg: Config } }>;

async function dispatch(c: McpContext, id: Id, method: string, params: Record<string, unknown>, protoHeader: string): Promise<Response> {
  const cfg = c.get("cfg");
  switch (method) {
    case "initialize": {
      const requested = typeof params.protocolVersion === "string" ? params.protocolVersion : MCP_DEFAULT_PROTOCOL;
      const protocolVersion = MCP_SUPPORTED_PROTOCOLS.includes(requested) ? requested : MCP_DEFAULT_PROTOCOL;
      return rpcResult(
        id,
        {
          protocolVersion,
          capabilities: { tools: { listChanged: false } },
          serverInfo: MCP_SERVER_INFO,
          instructions:
            "Viper402 pre-trade token safety for Solana and Base. Tool calls use the 15 calls/day per-IP free tier automatically; " +
            "after that, use the paid x402 V2 API at " + cfg.publicBaseUrl.replace(/\/+$/, "") + "/v1/*. Never buy or sign a BLOCK verdict.",
        },
        { "MCP-Protocol-Version": protocolVersion },
      );
    }
    case "ping":
      return rpcResult(id, {}, { "MCP-Protocol-Version": protoHeader });
    case "tools/list":
      return rpcResult(id, { tools: mcpToolList() }, { "MCP-Protocol-Version": protoHeader });
    case "tools/call": {
      const name = params.name;
      if (typeof name !== "string") return rpcError(id, INVALID_PARAMS, "params.name (string) is required");
      const tool = toolDefs().find((t) => t.name === name);
      const path = TOOL_PATHS[name];
      if (!tool || !path) return rpcError(id, INVALID_PARAMS, "Unknown tool: " + name);
      const rawArgs = params.arguments ?? {};
      if (typeof rawArgs !== "object" || rawArgs === null || Array.isArray(rawArgs)) return rpcError(id, INVALID_PARAMS, "params.arguments must be an object");
      const args = rawArgs as Record<string, unknown>;
      const problem = tool.validate(args);
      if (problem) return rpcError(id, INVALID_PARAMS, "Invalid arguments for " + name + ": " + problem);

      const ft = await consumeFreeTier(c.env, cfg, c.req);
      const rl = {
        "MCP-Protocol-Version": protoHeader,
        "X-RateLimit-Limit": String(ft.limit),
        "X-RateLimit-Remaining": String(ft.remaining),
      };
      if (!ft.allowed) {
        return rpcResult(
          id,
          {
            ...textResult(
              {
                error: "FREE_TIER_EXHAUSTED",
                message: paymentInstructions(cfg, path),
                paidEndpoint: { method: "POST", url: cfg.publicBaseUrl.replace(/\/+$/, "") + path },
                freeTier: { limit: ft.limit, remaining: 0, resetsAt: "00:00 UTC" },
              },
              true,
            ),
          },
          rl,
        );
      }
      let result: ToolResult;
      try {
        result = textResult(await runnerFor(cfg, path)(args));
      } catch (e) {
        result = toolError(e);
      }
      return rpcResult(id, result, { ...rl, "X-Viper402-Tier": "free" });
    }
    default:
      // Server->client requests we don't support (resources/list, prompts/list, ...) get a standard JSON-RPC error.
      return rpcError(id, METHOD_NOT_FOUND, "Method not found: " + method);
  }
}

/** Handles every method on /mcp. */
export async function handleMcp(c: McpContext): Promise<Response> {
  const method = c.req.method.toUpperCase();
  if (method === "OPTIONS") {
    return new Response(null, {
      status: 204,
      headers: {
        ...CORS_HEADERS,
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Accept, Authorization, MCP-Protocol-Version, Mcp-Session-Id, Last-Event-ID",
        "Access-Control-Max-Age": "86400",
      },
    });
  }
  if (method !== "POST") {
    // Stateless server: no SSE stream on GET and no sessions to DELETE.
    return json({ error: "METHOD_NOT_ALLOWED", message: "Use POST /mcp with a JSON-RPC 2.0 message (MCP Streamable HTTP)." }, 405, { Allow: "POST, OPTIONS" });
  }

  const protoHeaderRaw = c.req.header("mcp-protocol-version");
  if (protoHeaderRaw !== undefined && !MCP_SUPPORTED_PROTOCOLS.includes(protoHeaderRaw.trim())) {
    return rpcError(null, INVALID_REQUEST, "Unsupported MCP-Protocol-Version: " + protoHeaderRaw.slice(0, 40), 400);
  }
  const protoHeader = protoHeaderRaw?.trim() || MCP_DEFAULT_PROTOCOL;

  const ct = c.req.header("content-type");
  if (ct && !/^application\/json\b/i.test(ct.trim())) {
    return rpcError(null, INVALID_REQUEST, "Content-Type must be application/json", 415);
  }
  const raw = await c.req.text();
  if (raw.length > MAX_BODY_BYTES) return rpcError(null, INVALID_REQUEST, "Request body too large", 413);
  let msg: unknown;
  try {
    msg = JSON.parse(raw);
  } catch {
    return rpcError(null, PARSE_ERROR, "Parse error", 400);
  }
  if (Array.isArray(msg)) return rpcError(null, INVALID_REQUEST, "JSON-RPC batching is not supported", 400);
  if (typeof msg !== "object" || msg === null) return rpcError(null, INVALID_REQUEST, "Invalid Request", 400);
  const m = msg as { jsonrpc?: unknown; id?: unknown; method?: unknown; params?: unknown; result?: unknown; error?: unknown };

  const accepted = () => new Response(null, { status: 202, headers: { ...CORS_HEADERS, "MCP-Protocol-Version": protoHeader } });
  if (typeof m.method !== "string") {
    // A response from the client to a server request (this server sends none): accept and ignore.
    if ("result" in m || "error" in m) return accepted();
    return rpcError(null, INVALID_REQUEST, "Invalid Request", 400);
  }
  const hasId = "id" in m && m.id !== undefined && m.id !== null;
  if (!hasId) return accepted(); // notification, e.g. notifications/initialized or notifications/cancelled
  const id = m.id as Id;
  if (typeof id !== "string" && typeof id !== "number") return rpcError(null, INVALID_REQUEST, "Invalid Request: id must be a string or number", 400);
  if (m.jsonrpc !== "2.0") return rpcError(id, INVALID_REQUEST, "Invalid Request: jsonrpc must be \"2.0\"", 400);
  if (m.params !== undefined && (typeof m.params !== "object" || m.params === null || Array.isArray(m.params))) {
    return rpcError(id, INVALID_PARAMS, "params must be an object");
  }
  try {
    return await dispatch(c, id, m.method, (m.params ?? {}) as Record<string, unknown>, protoHeader);
  } catch (e) {
    console.error("[mcp] internal:", (e as Error).message);
    return rpcError(id, INTERNAL_ERROR, "Internal error");
  }
}

/** Discovery document for remote MCP clients and directories. */
export function mcpDiscoveryDocument(cfg: Config) {
  const api = cfg.publicBaseUrl.replace(/\/+$/, "");
  return {
    name: MCP_SERVER_INFO.name,
    version: MCP_SERVER_INFO.version,
    description: "Hosted Streamable HTTP MCP server for Viper402: Solana + Base pre-trade token safety, holder risk, pre-sign transaction firewall and safe-swap building.",
    transport: "streamable-http",
    endpoints: [api + "/mcp", "https://viper402.dev/mcp"],
    protocolVersions: MCP_SUPPORTED_PROTOCOLS,
    tools: toolDefs().map((t) => t.name),
    authentication: "none",
    freeTier: { callsPerDayPerIp: cfg.freeTierDailyLimit, appliesTo: "tools/call", resetsAt: "00:00 UTC" },
    paidApi: { discovery: api + "/.well-known/x402", payment: "x402 V2, USDC on Solana or Base" },
    stdio: { package: "viper402-mcp", command: "npx -y viper402-mcp" },
  };
}
