/**
 * x402 facilitator selection: PayAI (default) and optional Coinbase CDP Facilitator.
 *
 * - FACILITATOR_PROVIDER unset and no CDP keys      -> "payai" (unchanged default behavior)
 * - FACILITATOR_PROVIDER unset and both CDP keys set -> "dual": CDP first, PayAI as failover
 * - FACILITATOR_PROVIDER=payai|cdp|dual               -> explicit; cdp/dual without keys fall back to payai
 *
 * x402ResourceServer accepts several facilitator clients; for each (x402Version, network, scheme) the first
 * client whose /supported lists it handles verify + settle, and later clients only cover kinds the earlier ones
 * don't (or all kinds, if an earlier one's /supported fails at init). So "dual" settles Solana USDC through CDP
 * (which lets Coinbase's x402 Bazaar / Agentic Market index the routes) and falls back to PayAI if CDP is down.
 *
 * CDP auth mirrors @coinbase/cdp-sdk createCdpFacilitatorClient (per-request JWT bound to
 * "METHOD host/path", 120s expiry) but uses WebCrypto only, so there is no extra dependency in the Worker bundle.
 * Supports Ed25519 API key secrets (base64, 64 bytes; CDP default) and ECDSA P-256 secrets (PEM, ES256).
 */
import { HTTPFacilitatorClient, type FacilitatorClient } from "@x402/core/server";

export const CDP_FACILITATOR_URL = "https://api.cdp.coinbase.com/platform/v2/x402";
export const PAYAI_FACILITATOR_URL = "https://facilitator.payai.network";
export type FacilitatorProvider = "payai" | "cdp" | "dual";

export interface FacilitatorSettings {
  provider: FacilitatorProvider;
  payaiUrl: string;
  cdpUrl: string;
  cdpApiKeyId?: string;
  cdpApiKeySecret?: string;
}

export function resolveProvider(raw: string | undefined, hasCdpKeys: boolean): FacilitatorProvider {
  const v = (raw ?? "").trim().toLowerCase();
  if (v === "payai") return "payai";
  if (v === "cdp" || v === "dual") {
    if (hasCdpKeys) return v;
    console.warn("[facilitator] FACILITATOR_PROVIDER=" + v + " but CDP_API_KEY_ID / CDP_API_KEY_SECRET are not set; using PayAI");
    return "payai";
  }
  if (v) console.warn("[facilitator] unknown FACILITATOR_PROVIDER; expected payai|cdp|dual");
  return hasCdpKeys ? "dual" : "payai";
}

/** Facilitator URLs in precedence order (public info, safe to show in discovery / health). */
export function facilitatorUrls(s: FacilitatorSettings): string[] {
  if (s.provider === "cdp") return [s.cdpUrl];
  if (s.provider === "dual") return [s.cdpUrl, s.payaiUrl];
  return [s.payaiUrl];
}

export function buildFacilitatorClients(s: FacilitatorSettings): FacilitatorClient[] {
  const payai = () => new HTTPFacilitatorClient({ url: s.payaiUrl });
  if (s.provider === "payai" || !s.cdpApiKeyId || !s.cdpApiKeySecret) return [payai()];
  const cdp = createCdpFacilitatorClient(s.cdpApiKeyId, s.cdpApiKeySecret, s.cdpUrl);
  return s.provider === "cdp" ? [cdp] : [cdp, payai()];
}

export function createCdpFacilitatorClient(apiKeyId: string, apiKeySecret: string, baseUrl = CDP_FACILITATOR_URL): HTTPFacilitatorClient {
  const u = new URL(baseUrl);
  const host = u.host;
  const base = u.pathname.replace(/\/$/, "");
  const keyPromise = importCdpKey(apiKeySecret);
  keyPromise.catch(() => { /* surfaced on first use */ });
  const headersFor = async (method: "GET" | "POST", path: string) => {
    const jwt = await signCdpJwt(await keyPromise, apiKeyId, method + " " + host + path);
    return { Authorization: "Bearer " + jwt, "Correlation-Context": "sdkLanguage=typescript,source=viper402" };
  };
  return new HTTPFacilitatorClient({
    url: baseUrl,
    createAuthHeaders: async () => {
      const [verify, settle, supported] = await Promise.all([
        headersFor("POST", base + "/verify"),
        headersFor("POST", base + "/settle"),
        headersFor("GET", base + "/supported"),
      ]);
      return { verify, settle, supported };
    },
  });
}

// ---------- CDP JWT (WebCrypto) ----------
type CdpKey = { alg: "EdDSA"; key: CryptoKey } | { alg: "ES256"; key: CryptoKey };

const enc = new TextEncoder();
function b64urlBytes(bytes: Uint8Array): string {
  let s = "";
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
const b64urlJson = (o: unknown) => b64urlBytes(enc.encode(JSON.stringify(o)));
function b64ToBytes(b64: string): Uint8Array {
  const bin = atob(b64.replace(/\s+/g, ""));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}
function derLen(n: number): number[] {
  if (n < 0x80) return [n];
  const out: number[] = [];
  while (n > 0) { out.unshift(n & 0xff); n >>= 8; }
  return [0x80 | out.length, ...out];
}
function derSeq(tag: number, body: number[]): number[] { return [tag, ...derLen(body.length), ...body]; }
/** Wrap a SEC1 "EC PRIVATE KEY" (P-256) DER into PKCS#8 so WebCrypto can import it. */
function sec1ToPkcs8(sec1: Uint8Array): Uint8Array {
  const algId = [0x30, 0x13, 0x06, 0x07, 0x2a, 0x86, 0x48, 0xce, 0x3d, 0x02, 0x01, 0x06, 0x08, 0x2a, 0x86, 0x48, 0xce, 0x3d, 0x03, 0x01, 0x07];
  return new Uint8Array(derSeq(0x30, [0x02, 0x01, 0x00, ...algId, ...derSeq(0x04, Array.from(sec1))]));
}

async function importCdpKey(secretRaw: string): Promise<CdpKey> {
  const secret = secretRaw.trim().replace(/\\n/g, "\n");
  const pem = /-----BEGIN ([A-Z ]+)-----([\s\S]+?)-----END \1-----/.exec(secret);
  if (pem) {
    const der = b64ToBytes(pem[2]);
    const pkcs8 = pem[1] === "EC PRIVATE KEY" ? sec1ToPkcs8(der) : der;
    const key = await crypto.subtle.importKey("pkcs8", pkcs8, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
    return { alg: "ES256", key };
  }
  let raw: Uint8Array;
  try { raw = b64ToBytes(secret); } catch { throw new Error("CDP_API_KEY_SECRET must be a base64 Ed25519 key or a PEM EC key"); }
  if (raw.length !== 64) throw new Error("CDP_API_KEY_SECRET must be a base64 Ed25519 key (64 bytes) or a PEM EC key");
  const jwk = { kty: "OKP", crv: "Ed25519", d: b64urlBytes(raw.subarray(0, 32)), x: b64urlBytes(raw.subarray(32)) };
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "Ed25519" }, false, ["sign"]);
  return { alg: "EdDSA", key };
}

async function signCdpJwt(k: CdpKey, apiKeyId: string, uri: string): Promise<string> {
  const now = Math.floor(Date.now() / 1000);
  const nonce = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
  const header = { alg: k.alg, kid: apiKeyId, typ: "JWT", nonce };
  const payload = { sub: apiKeyId, iss: "cdp", uris: [uri], iat: now, nbf: now, exp: now + 120 };
  const input = b64urlJson(header) + "." + b64urlJson(payload);
  const algo = k.alg === "ES256" ? { name: "ECDSA", hash: "SHA-256" } : { name: "Ed25519" };
  const sig = new Uint8Array(await crypto.subtle.sign(algo, k.key, enc.encode(input)));
  return input + "." + b64urlBytes(sig);
}

/** Exposed for local verification only. */
export const __test = { importCdpKey, signCdpJwt, sec1ToPkcs8 };
