import { test } from "node:test";
import assert from "node:assert/strict";
import { analyzeHolders, classifyHolder, HolderRiskRequest, type RawHolder } from "../src/services/holderRisk.js";
import app from "../src/index.js";

const MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN";
const SUPPLY = 1_000_000_000n;
// Random on-curve-looking EOA wallets (real wallet keys are on the ed25519 curve).
const EOAS = [
  "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM", "5tzFkiKscXHK5ZXCGbXZxdw7gTjjD1mBwuoFbhUvuAi9",
  "2AQdpHJ2JpcEgPiATUXjQxA8QmafFegfQwSLWSprPicm", "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",
  "HN7cABqLq46Es1jh92dQQisAq662SmxELLLsHHe4YWrH", "BQcdHdAQW1hczDbBi9hiegXAR7A98Q9jx3X3iBBBDiq4",
];
const POOL_OWNER_WHIRLPOOL = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"; // a Whirlpool pool account
const ACC = (i: number) => "Acct" + "1".repeat(40 - String(i).length) + i;

const eoa = (i: number, amount: bigint): RawHolder => ({ tokenAccount: ACC(i), amount, owner: EOAS[i % EOAS.length], ownerProgram: "11111111111111111111111111111111", ownerExecutable: false });

const base = { mint: MINT, supplyRaw: SUPPLY, decimals: 6, mintAuthority: null, freezeAuthority: null, tokenProgram: "spl-token" as const };

test("classifyHolder: known LP authority, LP program owner, protocol program, executable and EOA", () => {
  assert.equal(classifyHolder({ tokenAccount: "a", amount: 1n, owner: "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1", ownerProgram: "11111111111111111111111111111111", ownerExecutable: false }).kind, "lp");
  const w = classifyHolder({ tokenAccount: "a", amount: 1n, owner: POOL_OWNER_WHIRLPOOL, ownerProgram: "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc", ownerExecutable: false });
  assert.equal(w.kind, "lp"); assert.equal(w.label, "Orca Whirlpool");
  assert.equal(classifyHolder({ tokenAccount: "a", amount: 1n, owner: POOL_OWNER_WHIRLPOOL, ownerProgram: "KLend2g3cP87fffoy8q1mQqGKjrxjC8boSyAYavgmjD", ownerExecutable: false }).kind, "program");
  assert.equal(classifyHolder({ tokenAccount: "a", amount: 1n, owner: POOL_OWNER_WHIRLPOOL, ownerProgram: "BPFLoaderUpgradeab1e11111111111111111111111", ownerExecutable: true }).kind, "program");
  assert.equal(classifyHolder(eoa(0, 1n)).kind, "eoa");
});

test("LP exclusion: a DEX pool holding 40% is not a single-whale flag", () => {
  const holders: RawHolder[] = [
    { tokenAccount: ACC(99), amount: 400_000_000n, owner: "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1", ownerProgram: "11111111111111111111111111111111", ownerExecutable: false },
    ...[0, 1, 2, 3, 4].map((i) => eoa(i, 20_000_000n)),
  ];
  const r = analyzeHolders({ ...base, holders });
  assert.equal(r.concentration.top1Pct, 40);
  assert.equal(r.concentration.top1EoaPct, 2);
  assert.equal(r.lp.detectedInTop20, 1);
  assert.equal(r.lp.totalLpPct, 40);
  assert.equal(r.lp.accounts[0].label, "Raydium Authority V4");
  assert.ok(!r.flags.some((f) => f.startsWith("SINGLE_EOA")));
  assert.ok(r.flags.includes("LP_DETECTED"));
  assert.equal(r.topHolders[0].isPoolOrProgram, true);
  assert.equal(r.verdict, "SAFE");
});

test("scoring: single EOA over 25% + extreme top5 => BLOCK", () => {
  const holders = [eoa(0, 300_000_000n), eoa(1, 200_000_000n), eoa(2, 150_000_000n), eoa(3, 100_000_000n), eoa(4, 50_000_000n)];
  const r = analyzeHolders({ ...base, holders });
  assert.equal(r.concentration.top5EoaPct, 80);
  assert.ok(r.flags.includes("SINGLE_EOA_OVER_25PCT"));
  assert.ok(r.flags.includes("EXTREME_TOP5_EOA_CONCENTRATION"));
  assert.ok(r.flags.includes("HIGH_TOP10_EOA_CONCENTRATION"));
  assert.ok(r.flags.includes("NO_RECOGNIZED_LP_IN_TOP20"));
  assert.equal(r.verdict, "BLOCK");
  assert.equal(r.whales.eoaOver10Pct, 3); // 30, 20, 15 (10 is not > 10)
  assert.equal(r.concentration.hhiEoa, 900 + 400 + 225 + 100 + 25);
});

test("scoring: single EOA over 10% => SINGLE_EOA_OVER_10PCT; >50% is hard BLOCK", () => {
  const r1 = analyzeHolders({ ...base, holders: [eoa(0, 120_000_000n), { ...eoa(1, 50_000_000n), owner: "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1" }] });
  assert.ok(r1.flags.includes("SINGLE_EOA_OVER_10PCT"));
  assert.equal(r1.verdict, "SAFE"); // 20 points
  const r2 = analyzeHolders({ ...base, holders: [eoa(0, 600_000_000n)] });
  assert.ok(r2.flags.includes("SINGLE_EOA_OVER_50PCT"));
  assert.equal(r2.verdict, "BLOCK");
});

test("authorities: active mint + freeze => CAUTION; issuer stablecoin and verified LST are exempt", () => {
  const r = analyzeHolders({ ...base, mintAuthority: EOAS[0], freezeAuthority: EOAS[1], holders: [{ ...eoa(1, 10_000_000n), owner: "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1" }] });
  assert.ok(r.flags.includes("MINT_AUTHORITY_ACTIVE") && r.flags.includes("FREEZE_AUTHORITY_ACTIVE"));
  assert.equal(r.verdict, "CAUTION");
  const usdc = analyzeHolders({ ...base, mint: "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", mintAuthority: EOAS[0], freezeAuthority: EOAS[1], holders: [eoa(0, 10_000_000n)] });
  assert.ok(usdc.flags.includes("MINT_AUTHORITY_ISSUER") && usdc.flags.includes("FREEZE_AUTHORITY_ISSUER"));
  assert.ok(!usdc.flags.includes("NO_RECOGNIZED_LP_IN_TOP20"));
  assert.equal(usdc.verdict, "SAFE");
  const usdcWhale = analyzeHolders({ ...base, mint: "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", holders: [eoa(0, 200_000_000n), eoa(1, 150_000_000n)] });
  assert.ok(usdcWhale.flags.includes("SINGLE_EOA_OVER_10PCT") && usdcWhale.flags.includes("ISSUER_STABLECOIN"));
  assert.equal(usdcWhale.riskScore, 0);
  const msol = analyzeHolders({ ...base, mint: "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", mintAuthority: "3JLPCS1qM2zRw3Dp6V4hZnYHd4toMNPkNesXdX9tg6KM", holders: [eoa(0, 10_000_000n)] });
  assert.ok(msol.flags.includes("VERIFIED_LST_MINT"));
  assert.ok(!msol.flags.includes("MINT_AUTHORITY_ACTIVE"));
  assert.equal(msol.verdict, "SAFE");
});

test("unrecognized PDAs: excluded from EOA metrics but large combined share is flagged", () => {
  const pda = (i: number, amount: bigint): RawHolder => ({ tokenAccount: ACC(50 + i), amount, owner: "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j2".slice(0, 0) + ["GThUX1Atko4tqhN2NaiTazWSeFWMuiUvfFnyJyUghFMK", "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"][i], ownerProgram: "11111111111111111111111111111111", ownerExecutable: false });
  const holders = [pda(1, 250_000_000n), pda(1, 200_000_000n), eoa(0, 20_000_000n)];
  const r = analyzeHolders({ ...base, holders });
  assert.equal(r.topHolders[0].isPoolOrProgram, true);
  assert.equal(r.concentration.top1EoaPct, 2);
  assert.ok(r.flags.includes("LARGE_UNRECOGNIZED_PDA_HOLDER") && r.flags.includes("HIGH_UNRECOGNIZED_PDA_CONCENTRATION"));
  assert.equal(r.verdict, "CAUTION");
});

test("native SOL mint and zero supply", () => {
  const sol = analyzeHolders({ ...base, mint: "So11111111111111111111111111111111111111112", supplyRaw: 0n, decimals: 9, holders: [eoa(0, 10n)] });
  assert.deepEqual(sol.flags, ["NATIVE_SOL_MINT"]);
  assert.equal(sol.verdict, "SAFE");
  const zero = analyzeHolders({ ...base, supplyRaw: 0n, holders: [] });
  assert.ok(zero.flags.includes("ZERO_SUPPLY"));
  assert.equal(zero.verdict, "BLOCK");
});

test("input validation: missing / invalid mint rejected, valid mint accepted", () => {
  assert.equal(HolderRiskRequest.safeParse({}).success, false);
  assert.equal(HolderRiskRequest.safeParse({ mint: "not-a-mint" }).success, false);
  assert.equal(HolderRiskRequest.safeParse({ mint: "0OIl" + "1".repeat(36) }).success, false);
  assert.equal(HolderRiskRequest.safeParse({ mint: MINT }).success, true);
});

// ---------- HTTP-level tests through the Hono app ----------
const env = {
  SOLANA_PAY_TO: "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF",
  PUBLIC_BASE_URL: "https://api.viper402.dev",
  SOLANA_RPC_URL: "https://rpc.invalid.example", // never reached by these tests
  RATE_LIMITER: {
    idFromName: (n: string) => n,
    get: () => ({ checkAndIncrement: async (limit: number) => ({ allowed: true, remaining: limit - 1 }), claim: async () => true }),
  },
} as never;
const ctx = { waitUntil() {}, passThroughOnException() {} } as never;
const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
  app.fetch(new Request("https://api.viper402.dev" + path, { method: "POST", headers: { "content-type": "application/json", "cf-connecting-ip": "203.0.113.9", ...headers }, body: JSON.stringify(body) }), env, ctx);

test("free tier: invalid / missing mint => HTTP 400", async () => {
  const r1 = await post("/v1/holder-risk?free=1", { mint: "nope" });
  assert.equal(r1.status, 400);
  assert.equal(((await r1.json()) as { error: string }).error, "INVALID_REQUEST");
  const r2 = await post("/v1/holder-risk", {}, { "X-Viper402-Free-Tier": "1" });
  assert.equal(r2.status, 400);
});

test("discovery: /openapi.json, /.well-known/x402 and /health list all 6 paid endpoints (5 Solana + 1 Base)", async () => {
  const get = (p: string) => app.fetch(new Request("https://api.viper402.dev" + p), env, ctx);
  const oa = (await (await get("/openapi.json")).json()) as { paths: Record<string, { post?: { "x-payment-info": { price: { amount: string } } } }> };
  assert.equal(oa.paths["/v1/holder-risk"].post?.["x-payment-info"].price.amount, "0.025");
  const paid = Object.values(oa.paths).filter((p) => p.post).length;
  assert.equal(paid, 6);
  const wk = (await (await get("/.well-known/x402")).json()) as { resources: string[] };
  assert.equal(wk.resources.length, 6);
  assert.ok(wk.resources.includes("https://api.viper402.dev/v1/holder-risk"));
  const h = (await (await get("/health")).json()) as { paidEndpoints: { path: string }[] };
  assert.equal(h.paidEndpoints.length, 6);
});

test("x402: unpaid POST /v1/holder-risk => 402 with V2 PAYMENT-REQUIRED (25000 atomic USDC, payTo, bazaar)", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const r = await post("/v1/holder-risk", { mint: MINT });
  assert.equal(r.status, 402);
  const hdr = r.headers.get("PAYMENT-REQUIRED");
  assert.ok(hdr, "PAYMENT-REQUIRED header present");
  const pr = JSON.parse(atob(hdr!)) as { x402Version: number; accepts: { amount: string; payTo: string; asset: string; network: string }[]; extensions?: Record<string, unknown> };
  assert.equal(pr.x402Version, 2);
  assert.equal(pr.accepts[0].amount, "25000");
  assert.equal(pr.accepts[0].payTo, "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF");
  assert.equal(pr.accepts[0].asset, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v");
  assert.ok(pr.extensions && "bazaar" in pr.extensions, "bazaar discovery extension present");
});
