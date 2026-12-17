import { getBase58Encoder } from "@solana/kit";

const B58E = getBase58Encoder();
export interface Meta { pubkey: string; signer?: boolean; writable?: boolean }
export interface Ix { programId: string; accounts: Meta[]; data: Uint8Array }

const shortvec = (n: number) => { const out: number[] = []; let v = n; for (;;) { let b = v & 0x7f; v >>= 7; if (v) { out.push(b | 0x80); } else { out.push(b); return out; } } };
export const u32le = (n: number) => [n & 255, (n >> 8) & 255, (n >> 16) & 255, (n >>> 24) & 255];
export const u64le = (n: bigint) => Array.from({ length: 8 }, (_, i) => Number((n >> BigInt(8 * i)) & 255n));
export const key = (a: string) => Array.from(B58E.encode(a));

/** Builds an unsigned legacy (or v0 with lookups) wire transaction, base64. */
export function buildTx(feePayer: string, ixs: Ix[], opts: { v0?: boolean; lookups?: { table: string; writable: number[]; readonly: number[]; keys: string[] }[]; blockhash?: string } = {}): string {
  const metas = new Map<string, { signer: boolean; writable: boolean }>();
  const add = (k: string, s: boolean, w: boolean) => { const m = metas.get(k); metas.set(k, { signer: (m?.signer ?? false) || s, writable: (m?.writable ?? false) || w }); };
  add(feePayer, true, true);
  const altKeys = new Set((opts.lookups ?? []).flatMap((l) => l.keys));
  for (const ix of ixs) { for (const a of ix.accounts) if (!altKeys.has(a.pubkey)) add(a.pubkey, !!a.signer, !!a.writable); add(ix.programId, false, false); }
  const all = [...metas.entries()];
  const order = (s: boolean, w: boolean) => all.filter(([k, m]) => k !== feePayer && m.signer === s && m.writable === w).map(([k]) => k);
  const keys = [feePayer, ...order(true, true), ...order(true, false), ...order(false, true), ...order(false, false)];
  const numSig = 1 + order(true, true).length + order(true, false).length;
  const header = [numSig, order(true, false).length, order(false, false).length];
  const altIndex = new Map<string, number>();
  let next = keys.length;
  for (const l of opts.lookups ?? []) for (const i of l.writable) altIndex.set(l.keys[i], next++);
  for (const l of opts.lookups ?? []) for (const i of l.readonly) altIndex.set(l.keys[i], next++);
  const idx = (k: string) => { const i = keys.indexOf(k); if (i >= 0) return i; const j = altIndex.get(k); if (j === undefined) throw new Error("missing key " + k); return j; };
  const msg: number[] = [];
  if (opts.v0) msg.push(0x80);
  msg.push(...header, ...shortvec(keys.length));
  for (const k of keys) msg.push(...key(k));
  msg.push(...key(opts.blockhash ?? "11111111111111111111111111111111"));
  msg.push(...shortvec(ixs.length));
  for (const ix of ixs) {
    msg.push(idx(ix.programId), ...shortvec(ix.accounts.length), ...ix.accounts.map((a) => idx(a.pubkey)), ...shortvec(ix.data.length), ...ix.data);
  }
  if (opts.v0) {
    const ls = opts.lookups ?? [];
    msg.push(...shortvec(ls.length));
    for (const l of ls) msg.push(...key(l.table), ...shortvec(l.writable.length), ...l.writable, ...shortvec(l.readonly.length), ...l.readonly);
  }
  const wire = [...shortvec(numSig), ...new Array(64 * numSig).fill(0), ...msg];
  return btoa(String.fromCharCode(...wire));
}

export const SYSTEM = "11111111111111111111111111111111";
export const TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
export const MEMO = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr";
export const CB = "ComputeBudget111111111111111111111111111111";

export const memoIx = (signer: string, text: string): Ix => ({ programId: MEMO, accounts: [{ pubkey: signer, signer: true }], data: new TextEncoder().encode(text) });
export const cuLimitIx = (units: number): Ix => ({ programId: CB, accounts: [], data: new Uint8Array([2, ...u32le(units)]) });
export const cuPriceIx = (microLamports: bigint): Ix => ({ programId: CB, accounts: [], data: new Uint8Array([3, ...u64le(microLamports)]) });
export const transferIx = (from: string, to: string, lamports: bigint): Ix => ({ programId: SYSTEM, accounts: [{ pubkey: from, signer: true, writable: true }, { pubkey: to, writable: true }], data: new Uint8Array([...u32le(2), ...u64le(lamports)]) });
export const assignIx = (account: string, owner: string): Ix => ({ programId: SYSTEM, accounts: [{ pubkey: account, signer: true, writable: true }], data: new Uint8Array([...u32le(1), ...key(owner)]) });
/** SPL SetAuthority(AccountOwner=2 by default) -> newAuthority */
export const setAuthorityIx = (account: string, current: string, newAuth: string, authorityType = 2, program = TOKEN): Ix => ({ programId: program, accounts: [{ pubkey: account, writable: true }, { pubkey: current, signer: true }], data: new Uint8Array([6, authorityType, 1, ...key(newAuth)]) });
export const approveIx = (source: string, delegate: string, owner: string, amount: bigint): Ix => ({ programId: TOKEN, accounts: [{ pubkey: source, writable: true }, { pubkey: delegate }, { pubkey: owner, signer: true }], data: new Uint8Array([4, ...u64le(amount)]) });
export const closeIx = (account: string, dest: string, owner: string): Ix => ({ programId: TOKEN, accounts: [{ pubkey: account, writable: true }, { pubkey: dest, writable: true }, { pubkey: owner, signer: true }], data: new Uint8Array([9]) });
export const burnIx = (account: string, mint: string, owner: string, amount: bigint): Ix => ({ programId: TOKEN, accounts: [{ pubkey: account, writable: true }, { pubkey: mint, writable: true }, { pubkey: owner, signer: true }], data: new Uint8Array([8, ...u64le(amount)]) });

/** 165-byte SPL token account data, base64. */
export function tokenAccountData(mint: string, owner: string, amount: bigint, delegate?: string): string {
  const d = new Uint8Array(165);
  d.set(key(mint), 0); d.set(key(owner), 32); d.set(u64le(amount), 64);
  if (delegate) { d.set(u32le(1), 72); d.set(key(delegate), 76); }
  d[108] = 1; // initialized
  return btoa(String.fromCharCode(...d));
}
