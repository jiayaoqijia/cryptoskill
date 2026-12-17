import type { Config } from "../config.js";

export class UpstreamError extends Error {
  constructor(public readonly source: string, message: string, public readonly status?: number) {
    super(source + ": " + message);
  }
}

/** JSON fetch bound to an AbortSignal (timeouts / shared deadline). */
export async function fetchJson<T>(url: string, init: RequestInit & { signal: AbortSignal }, source: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (e) {
    const err = e as Error;
    throw new UpstreamError(source, err.name === "TimeoutError" || err.name === "AbortError" ? "timeout" : "network error");
  }
  const text = await res.text();
  if (!res.ok) throw new UpstreamError(source, "HTTP " + res.status + " " + text.slice(0, 200), res.status);
  try { return JSON.parse(text) as T; } catch { throw new UpstreamError(source, "invalid JSON"); }
}

let rpcId = 0;
/** JSON-RPC call to the configured Solana RPC (any standard provider; Helius adds DAS + priority-fee API). */
export async function rpc<T>(cfg: Config, method: string, params: unknown, signal: AbortSignal): Promise<T> {
  const body = JSON.stringify({ jsonrpc: "2.0", id: ++rpcId, method, params });
  const out = await fetchJson<{ result?: T; error?: { code: number; message: string } }>(
    cfg.rpcUrl,
    { method: "POST", headers: { "content-type": "application/json" }, body, signal },
    "rpc:" + method,
  );
  if (out.error) throw new UpstreamError("rpc:" + method, out.error.message, out.error.code);
  return out.result as T;
}

export function jupiterHeaders(cfg: Config): Record<string, string> {
  const h: Record<string, string> = { "content-type": "application/json" };
  if (cfg.jupiterApiKey) h["x-api-key"] = cfg.jupiterApiKey;
  return h;
}

export function deadline(ms: number): AbortSignal {
  return AbortSignal.timeout(ms);
}
