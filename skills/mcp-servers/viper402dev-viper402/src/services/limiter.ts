import type { Env } from "../config.js";

/** Client IP: Cloudflare's CF-Connecting-IP, then X-Forwarded-For (local dev). */
export function clientIp(c: { req: { header(name: string): string | undefined } }): string {
  const cf = c.req.header("cf-connecting-ip");
  if (cf) return cf.trim();
  const xff = c.req.header("x-forwarded-for");
  if (xff) return xff.split(",")[0]!.trim();
  return "unknown";
}

/**
 * Free-tier bucket key. IPv4 is used as-is; IPv6 is truncated to a prefix (default /64), because
 * a single client usually controls a whole /64 and privacy relays rotate addresses per request.
 */
export function freeTierKey(ip: string, ipv6PrefixBits = 64): string {
  if (!ip.includes(":")) return ip;
  const [head, tail = ""] = ip.split("::");
  const h = head ? head.split(":") : [];
  const t = tail ? tail.split(":") : [];
  const groups = [...h, ...Array(Math.max(0, 8 - h.length - t.length)).fill("0"), ...t].slice(0, 8)
    .map((g) => (g || "0").toLowerCase().replace(/^0+(?=.)/, ""));
  const bits = Math.min(128, Math.max(16, ipv6PrefixBits));
  const full = Math.floor(bits / 16);
  const out = groups.slice(0, full);
  const rem = bits % 16;
  if (rem) out.push((parseInt(groups[full] ?? "0", 16) & (0xffff << (16 - rem)) & 0xffff).toString(16));
  return out.join(":") + "::/" + bits;
}

async function sha256Hex(s: string): Promise<string> {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function freeTierStub(env: Env, ip: string) {
  return env.RATE_LIMITER.get(env.RATE_LIMITER.idFromName("ip:" + ip));
}

/** Replay / idempotency claim, sharded across 16 DO instances by hash prefix. */
export async function claimNonce(env: Env, scope: string, value: string, ttlSeconds = 600): Promise<boolean> {
  const h = await sha256Hex(scope + ":" + value);
  const stub = env.RATE_LIMITER.get(env.RATE_LIMITER.idFromName("nonce:" + h[0]));
  return stub.checkNonce(h, ttlSeconds);
}
