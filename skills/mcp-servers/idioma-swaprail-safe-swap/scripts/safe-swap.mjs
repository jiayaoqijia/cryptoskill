#!/usr/bin/env node
// SwapRail Safe Swap runner (supports free /v1/quote and Credit Pass / x402 /v1/safe-build)
const BASE = process.env.SWAPRAIL_URL || "https://swaprail.txguard.app";
const API_KEY = process.env.SWAPRAIL_API_KEY || "";

const args = process.argv.slice(2);
const mode = args[0] || "quote";
const opts = {};
for (let i = 1; i < args.length; i += 2) {
  if (args[i]?.startsWith("--")) opts[args[i].slice(2)] = args[i + 1];
}

const payload = {
  chain: opts.chain || "base",
  tokenIn: opts.tokenIn || "native",
  tokenOut: opts.tokenOut || "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
  amountIn: opts.amountIn || "10000000000000000",
  ...(opts.sender ? { sender: opts.sender } : {}),
  ...(opts.slippageBps ? { slippageBps: Number(opts.slippageBps) } : {})
};

const path = mode === "safe-build" ? "/v1/safe-build" : mode === "pro-quote" ? "/v1/pro-quote" : "/v1/quote";
const headers = { "content-type": "application/json" };
if (API_KEY) headers["X-SwapRail-Key"] = API_KEY;

const res = await fetch(BASE + path, { method: "POST", headers, body: JSON.stringify(payload) });
const data = await res.json();
console.log(JSON.stringify({ status: res.status, ...data }, null, 2));
if (res.status >= 400) process.exitCode = 1;
