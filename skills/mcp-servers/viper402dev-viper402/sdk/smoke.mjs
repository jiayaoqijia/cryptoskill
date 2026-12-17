import { Viper402Client, Viper402PaymentRequiredError, createViper402Tools, createViper402ElizaPlugin, isBatchError } from "./dist/index.js";
import { createViper402Tools as t2 } from "viper402-sdk/tools";
import { createViper402ElizaPlugin as e2 } from "viper402-sdk/eliza";
let seen = {};
const spy = (u, i) => fetch(u, i).then((r) => { seen = { rem: r.headers.get("x-ratelimit-remaining"), tier: r.headers.get("x-viper402-tier") }; return r; });
const c = new Viper402Client({ fetch: spy, freeTier: true });
console.log("health", JSON.stringify(await c.health()));
const p = await c.preflight({ mint: "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So" });
console.log("preflight mSOL", p.verdict, p.riskScore, p.flags.join(","), seen);
const tools = createViper402Tools(c);
const b = await tools[1].execute({ mints: ["J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1", "So11111111111111111111111111111111111111112"] });
console.log("tool batch", b.safeCount, b.cautionCount, b.blockCount, b.errorCount, b.results.map((r) => isBatchError(r) ? "ERR" : r.verdict + ":" + r.riskScore).join(" "), seen);
const paid = new Viper402Client({ fetch: (u, i) => fetch(u, i) });
try { await paid.preflight({ mint: "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN" }); console.log("UNEXPECTED 200"); }
catch (e) { console.log("custom fetch w/o freeTier ->", e instanceof Viper402PaymentRequiredError ? "402 PaymentRequired, header " + (e.paymentRequired ? "present" : "missing") : e.message); }
const plugin = createViper402ElizaPlugin(c);
console.log("eliza", plugin.name, plugin.actions.map((a) => a.name).join(","), await plugin.actions[0].validate({}, { content: { text: "is JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN safe" } }));
console.log("tools", tools.map((t) => t.name).join(","), typeof t2, typeof e2, new Viper402Client().freeTier);
