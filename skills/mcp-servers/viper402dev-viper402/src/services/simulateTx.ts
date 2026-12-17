import { z } from "zod";
import { getBase58Decoder, isAddress } from "@solana/kit";
import type { Config } from "../config.js";
import { deadline, rpc, UpstreamError } from "./upstream.js";
import { LP_PROGRAMS, PROTOCOL_PROGRAMS } from "./holderRisk.js";

/**
 * POST /v1/simulate-tx: fail-closed pre-sign firewall for an unsigned / partially-signed Solana transaction.
 *   1) Deterministic wire decode (legacy + v0), Address Lookup Tables resolved via one getMultipleAccounts.
 *   2) Static inspection of every top-level instruction for drainer / takeover patterns.
 *   3) Mainnet simulateTransaction (sigVerify off, blockhash replaced) + pre-state getMultipleAccounts in parallel,
 *      giving exact SOL / token deltas for the signer and post-state owner / delegate / close-authority changes.
 * Any simulation error => SIMULATION_FAILED => BLOCK.
 */

export const MAX_TX_BYTES = 1232; // Solana packet data limit
const B58 = getBase58Decoder();

export const SYSTEM_PROGRAM = "11111111111111111111111111111111";
export const TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
export const TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb";
export const COMPUTE_BUDGET_PROGRAM = "ComputeBudget111111111111111111111111111111";
export const MEMO_PROGRAM = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr";
export const MEMO_V1_PROGRAM = "Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo";
const ALT_PROGRAM = "AddressLookupTab1e1111111111111111111111111";
const UPGRADEABLE_LOADER = "BPFLoaderUpgradeab1e11111111111111111111111";
const STAKE_PROGRAM = "Stake11111111111111111111111111111111111111";
const NEUTRAL_PROGRAMS = new Set([COMPUTE_BUDGET_PROGRAM, MEMO_PROGRAM, MEMO_V1_PROGRAM]);

/** Known Solana programs (labels). Anything else invoked => UNKNOWN_PROGRAM_INVOKED. */
export const KNOWN_PROGRAMS: Record<string, string> = {
  [SYSTEM_PROGRAM]: "System Program",
  [COMPUTE_BUDGET_PROGRAM]: "Compute Budget",
  [TOKEN_PROGRAM]: "SPL Token",
  [TOKEN_2022_PROGRAM]: "Token-2022",
  ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL: "Associated Token Account",
  [MEMO_PROGRAM]: "Memo",
  [MEMO_V1_PROGRAM]: "Memo v1",
  [ALT_PROGRAM]: "Address Lookup Table",
  [STAKE_PROGRAM]: "Stake Program",
  Vote111111111111111111111111111111111111111: "Vote Program",
  [UPGRADEABLE_LOADER]: "BPF Upgradeable Loader",
  metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s: "Metaplex Token Metadata",
  T1pyyaTNZsKv2WcRAB8oVnk93mLJw2XzjtVYqCsaHqt: "Jito Tip Payment",
  "4R3gSG8BpU4t19KYj8CfnbtRpnT8gtk4dvTHxVRwc2r7": "Jito Tip Distribution",
  JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcGuJB: "Jupiter Aggregator v4",
  jupoNjAxXgZ4rjzxzPMP4oxduvQsQtZzyknqvzYNrNu: "Jupiter Limit Order v2",
  "SSwpkEEcbUqx4vtoEByFjSkhKdCT862DNVb52nZg1UZ": "Saber Stable Swap",
  "Dooar9JkhdZ7J3LHN3A7YCuoGRUggXhQaG4kijfLGU2j": "Stepn DOOAR",
  "obriQD1zbpyLz95G5n7nJe6a4DPjpFwa5XYPoNm113y": "Obric v2",
  "SoLFiHG9TfgtdUXUjWAxi3LtvYuFyDLVhBWxdMZxyCe": "SolFi",
  "ZERor4xhbUycZ6gb9ntrhqscUcZmAbQDjEAtCf4hbZY": "ZeroFi",
  "boop8hVGQGqehUK2iVEMEnMrL5RbjywRzHKBmBE7ry4": "Boop.fun",
  "FLASH6Lo6h3iasJKWDs2F8TkW2UKf3s15C8PMGuVfgBn": "Flash Trade",
  ...LP_PROGRAMS,
  ...PROTOCOL_PROGRAMS,
  JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4: "Jupiter Aggregator v6",
};

const base58Addr = (label: string) => z.string().trim().refine((a) => isAddress(a), label + " must be a valid base58 Solana address (32 bytes)");

export const SimulateTxRequest = z.object({
  transaction: z
    .string({ error: "transaction is required (base64-encoded unsigned or partially-signed Solana transaction)" })
    .trim()
    .min(4, "transaction is too short")
    .max(4096, "transaction exceeds the 1232-byte Solana packet limit"),
  signer: base58Addr("signer").optional(),
  expectedProgramIds: z.array(base58Addr("expectedProgramIds[]")).max(64).optional(),
  maxSolOut: z.number().finite().positive("maxSolOut must be a positive number of SOL").max(1e9).optional(),
});
export type SimulateTxInput = z.input<typeof SimulateTxRequest>;

export class SimulateTxInputError extends Error {
  constructor(public readonly code: string, message: string) { super(message); }
}

export type Verdict = "SAFE" | "CAUTION" | "BLOCK";

// ---------------------------------------------------------------- wire decoding
export interface DecodedIx { programIdIndex: number; accounts: number[]; data: Uint8Array }
export interface DecodedLookup { table: string; writable: number[]; readonly: number[] }
export interface DecodedTx {
  version: "legacy" | 0;
  numSignatures: number;
  header: { numRequiredSignatures: number; numReadonlySigned: number; numReadonlyUnsigned: number };
  staticKeys: string[];
  recentBlockhash: string;
  instructions: DecodedIx[];
  lookups: DecodedLookup[];
}

export function decodeBase64Tx(input: string): Uint8Array {
  const s = input.replace(/\s+/g, "").replace(/-/g, "+").replace(/_/g, "/");
  if (!/^[A-Za-z0-9+/]+={0,2}$/.test(s) || s.replace(/=+$/, "").length % 4 === 1) {
    throw new SimulateTxInputError("INVALID_BASE64", "transaction must be base64-encoded (standard or URL-safe)");
  }
  let bin: string;
  try { bin = atob(s + "=".repeat((4 - (s.length % 4)) % 4)); } catch { throw new SimulateTxInputError("INVALID_BASE64", "transaction must be base64-encoded (standard or URL-safe)"); }
  if (bin.length > MAX_TX_BYTES) throw new SimulateTxInputError("TX_TOO_LARGE", "transaction is " + bin.length + " bytes; the Solana limit is " + MAX_TX_BYTES);
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}

class Reader {
  o = 0;
  constructor(private readonly b: Uint8Array) {}
  u8(): number { if (this.o >= this.b.length) throw new Error("unexpected end of transaction"); return this.b[this.o++]; }
  bytes(n: number): Uint8Array { if (this.o + n > this.b.length) throw new Error("unexpected end of transaction"); const s = this.b.subarray(this.o, this.o + n); this.o += n; return s; }
  shortvec(): number {
    let v = 0;
    for (let i = 0; i < 3; i++) { const x = this.u8(); v |= (x & 0x7f) << (7 * i); if (!(x & 0x80)) return v; }
    throw new Error("invalid compact-u16 length");
  }
  key(): string { return B58.decode(this.bytes(32)); }
  get done() { return this.o === this.b.length; }
}

export function decodeTransaction(bytes: Uint8Array): DecodedTx {
  try {
    const r = new Reader(bytes);
    const numSignatures = r.shortvec();
    if (numSignatures < 1 || numSignatures > 19) throw new Error("invalid signature count " + numSignatures);
    r.bytes(64 * numSignatures);
    const first = r.u8();
    let version: "legacy" | 0 = "legacy";
    let numRequiredSignatures = first;
    if (first & 0x80) {
      const v = first & 0x7f;
      if (v !== 0) throw new Error("unsupported transaction version " + v);
      version = 0;
      numRequiredSignatures = r.u8();
    }
    const header = { numRequiredSignatures, numReadonlySigned: r.u8(), numReadonlyUnsigned: r.u8() };
    const nKeys = r.shortvec();
    if (nKeys < 1) throw new Error("no account keys");
    const staticKeys = Array.from({ length: nKeys }, () => r.key());
    if (header.numRequiredSignatures < 1 || header.numRequiredSignatures > nKeys) throw new Error("invalid message header");
    if (header.numReadonlySigned >= header.numRequiredSignatures) throw new Error("fee payer must be writable");
    if (header.numReadonlyUnsigned > nKeys - header.numRequiredSignatures) throw new Error("invalid message header");
    if (numSignatures !== header.numRequiredSignatures) throw new Error("signature count " + numSignatures + " does not match required signers " + header.numRequiredSignatures);
    const recentBlockhash = r.key();
    const nIx = r.shortvec();
    const instructions: DecodedIx[] = [];
    for (let i = 0; i < nIx; i++) {
      const programIdIndex = r.u8();
      const na = r.shortvec();
      const accounts = Array.from({ length: na }, () => r.u8());
      const data = r.bytes(r.shortvec()).slice();
      instructions.push({ programIdIndex, accounts, data });
    }
    const lookups: DecodedLookup[] = [];
    if (version === 0) {
      const nl = r.shortvec();
      for (let i = 0; i < nl; i++) {
        const table = r.key();
        const writable = Array.from({ length: r.shortvec() }, () => r.u8());
        const readonly = Array.from({ length: r.shortvec() }, () => r.u8());
        lookups.push({ table, writable, readonly });
      }
    }
    if (!r.done) throw new Error("trailing bytes after message");
    const total = nKeys + lookups.reduce((s, l) => s + l.writable.length + l.readonly.length, 0);
    for (const ix of instructions) {
      if (ix.programIdIndex === 0 || ix.programIdIndex >= nKeys) throw new Error("invalid program id index " + ix.programIdIndex);
      for (const a of ix.accounts) if (a >= total) throw new Error("account index " + a + " out of range");
    }
    return { version, numSignatures, header, staticKeys, recentBlockhash, instructions, lookups };
  } catch (e) {
    if (e instanceof SimulateTxInputError) throw e;
    throw new SimulateTxInputError("INVALID_TRANSACTION", "could not decode Solana transaction: " + (e as Error).message);
  }
}

// ---------------------------------------------------------------- ALT resolution
type RawAcc = null | { lamports: number; owner: string; data: [string, string] | string; executable?: boolean };
const b64bytes = (d: [string, string] | string | undefined): Uint8Array => {
  const s = Array.isArray(d) ? d[0] : d ?? "";
  try { return Uint8Array.from(atob(s), (c) => c.charCodeAt(0)); } catch { return new Uint8Array(); }
};

/** Parses an Address Lookup Table account (56-byte meta header + 32-byte addresses). */
export function parseLookupTable(acc: RawAcc): string[] | null {
  if (!acc || acc.owner !== ALT_PROGRAM) return null;
  const d = b64bytes(acc.data);
  if (d.length < 56 || (d.length - 56) % 32 !== 0) return null;
  const out: string[] = [];
  for (let o = 56; o < d.length; o += 32) out.push(B58.decode(d.subarray(o, o + 32)));
  return out;
}

export interface ResolvedKeys { keys: string[]; writable: boolean[]; unresolvedTables: string[] }

export function resolveKeys(tx: DecodedTx, tables: Map<string, string[] | null>): ResolvedKeys {
  const n = tx.staticKeys.length;
  const { numRequiredSignatures: s, numReadonlySigned: rs, numReadonlyUnsigned: ru } = tx.header;
  const keys = [...tx.staticKeys];
  const writable = tx.staticKeys.map((_, i) => (i < s ? i < s - rs : i < n - ru));
  const unresolved = new Set<string>();
  const pick = (l: DecodedLookup, idx: number) => {
    const t = tables.get(l.table);
    if (!t || idx >= t.length) { unresolved.add(l.table); return "unresolved:" + l.table.slice(0, 8) + ":" + idx; }
    return t[idx];
  };
  for (const l of tx.lookups) for (const i of l.writable) { keys.push(pick(l, i)); writable.push(true); }
  for (const l of tx.lookups) for (const i of l.readonly) { keys.push(pick(l, i)); writable.push(false); }
  return { keys, writable, unresolvedTables: [...unresolved] };
}

// ---------------------------------------------------------------- static inspection
export type Severity = "info" | "medium" | "high" | "critical";
export interface DangerousIx { index: number; programId: string; program: string; type: string; flag: string; severity: Severity; details: Record<string, unknown> }
export interface SolTransfer { index: number; type: string; from: string; to: string; lamports: string; sol: number }
export interface StaticFindings {
  programIds: { programId: string; label: string | null; known: boolean }[];
  dangerous: DangerousIx[];
  solTransfers: SolTransfer[];
  staticSolOutLamports: bigint;
  flags: Set<string>;
  hard: Set<string>;
  tokenAccounts: Set<string>;
}

const u32 = (d: Uint8Array, o = 0) => (d.length >= o + 4 ? (d[o] | (d[o + 1] << 8) | (d[o + 2] << 16) | (d[o + 3] << 24)) >>> 0 : -1);
const u64 = (d: Uint8Array, o: number): bigint | null => {
  if (d.length < o + 8) return null;
  let v = 0n;
  for (let i = 7; i >= 0; i--) v = (v << 8n) | BigInt(d[o + i]);
  return v;
};
const lamportsToSol = (l: bigint) => Number(l) / 1e9;
const AUTHORITY_TYPES = ["MintTokens", "FreezeAccount", "AccountOwner", "CloseAccount", "TransferFeeConfig", "WithheldWithdraw", "CloseMint", "InterestRate", "PermanentDelegate", "ConfidentialTransferMint", "TransferHookProgramId", "ConfidentialTransferFeeConfig", "MetadataPointer", "GroupPointer", "GroupMemberPointer", "ScaledUiAmount", "Pause"];
const HUGE_DELEGATION = 1n << 62n; // effectively unlimited approvals (u64::MAX style)

export function inspectInstructions(tx: DecodedTx, rk: ResolvedKeys, signer: string, expectedProgramIds?: string[]): StaticFindings {
  const f: StaticFindings = { programIds: [], dangerous: [], solTransfers: [], staticSolOutLamports: 0n, flags: new Set(), hard: new Set(), tokenAccounts: new Set() };
  const seen = new Set<string>();
  const expected = expectedProgramIds ? new Set(expectedProgramIds) : null;
  const unexpected: string[] = [];
  const unknown: string[] = [];
  const danger = (d: DangerousIx, hard: boolean) => { f.dangerous.push(d); f.flags.add(d.flag); if (hard) f.hard.add(d.flag); };

  tx.instructions.forEach((ix, index) => {
    const pid = rk.keys[ix.programIdIndex];
    const label = KNOWN_PROGRAMS[pid] ?? null;
    if (!seen.has(pid)) {
      seen.add(pid);
      f.programIds.push({ programId: pid, label, known: label !== null });
      if (!label) unknown.push(pid);
      if (expected && !NEUTRAL_PROGRAMS.has(pid) && !expected.has(pid)) unexpected.push(pid);
    }
    const acct = (i: number) => (ix.accounts[i] !== undefined ? rk.keys[ix.accounts[i]] : "");
    const d = ix.data;
    const program = label ?? "Unknown program";

    if (pid === SYSTEM_PROGRAM) {
      const op = u32(d);
      if (op === 1 || op === 10) {
        const ownerOff = op === 1 ? 4 : -1;
        const newOwner = ownerOff >= 0 && d.length >= 36 ? B58.decode(d.subarray(4, 36)) : null;
        danger({ index, programId: pid, program, type: op === 1 ? "Assign" : "AssignWithSeed", flag: "SYSTEM_ASSIGN_OWNER", severity: "critical",
          details: { account: acct(0), newOwnerProgram: newOwner, accountIsSigner: acct(0) === signer, note: "Reassigns account ownership to another program: a full wallet takeover pattern." } }, true);
      } else if (op === 2 || op === 11 || op === 0) {
        const lamports = u64(d, 4) ?? 0n;
        const from = acct(0);
        const to = op === 11 ? acct(2) : acct(1);
        const type = op === 2 ? "Transfer" : op === 11 ? "TransferWithSeed" : "CreateAccount";
        const fromSigner = from === signer || (op === 11 && acct(1) === signer);
        f.solTransfers.push({ index, type, from, to, lamports: lamports.toString(), sol: lamportsToSol(lamports) });
        if (fromSigner && to !== signer) f.staticSolOutLamports += lamports;
      } else if (op === 7) {
        danger({ index, programId: pid, program, type: "AuthorizeNonceAccount", flag: "SYSTEM_NONCE_AUTHORIZE", severity: "high",
          details: { nonceAccount: acct(0), newAuthority: d.length >= 36 ? B58.decode(d.subarray(4, 36)) : null } }, false);
      }
      return;
    }

    if (pid === TOKEN_PROGRAM || pid === TOKEN_2022_PROGRAM) {
      const op = d.length ? d[0] : -1;
      if (op === 6) {
        const at = d[1];
        const hasNew = d[2] === 1 && d.length >= 35;
        const authorityType = AUTHORITY_TYPES[at] ?? "Unknown(" + at + ")";
        f.tokenAccounts.add(acct(0));
        danger({ index, programId: pid, program, type: "SetAuthority", flag: "SPL_SET_AUTHORITY", severity: "critical",
          details: { account: acct(0), currentAuthority: acct(1), authorityType, newAuthority: hasNew ? B58.decode(d.subarray(3, 35)) : null,
            note: at === 2 || at === 3 ? "Hands token-account ownership / close rights to another key: takeover pattern." : "Changes a token authority." } }, true);
      } else if (op === 4 || op === 13) {
        const amount = u64(d, 1) ?? 0n;
        const source = acct(0);
        const delegate = op === 4 ? acct(1) : acct(2);
        const owner = op === 4 ? acct(2) : acct(3);
        f.tokenAccounts.add(source);
        const knownDelegate = KNOWN_PROGRAMS[delegate] ?? null;
        const huge = amount >= HUGE_DELEGATION;
        const block = !knownDelegate || huge;
        danger({ index, programId: pid, program, type: op === 4 ? "Approve" : "ApproveChecked", flag: "SPL_DELEGATE_APPROVAL", severity: block ? "critical" : "high",
          details: { source, delegate, delegateLabel: knownDelegate, owner, amount: amount.toString(), unlimited: huge,
            note: "Lets the delegate move tokens out of this account without another signature." } }, block);
      } else if (op === 9) {
        const account = acct(0); const destination = acct(1); const owner = acct(2);
        f.tokenAccounts.add(account);
        if (destination !== signer) {
          const block = owner === signer;
          danger({ index, programId: pid, program, type: "CloseAccount", flag: "SPL_CLOSE_ACCOUNT_FOREIGN_DEST", severity: block ? "critical" : "medium",
            details: { account, destination, owner, note: "Rent (and any wrapped SOL) goes to a destination other than the signer." } }, block);
        }
      } else if (op === 8 || op === 15) {
        f.tokenAccounts.add(acct(0));
        danger({ index, programId: pid, program, type: op === 8 ? "Burn" : "BurnChecked", flag: "SPL_BURN", severity: "medium",
          details: { account: acct(0), mint: acct(1), owner: acct(2), amount: (u64(d, 1) ?? 0n).toString() } }, false);
      } else if (op === 3 || op === 12) {
        f.tokenAccounts.add(acct(0));
        f.tokenAccounts.add(op === 3 ? acct(1) : acct(2));
      }
      return;
    }

    if (pid === UPGRADEABLE_LOADER) {
      const op = u32(d);
      if (op === 4 || op === 7) danger({ index, programId: pid, program, type: op === 4 ? "SetAuthority" : "SetAuthorityChecked", flag: "PROGRAM_UPGRADE_AUTHORITY_CHANGE", severity: "critical", details: { account: acct(0), currentAuthority: acct(1), newAuthority: acct(2) || null } }, true);
      return;
    }
    if (pid === STAKE_PROGRAM) {
      const op = u32(d);
      if (op === 1 || op === 8 || op === 10 || op === 11) danger({ index, programId: pid, program, type: "Authorize", flag: "STAKE_AUTHORIZE", severity: "high", details: { stakeAccount: acct(0) } }, false);
    }
  });

  if (unknown.length) f.flags.add("UNKNOWN_PROGRAM_INVOKED");
  if (unexpected.length) { f.flags.add("UNEXPECTED_PROGRAM"); f.hard.add("UNEXPECTED_PROGRAM"); }
  if (rk.unresolvedTables.length) f.flags.add("ALT_UNRESOLVED");
  if (!rk.keys.includes(signer)) f.flags.add("SIGNER_NOT_IN_TX");
  return f;
}

// ---------------------------------------------------------------- simulation-side token parsing
export interface TokenAcct { mint: string; owner: string; amount: bigint; delegate: string | null; delegatedAmount: bigint; closeAuthority: string | null }
export function parseTokenAccount(acc: RawAcc): TokenAcct | null {
  if (!acc || (acc.owner !== TOKEN_PROGRAM && acc.owner !== TOKEN_2022_PROGRAM)) return null;
  const d = b64bytes(acc.data);
  if (d.length < 165) return null;
  if (d.length > 165 && d[165] !== 2) return null; // Token-2022 mint with extensions, not an account
  if (acc.owner === TOKEN_PROGRAM && d.length !== 165) return null;
  const opt = (o: number) => (u32(d, o) === 1 ? B58.decode(d.subarray(o + 4, o + 36)) : null);
  return { mint: B58.decode(d.subarray(0, 32)), owner: B58.decode(d.subarray(32, 64)), amount: u64(d, 64) ?? 0n, delegate: opt(72), delegatedAmount: u64(d, 121) ?? 0n, closeAuthority: opt(129) };
}

export interface TokenDelta { tokenAccount: string; mint: string; owner: string; preAmount: string; postAmount: string; delta: string }
export interface SimulationOut { ok: boolean; err: unknown; unitsConsumed: number | null; solDeltaLamports: string | null; solDelta: number | null; tokenDeltas: TokenDelta[]; logsPreview: string[] }

export function logsPreview(logs: string[] | null | undefined): string[] {
  const l = (logs ?? []).map((s) => (s.length > 200 ? s.slice(0, 197) + "..." : s));
  if (l.length <= 12) return l;
  return [...l.slice(0, 6), "... (" + (l.length - 11) + " more lines) ...", ...l.slice(-5)];
}

// ---------------------------------------------------------------- scoring
export const FLAG_WEIGHTS: Record<string, number> = {
  SYSTEM_ASSIGN_OWNER: 100, SIGNER_OWNER_CHANGED: 100, TOKEN_ACCOUNT_OWNER_CHANGED: 100, SPL_SET_AUTHORITY: 95, PROGRAM_UPGRADE_AUTHORITY_CHANGE: 95,
  TOKEN_CLOSE_AUTHORITY_CHANGED: 90, SOL_BALANCE_DRAIN: 90, SIMULATION_FAILED: 85, EXCEEDS_MAX_SOL_OUT: 85, UNEXPECTED_PROGRAM: 75,
  SPL_DELEGATE_APPROVAL: 60, SYSTEM_NONCE_AUTHORIZE: 50, TOKEN_DELEGATE_SET: 40, SPL_CLOSE_ACCOUNT_FOREIGN_DEST: 40, STAKE_AUTHORIZE: 40,
  SOL_OUTFLOW_OVER_50PCT_BALANCE: 35, TOKEN_BALANCE_DRAINED: 30, ALT_UNRESOLVED: 30, SPL_BURN: 25, UNKNOWN_PROGRAM_INVOKED: 20,
  SIGNER_NOT_IN_TX: 15, SIGNER_TOKEN_ACCOUNT_CLOSED: 10, TOKEN_OUTFLOW: 5, SIGNER_NOT_FEE_PAYER: 0, SIMULATION_SKIPPED: 0,
};

export function score(flags: Set<string>, hard: Set<string>): { verdict: Verdict; riskScore: number } {
  let s = 0;
  for (const fl of flags) s += FLAG_WEIGHTS[fl] ?? 10;
  let riskScore = Math.min(100, s);
  const verdict: Verdict = hard.size > 0 || riskScore >= 70 ? "BLOCK" : riskScore >= 25 ? "CAUTION" : "SAFE";
  if (verdict === "BLOCK") riskScore = Math.max(riskScore, 85);
  return { verdict, riskScore };
}

// ---------------------------------------------------------------- orchestration
export type RpcFn = <T>(method: string, params: unknown, signal: AbortSignal) => Promise<T>;

export interface SimulateTxResult {
  verdict: Verdict;
  riskScore: number;
  flags: string[];
  txVersion: "legacy" | 0;
  feePayer: string;
  signer: string;
  programIds: { programId: string; label: string | null; known: boolean }[];
  instructionCount: number;
  altCount: number;
  dangerousInstructions: DangerousIx[];
  solTransfers: SolTransfer[];
  simulation: SimulationOut;
  latencyMs: number;
}

type SimValue = { err: unknown; logs: string[] | null; unitsConsumed?: number; accounts?: RawAcc[] | null };

/** JSON-RPC errors from simulateTransaction about the transaction itself (not transport) are simulation failures. */
function isTxRejection(e: unknown): boolean {
  return e instanceof UpstreamError && e.source === "rpc:simulateTransaction" && typeof e.status === "number" && e.status < 0;
}

export async function runSimulateTx(cfg: Config, input: SimulateTxInput, rpcFn?: RpcFn): Promise<SimulateTxResult> {
  const started = performance.now();
  const req = SimulateTxRequest.parse(input);
  const call: RpcFn = rpcFn ?? (<T>(m: string, p: unknown, s: AbortSignal) => rpc<T>(cfg, m, p, s));
  const bytes = decodeBase64Tx(req.transaction);
  const tx = decodeTransaction(bytes);
  const txB64 = btoa(String.fromCharCode(...bytes));
  const signal = deadline(Math.max(cfg.preflightBudgetMs * 5, 5000));

  // ALTs (v0 only)
  const tables = new Map<string, string[] | null>();
  const altKeys = [...new Set(tx.lookups.map((l) => l.table))];
  if (altKeys.length) {
    const res = await call<{ value: RawAcc[] }>("getMultipleAccounts", [altKeys, { encoding: "base64", commitment: "confirmed" }], signal);
    altKeys.forEach((k, i) => tables.set(k, parseLookupTable(res.value?.[i] ?? null)));
  }
  const rk = resolveKeys(tx, tables);
  const feePayer = tx.staticKeys[0];
  const signer = req.signer ?? feePayer;
  const st = inspectInstructions(tx, rk, signer, req.expectedProgramIds);
  const flags = st.flags;
  const hard = st.hard;
  if (signer !== feePayer) flags.add("SIGNER_NOT_FEE_PAYER");

  // Accounts to diff: signer first, then token accounts touched by token instructions, then other writable non-program keys.
  const programs = new Set(tx.instructions.map((ix) => rk.keys[ix.programIdIndex]));
  const real = (k: string) => k && !k.startsWith("unresolved:") && !programs.has(k);
  const watch = [...new Set([signer, ...[...st.tokenAccounts].filter(real), ...rk.keys.filter((k, i) => rk.writable[i] && real(k))])].slice(0, 32);

  const [pre, simRes] = await Promise.all([
    call<{ value: RawAcc[] }>("getMultipleAccounts", [watch, { encoding: "base64", commitment: "confirmed" }], signal),
    call<{ value: SimValue }>("simulateTransaction", [txB64, { encoding: "base64", sigVerify: false, replaceRecentBlockhash: true, commitment: "confirmed", accounts: { encoding: "base64", addresses: watch } }], signal)
      .catch((e: unknown) => {
        if (isTxRejection(e)) return { value: { err: { rpcError: (e as Error).message.replace(/^rpc:simulateTransaction: /, "").slice(0, 300) }, logs: [], accounts: null } as SimValue };
        throw e;
      }),
  ]);
  const sim = simRes.value;
  const ok = sim.err === null || sim.err === undefined;
  const preAccs = pre.value ?? [];
  const postAccs = sim.accounts ?? [];
  const simulation: SimulationOut = { ok, err: ok ? null : sim.err, unitsConsumed: sim.unitsConsumed ?? null, solDeltaLamports: null, solDelta: null, tokenDeltas: [], logsPreview: logsPreview(sim.logs) };

  if (!ok) { flags.add("SIMULATION_FAILED"); hard.add("SIMULATION_FAILED"); }
  let solOutLamports = st.staticSolOutLamports;
  if (ok && postAccs.length === watch.length) {
    const preS = preAccs[0];
    const postS = postAccs[0];
    const preL = BigInt(preS?.lamports ?? 0);
    const postL = BigInt(postS?.lamports ?? 0);
    const delta = postL - preL;
    simulation.solDeltaLamports = delta.toString();
    simulation.solDelta = lamportsToSol(delta);
    solOutLamports = delta < 0n ? -delta : 0n;
    if (preS && postS && preS.owner !== postS.owner) { flags.add("SIGNER_OWNER_CHANGED"); hard.add("SIGNER_OWNER_CHANGED"); }
    if (preL >= 10_000_000n && solOutLamports * 100n >= preL * 95n) { flags.add("SOL_BALANCE_DRAIN"); hard.add("SOL_BALANCE_DRAIN"); }
    else if (preL >= 10_000_000n && solOutLamports * 2n >= preL) flags.add("SOL_OUTFLOW_OVER_50PCT_BALANCE");

    watch.forEach((addr, i) => {
      const a = parseTokenAccount(preAccs[i] ?? null);
      const b = parseTokenAccount(postAccs[i] ?? null);
      const owner = a?.owner ?? b?.owner;
      if (!owner || owner !== signer) return;
      const preAmt = a?.amount ?? 0n;
      const postAmt = b?.amount ?? 0n;
      if (a && b && b.owner !== a.owner) { flags.add("TOKEN_ACCOUNT_OWNER_CHANGED"); hard.add("TOKEN_ACCOUNT_OWNER_CHANGED"); }
      if (a && b && b.closeAuthority !== a.closeAuthority && b.closeAuthority !== signer && b.closeAuthority !== null) { flags.add("TOKEN_CLOSE_AUTHORITY_CHANGED"); hard.add("TOKEN_CLOSE_AUTHORITY_CHANGED"); }
      if (b && b.delegate && b.delegate !== a?.delegate) flags.add("TOKEN_DELEGATE_SET");
      if (a && !postAccs[i]) flags.add("SIGNER_TOKEN_ACCOUNT_CLOSED");
      const d = postAmt - preAmt;
      if (d < 0n) { flags.add("TOKEN_OUTFLOW"); if (postAmt === 0n && b) flags.add("TOKEN_BALANCE_DRAINED"); }
      if (d !== 0n || a || b) simulation.tokenDeltas.push({ tokenAccount: addr, mint: (a ?? b)!.mint, owner, preAmount: preAmt.toString(), postAmount: postAmt.toString(), delta: d.toString() });
    });
  }
  if (req.maxSolOut !== undefined && solOutLamports > BigInt(Math.floor(req.maxSolOut * 1e9))) { flags.add("EXCEEDS_MAX_SOL_OUT"); hard.add("EXCEEDS_MAX_SOL_OUT"); }

  const { verdict, riskScore } = score(flags, hard);
  return {
    verdict, riskScore,
    flags: [...flags].sort((x, y) => (FLAG_WEIGHTS[y] ?? 10) - (FLAG_WEIGHTS[x] ?? 10)),
    txVersion: tx.version, feePayer, signer,
    programIds: st.programIds,
    instructionCount: tx.instructions.length,
    altCount: tx.lookups.length,
    dangerousInstructions: st.dangerous,
    solTransfers: st.solTransfers,
    simulation,
    latencyMs: Math.round(performance.now() - started),
  };
}
