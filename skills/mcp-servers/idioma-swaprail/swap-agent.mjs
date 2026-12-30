// Minimal example: quote and build a swap with SwapRail (no dependencies, Node 18+).
// Usage: node swap-agent.mjs 0xYourWalletAddress
const BASE = "https://swaprail.txguard.app";
const sender = process.argv[2] || "0x000000000000000000000000000000000000dEaD";
const args = { chain: "base", tokenIn: "native", tokenOut: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", amountIn: "1000000000000000", sender };
async function call(name, a) {
  const r = await fetch(BASE + "/mcp", { method: "POST", headers: { "content-type": "application/json", accept: "application/json, text/event-stream" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: a } }) });
  const j = await r.json(); return j.result.structuredContent || j.result.content[0].text;
}
console.log("quote:", await call("swap_quote", args));
const b = await call("swap_build", args);
console.log("unsigned tx:", b.tx ? { to: b.tx.to, value: b.tx.value, dataBytes: (b.tx.data.length - 2) / 2 } : b);
console.log("Sign and send b.tx from", sender, "with your own wallet. SwapRail never holds funds.");
