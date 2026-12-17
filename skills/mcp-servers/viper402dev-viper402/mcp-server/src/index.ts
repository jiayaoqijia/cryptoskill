#!/usr/bin/env node
/**
 * viper402-mcp — MCP server exposing Viper402 tools to AI agents (Claude Code,
 * Cursor, elizaOS, Codex). Pays per call with x402 V2 (exact scheme, Solana USDC)
 * when SOLANA_PRIVATE_KEY is set; otherwise uses the opt-in 15/day free tier
 * (sends X-Viper402-Free-Tier: 1 on every /v1/* request).
 *
 * Env:
 *   VIPER402_API_URL     API base URL (default https://api.viper402.dev)
 *   SOLANA_PRIVATE_KEY   optional; base58 64-byte secret key or JSON byte array
 *   SOLANA_RPC_URL       optional; RPC used by the x402 client to build payments
 *   VIPER402_MAX_PRICE_USDC optional per-call spend cap (default 0.05)
 */
import { x402Client, wrapFetchWithPayment, decodePaymentResponseHeader } from "@x402/fetch";
import type { PaymentRequirements } from "@x402/fetch";
import { ExactSvmScheme } from "@x402/svm/exact/client";
import { toClientSvmSigner } from "@x402/svm";
import { createKeyPairSignerFromBytes, getBase58Encoder } from "@solana/kit";
import { createMcpServer, type ToolResult } from "./rpc.js";
import { buildTools } from "./tools.js";

const VERSION = "0.4.0";

const API = (process.env.VIPER402_API_URL ?? "https://api.viper402.dev").replace(/\/+$/, "");
const MAX_ATOMIC = BigInt(Math.round(Number(process.env.VIPER402_MAX_PRICE_USDC ?? "0.05") * 1e6));
const log = (...a: unknown[]) => console.error("[viper402-mcp]", ...a); // stdout is the MCP channel

function parseSecret(raw: string): Uint8Array {
  const s = raw.trim();
  if (s.startsWith("[")) return new Uint8Array(JSON.parse(s) as number[]);
  return new Uint8Array(getBase58Encoder().encode(s));
}

async function makeFetch(): Promise<{ fetch: typeof fetch; payer: string | null }> {
  const raw = process.env.SOLANA_PRIVATE_KEY;
  if (!raw) return { fetch: globalThis.fetch, payer: null };
  const bytes = parseSecret(raw);
  if (bytes.length !== 64) throw new Error("SOLANA_PRIVATE_KEY must be a 64-byte secret key (base58 or JSON array)");
  const signer = toClientSvmSigner(await createKeyPairSignerFromBytes(bytes));
  // V2 only: register the exact SVM scheme for Solana CAIP-2 networks (no V1 registrations).
  const client = new x402Client((_v: number, reqs: PaymentRequirements[]) => {
    const ok = reqs.filter((r) => r.network.startsWith("solana:") && BigInt(r.amount) <= MAX_ATOMIC);
    if (!ok.length) throw new Error("No acceptable Solana payment option under the per-call cap");
    return ok[0]!;
  }).register("solana:*", new ExactSvmScheme(signer, process.env.SOLANA_RPC_URL ? { rpcUrl: process.env.SOLANA_RPC_URL } : undefined));
  return { fetch: wrapFetchWithPayment(globalThis.fetch, client), payer: signer.address };
}

async function call(f: typeof fetch, path: string, body: unknown, paid: boolean): Promise<ToolResult> {
  const headers: Record<string, string> = { "content-type": "application/json" };
  // No payment wallet configured: opt in to the 15/day free tier (unpaid calls otherwise get HTTP 402).
  if (!paid) headers["X-Viper402-Free-Tier"] = "1";
  const res = await f(API + path, { method: "POST", headers, body: JSON.stringify(body) });
  const text = await res.text();
  let json: unknown;
  try { json = JSON.parse(text); } catch { json = { raw: text.slice(0, 500) }; }
  const meta: Record<string, unknown> = { status: res.status };
  const remaining = res.headers.get("x-ratelimit-remaining");
  if (remaining !== null) meta.freeTierRemaining = Number(remaining);
  const pr = res.headers.get("payment-response");
  if (pr) { try { meta.payment = decodePaymentResponseHeader(pr); } catch { /* ignore */ } }
  if (res.status === 402 && !paid) meta.hint = "Free tier exhausted. Set SOLANA_PRIVATE_KEY (wallet holding USDC) to pay per call via x402.";
  return { content: [{ type: "text" as const, text: JSON.stringify({ ...meta, result: json }, null, 2) }], isError: !res.ok };
}

async function main() {
  const { fetch: f, payer } = await makeFetch();
  const paid = payer !== null;
  log("v" + VERSION + " API=" + API + " mode=" + (paid ? "x402-paid payer=" + payer : "free-tier"));
  const tools = buildTools((path, body) => call(f, path, body, paid));
  createMcpServer({ name: "viper402-mcp", version: VERSION }, tools, log).start();
}

main().catch((e) => { log("fatal:", (e as Error).message); process.exit(1); });
