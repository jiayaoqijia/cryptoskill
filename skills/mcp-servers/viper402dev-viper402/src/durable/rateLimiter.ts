import { DurableObject } from "cloudflare:workers";

/**
 * SQLite-backed Durable Object (works on the Workers Free plan).
 *  - One instance per client IP ("ip:<addr>") for the daily free-tier counter.
 *  - One instance per nonce shard ("nonce:<hex>") for replay / idempotency claims.
 */
export class RateLimiterDO extends DurableObject {
  private sql: SqlStorage;

  constructor(ctx: DurableObjectState, env: unknown) {
    super(ctx, env as never);
    this.sql = ctx.storage.sql;
    this.sql.exec("CREATE TABLE IF NOT EXISTS counter (day TEXT PRIMARY KEY, n INTEGER NOT NULL)");
    this.sql.exec("CREATE TABLE IF NOT EXISTS nonces (k TEXT PRIMARY KEY, exp INTEGER NOT NULL)");
  }

  private static utcDay(now = new Date()): string {
    return now.toISOString().slice(0, 10);
  }

  /** Read today's count without incrementing. */
  async peek(limit: number): Promise<{ used: number; remaining: number }> {
    const day = RateLimiterDO.utcDay();
    const row = this.sql.exec<{ n: number }>("SELECT n FROM counter WHERE day = ?", day).toArray()[0];
    const used = row?.n ?? 0;
    return { used, remaining: Math.max(0, limit - used) };
  }

  /** Atomically consume one free call if under the limit (UTC-day rollover). */
  async checkAndIncrement(limit: number): Promise<{ allowed: boolean; used: number; remaining: number; resetAt: string }> {
    const now = new Date();
    const day = RateLimiterDO.utcDay(now);
    const resetAt = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1)).toISOString();
    this.sql.exec("DELETE FROM counter WHERE day <> ?", day);
    const row = this.sql.exec<{ n: number }>("SELECT n FROM counter WHERE day = ?", day).toArray()[0];
    const used = row?.n ?? 0;
    if (used >= limit) return { allowed: false, used, remaining: 0, resetAt };
    this.sql.exec("INSERT INTO counter (day, n) VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET n = n + 1", day);
    return { allowed: true, used: used + 1, remaining: Math.max(0, limit - used - 1), resetAt };
  }

  /** Claim a nonce once. Returns true on first sight, false on replay. */
  async checkNonce(nonce: string, ttlSeconds = 600): Promise<boolean> {
    const now = Date.now();
    this.sql.exec("DELETE FROM nonces WHERE exp < ?", now);
    const seen = this.sql.exec("SELECT 1 FROM nonces WHERE k = ?", nonce).toArray().length > 0;
    if (seen) return false;
    this.sql.exec("INSERT INTO nonces (k, exp) VALUES (?, ?)", nonce, now + ttlSeconds * 1000);
    return true;
  }
}
