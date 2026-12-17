/**
 * Workers Cache API wrapper (caches.default). Keys are synthetic URLs so they
 * never collide with real traffic. Every call is best-effort: if the Cache API is
 * unavailable (e.g. some local setups), it silently becomes a no-op.
 */
const CACHE_ORIGIN = "https://cache.viper402.internal";

function cacheStore(): Cache | null {
  try {
    const c = (globalThis as { caches?: CacheStorage & { default?: Cache } }).caches;
    return c?.default ?? null;
  } catch { return null; }
}

export function cacheKey(...parts: string[]): string {
  return CACHE_ORIGIN + "/" + parts.map(encodeURIComponent).join("/");
}

export async function cacheGet<T>(key: string): Promise<T | null> {
  const store = cacheStore();
  if (!store) return null;
  try {
    const res = await store.match(new Request(key));
    return res ? ((await res.json()) as T) : null;
  } catch { return null; }
}

export async function cacheSet(key: string, value: unknown, ttlSeconds: number): Promise<void> {
  const store = cacheStore();
  if (!store) return;
  try {
    await store.put(new Request(key), new Response(JSON.stringify(value), {
      headers: { "content-type": "application/json", "cache-control": "public, max-age=" + ttlSeconds },
    }));
  } catch { /* best-effort */ }
}
