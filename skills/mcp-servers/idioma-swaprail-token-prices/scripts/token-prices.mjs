#!/usr/bin/env node
// SwapRail Batch Token Prices runner (Credit Pass or x402 challenge inspection)
const BASE = process.env.SWAPRAIL_URL || "https://swaprail.txguard.app";
const API_KEY = process.env.SWAPRAIL_API_KEY || "";

const args = process.argv.slice(2);
const opts = {};
for (let i = 0; i < args.length; i += 2) {
  if (args[i]?.startsWith("--")) opts[args[i].slice(2)] = args[i + 1];
}

const chain = opts.chain || "base";
const tokens = (opts.tokens || "native,0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913").split(",").map((s) => s.trim()).filter(Boolean);
const headers = { "content-type": "application/json" };
if (API_KEY) headers["X-SwapRail-Key"] = API_KEY;

const res = await fetch(BASE + "/v1/token-prices", {
  method: "POST",
  headers,
  body: JSON.stringify({ chain, tokens, includeDex: opts.includeDex !== "false" })
});
const data = await res.json();
console.log(JSON.stringify({ status: res.status, ...data }, null, 2));
if (res.status >= 400) process.exitCode = 1;
