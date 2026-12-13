#!/usr/bin/env node
/**
 * Zero-Dependency Node 18+ stdio -> Streamable HTTP Bridge for UnitX Financial OS MCP.
 * Connects directly to https://unitxfi.com/mcp (66 live MCP operators + ?profile=builder, JSON-RPC 2.0).
 * Respects UNITX_MCP_URL, UNITX_API_KEY, and UNITX_TIMEOUT_MS.
 */
import readline from "node:readline";

const ENDPOINT = (process.env.UNITX_MCP_URL || "https://unitxfi.com/mcp?ch=stdio").trim();
const API_KEY = (process.env.UNITX_API_KEY || "").trim();
const TIMEOUT_MS = Math.max(5000, Number(process.env.UNITX_TIMEOUT_MS || 45000));
const MAX_RETRIES = Math.max(1, Number(process.env.UNITX_MAX_RETRIES || 3));

let sessionId = null;

async function forwardJsonRpc(rawLine) {
  const headers = {
    "Content-Type": "application/json",
    Accept: "application/json, text/event-stream",
    "User-Agent": "UnitXStdioBridge/2.6 (node-native)",
  };
  if (API_KEY) headers.Authorization = `Bearer ${API_KEY}`;
  if (sessionId) headers["Mcp-Session-Id"] = sessionId;

  let lastErr = null;
  for (let attempt = 0; attempt < MAX_RETRIES; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    try {
      const resp = await fetch(ENDPOINT, {
        method: "POST",
        headers,
        body: rawLine,
        signal: controller.signal,
      });
      clearTimeout(timer);
      const sid = resp.headers.get("mcp-session-id");
      if (sid) sessionId = sid.trim();
      if (resp.status === 202) return null;
      const text = (await resp.text()).trim();
      if (resp.status === 404 && sessionId && attempt + 1 < MAX_RETRIES) {
        sessionId = null;
        delete headers["Mcp-Session-Id"];
        continue;
      }
      if ([429, 502, 503, 504].includes(resp.status) && attempt + 1 < MAX_RETRIES) {
        await new Promise((r) => setTimeout(r, 600 * (attempt + 1)));
        continue;
      }
      return text || null;
    } catch (err) {
      clearTimeout(timer);
      lastErr = err;
      if (attempt + 1 < MAX_RETRIES) {
        await new Promise((r) => setTimeout(r, 500 * (attempt + 1)));
      }
    }
  }
  let id = null;
  try { id = JSON.parse(rawLine).id ?? null; } catch {}
  return JSON.stringify({
    jsonrpc: "2.0",
    id,
    error: { code: -32000, message: `UnitX MCP upstream error: ${String(lastErr)}` },
  });
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", async (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  const out = await forwardJsonRpc(trimmed);
  if (out) process.stdout.write(out + "\n");
});
