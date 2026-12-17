/**
 * Minimal, dependency-free MCP server over stdio (line-delimited JSON-RPC 2.0).
 * Implements: initialize, notifications/* (no reply), ping, tools/list, tools/call.
 * stdout carries only JSON-RPC messages; all logs go to stderr.
 */
import { createInterface } from "node:readline";

export type Json = null | boolean | number | string | Json[] | { [k: string]: Json };
export interface ToolResult { content: { type: "text"; text: string }[]; isError?: boolean }
export interface ToolDef {
  name: string;
  title: string;
  description: string;
  inputSchema: Record<string, unknown>;
  annotations?: Record<string, boolean>;
  /** Returns an error message for invalid args, or null when valid. */
  validate: (args: Record<string, unknown>) => string | null;
  run: (args: Record<string, unknown>) => Promise<ToolResult>;
}

export const PARSE_ERROR = -32700;
export const INVALID_REQUEST = -32600;
export const METHOD_NOT_FOUND = -32601;
export const INVALID_PARAMS = -32602;
export const INTERNAL_ERROR = -32603;

const SUPPORTED_PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];

class RpcError extends Error {
  constructor(public readonly code: number, message: string) { super(message); }
}

export interface ServerInfo { name: string; version: string }

export function createMcpServer(info: ServerInfo, tools: ToolDef[], log: (...a: unknown[]) => void) {
  const byName = new Map(tools.map((t) => [t.name, t] as const));

  async function dispatch(method: string, params: Record<string, unknown>): Promise<unknown> {
    switch (method) {
      case "initialize": {
        const requested = typeof params.protocolVersion === "string" ? params.protocolVersion : SUPPORTED_PROTOCOLS[0];
        const protocolVersion = SUPPORTED_PROTOCOLS.includes(requested) ? requested : SUPPORTED_PROTOCOLS[0];
        return { protocolVersion, capabilities: { tools: {} }, serverInfo: info };
      }
      case "ping":
        return {};
      case "tools/list":
        return {
          tools: tools.map((t) => ({ name: t.name, title: t.title, description: t.description, inputSchema: t.inputSchema, ...(t.annotations ? { annotations: t.annotations } : {}) })),
        };
      case "tools/call": {
        const name = params.name;
        if (typeof name !== "string") throw new RpcError(INVALID_PARAMS, "params.name (string) is required");
        const tool = byName.get(name);
        if (!tool) throw new RpcError(INVALID_PARAMS, "Unknown tool: " + name);
        const rawArgs = params.arguments ?? {};
        if (typeof rawArgs !== "object" || rawArgs === null || Array.isArray(rawArgs)) throw new RpcError(INVALID_PARAMS, "params.arguments must be an object");
        const args = rawArgs as Record<string, unknown>;
        const problem = tool.validate(args);
        if (problem) throw new RpcError(INVALID_PARAMS, "Invalid arguments for " + name + ": " + problem);
        try {
          return await tool.run(args);
        } catch (e) {
          // Tool execution failures are reported in-band so the model can see them.
          return { content: [{ type: "text", text: "Error: " + ((e as Error).message ?? String(e)) }], isError: true } satisfies ToolResult;
        }
      }
      default:
        throw new RpcError(METHOD_NOT_FOUND, "Method not found: " + method);
    }
  }

  const send = (msg: unknown) => { process.stdout.write(JSON.stringify(msg) + "\n"); };
  const reply = (id: unknown, result: unknown) => send({ jsonrpc: "2.0", id, result });
  const fail = (id: unknown, code: number, message: string) => send({ jsonrpc: "2.0", id: id ?? null, error: { code, message } });

  async function handle(msg: unknown): Promise<void> {
    if (typeof msg !== "object" || msg === null || Array.isArray(msg)) return fail(null, INVALID_REQUEST, "Invalid Request");
    const m = msg as { jsonrpc?: unknown; id?: unknown; method?: unknown; params?: unknown };
    const hasId = "id" in m && m.id !== undefined;
    if (typeof m.method !== "string") {
      if (hasId && ("result" in m || "error" in m)) return; // a response to a server request (we send none): ignore
      return fail(hasId ? m.id : null, INVALID_REQUEST, "Invalid Request");
    }
    if (!hasId) return; // notification (e.g. notifications/initialized, notifications/cancelled): never reply
    if (m.params !== undefined && (typeof m.params !== "object" || m.params === null || Array.isArray(m.params))) {
      return fail(m.id, INVALID_PARAMS, "params must be an object");
    }
    try {
      reply(m.id, await dispatch(m.method, (m.params ?? {}) as Record<string, unknown>));
    } catch (e) {
      if (e instanceof RpcError) return fail(m.id, e.code, e.message);
      log("internal error:", (e as Error).message);
      return fail(m.id, INTERNAL_ERROR, "Internal error");
    }
  }

  return {
    start() {
      const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
      rl.on("line", (line) => {
        const text = line.trim();
        if (!text) return;
        let parsed: unknown;
        try { parsed = JSON.parse(text); } catch { fail(null, PARSE_ERROR, "Parse error"); return; }
        if (Array.isArray(parsed)) {
          if (!parsed.length) { fail(null, INVALID_REQUEST, "Invalid Request"); return; }
          for (const item of parsed) void handle(item);
        } else void handle(parsed);
      });
      rl.on("close", () => process.exit(0));
    },
  };
}
