#!/usr/bin/env node
// SwapRail Deterministic EVM ABI Calldata Encoder runner
const BASE = process.env.SWAPRAIL_URL || "https://swaprail.txguard.app";
const API_KEY = process.env.SWAPRAIL_API_KEY || "";

const args = process.argv.slice(2);
const opts = {};
for (let i = 0; i < args.length; i += 2) {
  if (args[i]?.startsWith("--")) opts[args[i].slice(2)] = args[i + 1];
}

const body = {
  chain: opts.chain || "base",
  op: opts.op || "erc20_revoke",
  ...(opts.token ? { token: opts.token } : {}),
  ...(opts.spender ? { spender: opts.spender } : {}),
  ...(opts.recipient ? { recipient: opts.recipient } : {}),
  ...(opts.amount ? { amount: opts.amount } : {}),
  ...(opts.signature ? { signature: opts.signature } : {}),
  ...(opts.to ? { to: opts.to } : {})
};

const headers = { "content-type": "application/json" };
if (API_KEY) headers["X-SwapRail-Key"] = API_KEY;

const res = await fetch(BASE + "/v1/encode-call", { method: "POST", headers, body: JSON.stringify(body) });
const data = await res.json();
console.log(JSON.stringify({ status: res.status, ...data }, null, 2));
if (res.status >= 400) process.exitCode = 1;
