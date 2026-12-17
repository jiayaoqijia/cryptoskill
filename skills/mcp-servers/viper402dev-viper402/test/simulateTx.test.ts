import { test } from "node:test";
import assert from "node:assert/strict";
import { decodeBase64Tx, decodeTransaction, runSimulateTx, SimulateTxInputError, type RpcFn } from "../src/services/simulateTx.js";
import { loadConfig } from "../src/config.js";
import app from "../src/index.js";
import { approveIx, assignIx, buildTx, burnIx, closeIx, cuLimitIx, cuPriceIx, key, memoIx, setAuthorityIx, tokenAccountData, transferIx } from "./txBuilder.js";

const WALLET = "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM";
const ATTACKER = "HN7cABqLq46Es1jh92dQQisAq662SmxELLLsHHe4YWrH";
const OTHER = "5tzFkiKscXHK5ZXCGbXZxdw7gTjjD1mBwuoFbhUvuAi9";
const TOKEN_ACC = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU";
const MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";
const UNKNOWN_PROG = "BQcdHdAQW1hczDbBi9hiegXAR7A98Q9jx3X3iBBBDiq4";
const JUP = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4";
const ALT = "2AQdpHJ2JpcEgPiATUXjQxA8QmafFegfQwSLWSprPicm";

const cfg = loadConfig({ SOLANA_RPC_URL: "https://rpc.invalid.example", PUBLIC_BASE_URL: "https://api.viper402.dev" } as never);

type Acc = { lamports: number; owner: string; data: [string, string]; executable?: boolean } | null;
const sys = (lamports: number): Acc => ({ lamports, owner: "11111111111111111111111111111111", data: ["", "base64"] });
const tok = (owner: string, amount: bigint): Acc => ({ lamports: 2039280, owner: "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", data: [tokenAccountData(MINT, owner, amount), "base64"] });

/** Fake RPC: pre-state from \`pre\`, simulated post-state from \`post\` (defaults to pre). */
function fakeRpc(pre: Record<string, Acc>, post: Record<string, Acc> = {}, sim: { err?: unknown; logs?: string[]; units?: number } = {}, extra: Record<string, Acc> = {}): RpcFn & { calls: string[] } {
  const calls: string[] = [];
  const fn = (async (method: string, params: unknown) => {
    calls.push(method);
    const p = params as [unknown, { accounts?: { addresses: string[] } }];
    if (method === "getMultipleAccounts") return { value: (p[0] as string[]).map((a) => extra[a] ?? pre[a] ?? null) };
    if (method === "simulateTransaction") {
      const addrs = p[1].accounts?.addresses ?? [];
      return { value: { err: sim.err ?? null, logs: sim.logs ?? ["Program log: ok"], unitsConsumed: sim.units ?? 1500, accounts: addrs.map((a) => (a in post ? post[a] : pre[a] ?? null)) } };
    }
    throw new Error("unexpected " + method);
  }) as RpcFn & { calls: string[] };
  fn.calls = calls;
  return fn;
}

test("decoder: legacy + v0 round trip, ALT indexes", () => {
  const legacy = decodeTransaction(decodeBase64Tx(buildTx(WALLET, [memoIx(WALLET, "hi")])));
  assert.equal(legacy.version, "legacy");
  assert.equal(legacy.staticKeys[0], WALLET);
  assert.equal(legacy.instructions.length, 1);
  const v0 = decodeTransaction(decodeBase64Tx(buildTx(WALLET, [transferIx(WALLET, OTHER, 1000n)], { v0: true, lookups: [{ table: ALT, writable: [0], readonly: [], keys: [OTHER] }] })));
  assert.equal(v0.version, 0);
  assert.equal(v0.lookups.length, 1);
  assert.deepEqual(v0.lookups[0].writable, [0]);
});

test("benign ComputeBudget + memo + self-transfer => SAFE", async () => {
  const tx = buildTx(WALLET, [cuLimitIx(20000), cuPriceIx(1000n), memoIx(WALLET, "viper402"), transferIx(WALLET, WALLET, 1000n)]);
  const r = await runSimulateTx(cfg, { transaction: tx }, fakeRpc({ [WALLET]: sys(1_000_000_000) }, { [WALLET]: sys(999_995_000) }));
  assert.equal(r.verdict, "SAFE");
  assert.equal(r.riskScore, 0);
  assert.deepEqual(r.flags, []);
  assert.equal(r.txVersion, "legacy");
  assert.equal(r.signer, WALLET);
  assert.equal(r.feePayer, WALLET);
  assert.equal(r.simulation.ok, true);
  assert.equal(r.simulation.solDeltaLamports, "-5000");
  assert.equal(r.dangerousInstructions.length, 0);
  assert.ok(r.programIds.every((p) => p.known));
});

test("SystemProgram.Assign drainer => BLOCK SYSTEM_ASSIGN_OWNER (and post-sim owner change)", async () => {
  const tx = buildTx(WALLET, [assignIx(WALLET, ATTACKER)]);
  const r = await runSimulateTx(cfg, { transaction: tx }, fakeRpc({ [WALLET]: sys(5e9) }, { [WALLET]: { lamports: 5e9 - 5000, owner: ATTACKER, data: ["", "base64"] } }));
  assert.equal(r.verdict, "BLOCK");
  assert.ok(r.flags.includes("SYSTEM_ASSIGN_OWNER"));
  assert.ok(r.flags.includes("SIGNER_OWNER_CHANGED"));
  assert.equal(r.dangerousInstructions[0].details.newOwnerProgram, ATTACKER);
  assert.equal(r.riskScore, 100);
});

test("SPL SetAuthority (AccountOwner) takeover => BLOCK SPL_SET_AUTHORITY", async () => {
  const tx = buildTx(WALLET, [setAuthorityIx(TOKEN_ACC, WALLET, ATTACKER, 2)]);
  const r = await runSimulateTx(cfg, { transaction: tx }, fakeRpc({ [WALLET]: sys(1e9), [TOKEN_ACC]: tok(WALLET, 500n) }, { [TOKEN_ACC]: tok(ATTACKER, 500n) }));
  assert.equal(r.verdict, "BLOCK");
  assert.ok(r.flags.includes("SPL_SET_AUTHORITY"));
  assert.ok(r.flags.includes("TOKEN_ACCOUNT_OWNER_CHANGED"));
  assert.equal(r.dangerousInstructions[0].details.authorityType, "AccountOwner");
  assert.equal(r.dangerousInstructions[0].details.newAuthority, ATTACKER);
});

test("SPL Approve: unknown delegate => BLOCK; known program delegate with bounded amount => CAUTION", async () => {
  const pre = { [WALLET]: sys(1e9), [TOKEN_ACC]: tok(WALLET, 1000n) };
  const bad = await runSimulateTx(cfg, { transaction: buildTx(WALLET, [approveIx(TOKEN_ACC, ATTACKER, WALLET, 18446744073709551615n)]) }, fakeRpc(pre));
  assert.equal(bad.verdict, "BLOCK");
  assert.ok(bad.flags.includes("SPL_DELEGATE_APPROVAL"));
  assert.equal(bad.dangerousInstructions[0].details.unlimited, true);
  const ok = await runSimulateTx(cfg, { transaction: buildTx(WALLET, [approveIx(TOKEN_ACC, JUP, WALLET, 100n)]) }, fakeRpc(pre));
  assert.ok(ok.flags.includes("SPL_DELEGATE_APPROVAL"));
  assert.equal(ok.verdict, "CAUTION");
  assert.equal(ok.dangerousInstructions[0].severity, "high");
});

test("CloseAccount to a foreign destination => BLOCK; Burn => SPL_BURN", async () => {
  const pre = { [WALLET]: sys(1e9), [TOKEN_ACC]: tok(WALLET, 0n) };
  const c = await runSimulateTx(cfg, { transaction: buildTx(WALLET, [closeIx(TOKEN_ACC, ATTACKER, WALLET)]) }, fakeRpc(pre, { [TOKEN_ACC]: null }));
  assert.equal(c.verdict, "BLOCK");
  assert.ok(c.flags.includes("SPL_CLOSE_ACCOUNT_FOREIGN_DEST"));
  const b = await runSimulateTx(cfg, { transaction: buildTx(WALLET, [burnIx(TOKEN_ACC, MINT, WALLET, 10n)]) }, fakeRpc({ ...pre, [TOKEN_ACC]: tok(WALLET, 100n) }, { [TOKEN_ACC]: tok(WALLET, 90n) }));
  assert.ok(b.flags.includes("SPL_BURN"));
  assert.equal(b.simulation.tokenDeltas[0].delta, "-10");
  assert.equal(b.verdict, "CAUTION");
});

test("maxSolOut breach => BLOCK EXCEEDS_MAX_SOL_OUT", async () => {
  const tx = buildTx(WALLET, [transferIx(WALLET, OTHER, 2_000_000_000n)]);
  const r = await runSimulateTx(cfg, { transaction: tx, maxSolOut: 0.5 }, fakeRpc({ [WALLET]: sys(10e9), [OTHER]: sys(0) }, { [WALLET]: sys(10e9 - 2e9 - 5000), [OTHER]: sys(2e9) }));
  assert.equal(r.verdict, "BLOCK");
  assert.ok(r.flags.includes("EXCEEDS_MAX_SOL_OUT"));
  assert.equal(r.simulation.solDelta, -2.000005);
  assert.equal(r.solTransfers[0].sol, 2);
  const under = await runSimulateTx(cfg, { transaction: tx, maxSolOut: 5 }, fakeRpc({ [WALLET]: sys(10e9), [OTHER]: sys(0) }, { [WALLET]: sys(10e9 - 2e9 - 5000), [OTHER]: sys(2e9) }));
  assert.equal(under.verdict, "SAFE");
});

test("expectedProgramIds violation => UNEXPECTED_PROGRAM (BLOCK); unknown program flagged", async () => {
  const unk = { programId: UNKNOWN_PROG, accounts: [{ pubkey: WALLET, signer: true, writable: true }], data: new Uint8Array([1, 2, 3]) };
  const tx = buildTx(WALLET, [cuLimitIx(100000), unk]);
  const r = await runSimulateTx(cfg, { transaction: tx, expectedProgramIds: [JUP] }, fakeRpc({ [WALLET]: sys(1e9) }));
  assert.equal(r.verdict, "BLOCK");
  assert.ok(r.flags.includes("UNEXPECTED_PROGRAM"));
  assert.ok(r.flags.includes("UNKNOWN_PROGRAM_INVOKED"));
  const r2 = await runSimulateTx(cfg, { transaction: tx }, fakeRpc({ [WALLET]: sys(1e9) }));
  assert.deepEqual(r2.flags, ["UNKNOWN_PROGRAM_INVOKED"]);
  assert.equal(r2.verdict, "SAFE");
});

test("simulation failure => BLOCK SIMULATION_FAILED (fail-closed), logs preview capped", async () => {
  const logs = Array.from({ length: 40 }, (_, i) => "Program log: line " + i);
  const r = await runSimulateTx(cfg, { transaction: buildTx(WALLET, [transferIx(WALLET, OTHER, 1n)]) }, fakeRpc({ [WALLET]: sys(1e9) }, {}, { err: { InstructionError: [0, { Custom: 1 }] }, logs }));
  assert.equal(r.verdict, "BLOCK");
  assert.ok(r.flags.includes("SIMULATION_FAILED"));
  assert.equal(r.simulation.ok, false);
  assert.ok(r.simulation.logsPreview.length <= 12);
  assert.equal(r.simulation.solDelta, null);
});

test("v0 transaction with an Address Lookup Table resolves keys via getMultipleAccounts", async () => {
  const altData = new Uint8Array(56 + 32);
  altData.set(key(OTHER), 56);
  const altAcc: Acc = { lamports: 1, owner: "AddressLookupTab1e1111111111111111111111111", data: [btoa(String.fromCharCode(...altData)), "base64"] };
  const tx = buildTx(WALLET, [transferIx(WALLET, OTHER, 1000n)], { v0: true, lookups: [{ table: ALT, writable: [0], readonly: [], keys: [OTHER] }] });
  const rpcFn = fakeRpc({ [WALLET]: sys(1e9) }, { [WALLET]: sys(1e9 - 6000) }, {}, { [ALT]: altAcc });
  const r = await runSimulateTx(cfg, { transaction: tx }, rpcFn);
  assert.equal(r.txVersion, 0);
  assert.equal(r.altCount, 1);
  assert.equal(r.solTransfers[0].to, OTHER);
  assert.ok(!r.flags.includes("ALT_UNRESOLVED"));
  assert.equal(rpcFn.calls[0], "getMultipleAccounts");
});

test("input errors: invalid base64, garbage bytes, oversized tx", () => {
  assert.throws(() => decodeBase64Tx("not base64!!"), (e: unknown) => e instanceof SimulateTxInputError && e.code === "INVALID_BASE64");
  assert.throws(() => decodeTransaction(decodeBase64Tx(btoa("hello world, not a tx"))), (e: unknown) => e instanceof SimulateTxInputError && e.code === "INVALID_TRANSACTION");
  assert.throws(() => decodeBase64Tx(btoa("x".repeat(1300))), (e: unknown) => e instanceof SimulateTxInputError && e.code === "TX_TOO_LARGE");
});

// ---------- HTTP-level ----------
const env = {
  SOLANA_PAY_TO: "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF",
  PUBLIC_BASE_URL: "https://api.viper402.dev",
  SOLANA_RPC_URL: "https://rpc.invalid.example",
  RATE_LIMITER: { idFromName: (n: string) => n, get: () => ({ checkAndIncrement: async (limit: number) => ({ allowed: true, remaining: limit - 1 }), claim: async () => true }) },
} as never;
const ctx = { waitUntil() {}, passThroughOnException() {} } as never;
const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
  app.fetch(new Request("https://api.viper402.dev" + path, { method: "POST", headers: { "content-type": "application/json", "cf-connecting-ip": "203.0.113.9", ...headers }, body: JSON.stringify(body) }), env, ctx);

test("HTTP: invalid base64 / missing / oversized transaction => 400 (never charged)", async () => {
  const r1 = await post("/v1/simulate-tx?free=1", { transaction: "%%%not-base64%%%" });
  assert.equal(r1.status, 400);
  assert.equal(((await r1.json()) as { error: string }).error, "INVALID_BASE64");
  const r2 = await post("/v1/simulate-tx?free=1", {});
  assert.equal(r2.status, 400);
  const r3 = await post("/v1/simulate-tx?free=1", { transaction: btoa("y".repeat(1500)) });
  assert.equal(r3.status, 400);
  const r4 = await post("/v1/simulate-tx?free=1", { transaction: btoa("garbage-bytes-here") });
  assert.equal(((await r4.json()) as { error: string }).error, "INVALID_TRANSACTION");
});

test("x402: unpaid POST /v1/simulate-tx => 402 with V2 PAYMENT-REQUIRED (20000 atomic USDC, payTo, bazaar)", { skip: process.env.SKIP_NETWORK_TESTS === "1" }, async () => {
  const r = await post("/v1/simulate-tx", { transaction: buildTx(WALLET, [memoIx(WALLET, "x")]) });
  assert.equal(r.status, 402);
  const hdr = r.headers.get("PAYMENT-REQUIRED");
  assert.ok(hdr);
  const pr = JSON.parse(atob(hdr!)) as { x402Version: number; accepts: { amount: string; payTo: string }[]; extensions?: Record<string, unknown> };
  assert.equal(pr.x402Version, 2);
  assert.equal(pr.accepts[0].amount, "20000");
  assert.equal(pr.accepts[0].payTo, "3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF");
  assert.ok(pr.extensions && "bazaar" in pr.extensions);
});
