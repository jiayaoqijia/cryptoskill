import {
  DEFAULT_TAKER_BPS,
  calcMarsEdgeTokenFee,
  estimateRoundtripFeePct,
  normalizeExchangeId,
  round4,
  round6,
} from "./fees.js";
import {
  EXECUTABLE_EXCHANGES,
  ExchangeId,
  HISTORY_THRESHOLDS_BPS,
  MeanWindow,
  RawBaselineResponse,
  RawCatalogResponse,
  RawHistoryResponse,
  RawMarketQuote,
  RawMarketSnapshot,
  SpreadOpportunity,
  WINDOW_TO_HOURS,
} from "./types.js";

interface CacheEntry<T> {
  expiresAt: number;
  value: T;
}

export interface ScanSpreadsParams {
  category?: "all" | "crypto" | "stocks_etf";
  symbols?: string[];
  exchanges?: string[];
  venue_mode?: "all" | "cross_exchange" | "same_exchange";
  quote_filter?: "ALL" | "USDT-USDT" | "USDT-USDC" | "USDC-USDC";
  mean_window?: MeanWindow;
  min_gross_spread_pct?: number;
  min_deviation_pct?: number;
  min_coverage_pct?: number;
  min_top_book_usdt?: number;
  executable_only?: boolean;
  sort_by?: "deviation_desc" | "gross_spread_desc" | "top_book_desc";
  limit?: number;
}

export interface PairHistoryParams {
  symbol: string;
  long_exchange: string;
  long_contract?: string;
  short_exchange: string;
  short_contract?: string;
  window?: MeanWindow;
  event_threshold_pct?: number;
}

export interface SimulateNetPnlParams {
  symbol: string;
  long_exchange: string;
  long_contract?: string;
  short_exchange: string;
  short_contract?: string;
  per_leg_usdt: number;
  target_exit_spread_pct?: number;
  long_fee_bps?: number;
  short_fee_bps?: number;
}

function isUsEquityOffHours(tsMs: number): boolean {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(tsMs));
  const map: Record<string, string> = {};
  for (const p of parts) map[p.type] = p.value;
  if (map.weekday === "Sat" || map.weekday === "Sun") return true;
  const mins = Number(map.hour) * 60 + Number(map.minute);
  return mins < 9 * 60 + 30 || mins >= 16 * 60;
}

function isEquityAsset(asset: string, kind?: string): boolean {
  return (
    asset.startsWith("US.") ||
    asset.startsWith("HK.") ||
    kind === "equity" ||
    kind === "etf"
  );
}

function displaySymbol(asset: string, catalogSymbol?: string): string {
  if (catalogSymbol) return catalogSymbol;
  return asset.replace(/^(US|HK)\./, "");
}

function nearestHistoryThresholdBps(thresholdPct: number): string {
  const targetBps = Math.max(1, thresholdPct * 100);
  let best: number = HISTORY_THRESHOLDS_BPS[0];
  let bestDiff = Math.abs(targetBps - best);
  for (const candidate of HISTORY_THRESHOLDS_BPS) {
    const diff = Math.abs(targetBps - candidate);
    if (diff < bestDiff) {
      best = candidate;
      bestDiff = diff;
    }
  }
  return String(best);
}

function matchesQuoteFilter(
  longQuote: string,
  shortQuote: string,
  filter: string
): boolean {
  if (!filter || filter === "ALL") return true;
  const [a, b] = filter.split("-");
  return (
    (longQuote === a && shortQuote === b) ||
    (longQuote === b && shortQuote === a)
  );
}

function priceUnitsComparable(
  equity: boolean,
  long: RawMarketQuote,
  short: RawMarketQuote,
  maxRatio = 1.5
): boolean {
  if (!equity || !Number.isFinite(maxRatio)) return true;
  const longMid = long.bid + long.ask;
  const shortMid = short.bid + short.ask;
  if (longMid <= 0 || shortMid <= 0) return false;
  return Math.max(longMid, shortMid) <= Math.min(longMid, shortMid) * maxRatio;
}

export class MarsEdgeCloudClient {
  private readonly apiUrl: string;
  private readonly webUrl: string;
  private readonly apiKey?: string;
  private readonly lang: "en" | "zh";
  private readonly cache = new Map<string, CacheEntry<unknown>>();
  private readonly inflight = new Map<string, Promise<unknown>>();
  private readonly baselineIndexCache = new Map<
    number,
    { asOf: number; map: Map<string, [number, number]> }
  >();

  constructor() {
    this.apiUrl = (
      process.env.MARSEDGE_API_URL || "https://marsedge.vip/spread/api"
    ).replace(/\/+$/, "");
    this.webUrl = (
      process.env.MARSEDGE_WEB_URL || "https://marsedge.vip"
    ).replace(/\/+$/, "");
    this.apiKey = process.env.MARSEDGE_API_KEY?.trim() || undefined;
    this.lang =
      process.env.MARSEDGE_LANG?.trim().toLowerCase() === "zh" ? "zh" : "en";
  }

  private chartUrl(asset: string): string {
    const prefix = this.lang === "zh" ? "/spread/" : "/en/spread/";
    return `${this.webUrl}${prefix}?asset=${encodeURIComponent(asset)}`;
  }

  private async fetchJson<T>(
    path: string,
    ttlMs: number,
    allow202Retries = 0
  ): Promise<T> {
    const now = Date.now();
    const hit = this.cache.get(path);
    if (hit && hit.expiresAt > now) {
      return hit.value as T;
    }
    const pending = this.inflight.get(path);
    if (pending) {
      return pending as Promise<T>;
    }

    const task = (async () => {
      const headers: Record<string, string> = {
        Accept: "application/json",
        "User-Agent": "@marsedge/mcp-server/1.0.0",
      };
      if (this.apiKey) {
        headers["Authorization"] = `Bearer ${this.apiKey}`;
        headers["X-API-Key"] = this.apiKey;
      }

      let attempts = 0;
      while (true) {
        const res = await fetch(`${this.apiUrl}${path}`, {
          headers,
          signal: AbortSignal.timeout(20_000),
        });
        if (res.status === 202 && attempts < allow202Retries) {
          attempts += 1;
          await new Promise((r) => setTimeout(r, 1600));
          continue;
        }
        if (!res.ok) {
          const text = await res.text().catch(() => "");
          throw new Error(
            `MarsEdge Cloud API ${path} returned HTTP ${res.status}: ${text.slice(0, 200)}`
          );
        }
        const json = (await res.json()) as T;
        this.cache.set(path, { expiresAt: Date.now() + ttlMs, value: json });
        return json;
      }
    })();

    this.inflight.set(path, task);
    try {
      return await task;
    } finally {
      this.inflight.delete(path);
    }
  }

  async getCatalog(): Promise<RawCatalogResponse> {
    return this.fetchJson<RawCatalogResponse>("/catalog", 300_000);
  }

  async getMarket(): Promise<RawMarketSnapshot> {
    const ttl = this.apiKey ? 1_000 : 3_000;
    return this.fetchJson<RawMarketSnapshot>("/market?slim=1", ttl);
  }

  async getBaselineMap(
    window: MeanWindow
  ): Promise<Map<string, [number, number]>> {
    const hours = WINDOW_TO_HOURS[window];
    const raw = await this.fetchJson<RawBaselineResponse>(
      `/baselines/${hours}h`,
      15_000
    );
    const cached = this.baselineIndexCache.get(hours);
    if (cached && cached.asOf === raw.asOf) {
      return cached.map;
    }
    const map = new Map<string, [number, number]>();
    for (const [
      asset,
      longV,
      longInst,
      shortV,
      shortInst,
      meanBps,
      samples,
    ] of raw.routes) {
      map.set(`${asset}|${longV}|${longInst}|${shortV}|${shortInst}`, [
        meanBps,
        samples,
      ]);
    }
    this.baselineIndexCache.set(hours, { asOf: raw.asOf, map });
    return map;
  }

  private resolveMatchingAssets(
    queries: string[] | undefined,
    catalog: RawCatalogResponse,
    snapshot: RawMarketSnapshot
  ): Set<string> | null {
    if (!queries || queries.length === 0) return null;
    const matched = new Set<string>();
    const allAssetIds = new Set([
      ...Object.keys(catalog.listed || {}),
      ...Object.keys(snapshot.assets || {}),
    ]);
    for (const raw of queries) {
      const q = raw.trim().toUpperCase();
      if (!q) continue;
      for (const assetId of allAssetIds) {
        const listing = catalog.listed?.[assetId];
        const cleanId = assetId.toUpperCase();
        const stripped = cleanId.replace(/^(US|HK)\./, "");
        const sym = listing?.symbol?.toUpperCase();
        if (cleanId === q || stripped === q || sym === q) {
          matched.add(assetId);
        }
      }
    }
    return matched;
  }

  async scanSpreads(params: ScanSpreadsParams = {}) {
    const window: MeanWindow = params.mean_window ?? "24h";
    const category = params.category ?? "all";
    const venueMode = params.venue_mode ?? "cross_exchange";
    const quoteFilter = params.quote_filter ?? "ALL";
    const minGross = params.min_gross_spread_pct ?? 0.05;
    const minDev = params.min_deviation_pct ?? 0.15;
    const minCov = params.min_coverage_pct ?? 85;
    const minBook = params.min_top_book_usdt ?? 500;
    const executableOnly = params.executable_only ?? true;
    const sortBy = params.sort_by ?? "deviation_desc";
    const maxCap = this.apiKey ? 25 : 10;
    const limit = Math.min(Math.max(1, params.limit ?? 10), maxCap);

    const allowedExchanges = params.exchanges?.length
      ? new Set<ExchangeId>(params.exchanges.map(normalizeExchangeId))
      : null;

    const [catalog, snapshot, baselineMap] = await Promise.all([
      this.getCatalog(),
      this.getMarket(),
      this.getBaselineMap(window),
    ]);

    const symbolFilter = this.resolveMatchingAssets(
      params.symbols,
      catalog,
      snapshot
    );
    const expectedSamples = WINDOW_TO_HOURS[window] * 3600;
    const equityOffHours = isUsEquityOffHours(snapshot.serverTime);
    const maxSkew = snapshot.pairMaxSkewMs || 8000;
    const maxRatio = snapshot.corporateActions?.maxPriceRatio ?? 1.5;

    let liveAssetsCount = 0;
    let positiveSpreadAssetsCount = 0;
    const candidates: SpreadOpportunity[] = [];

    const assetKeys = new Set([
      ...Object.keys(snapshot.assets || {}),
      ...Object.keys(snapshot.variants || {}),
    ]);

    for (const asset of assetKeys) {
      const listing = catalog.listed?.[asset];
      const equity = isEquityAsset(asset, listing?.kind);
      const assetCategory: "crypto" | "stocks_etf" = equity
        ? "stocks_etf"
        : "crypto";

      const blocked = snapshot.corporateActions?.blocked?.[asset] ?? [];
      if (blocked.includes("*")) continue;

      const rawQuotes: Array<[ExchangeId, RawMarketQuote]> = [];
      for (const [venue, q] of Object.entries(snapshot.assets?.[asset] ?? {})) {
        try {
          const ex = normalizeExchangeId(venue);
          rawQuotes.push([ex, q]);
        } catch {
          continue;
        }
      }
      for (const [venue, list] of Object.entries(
        snapshot.variants?.[asset] ?? {}
      )) {
        try {
          const ex = normalizeExchangeId(venue);
          for (const q of list) rawQuotes.push([ex, q]);
        } catch {
          continue;
        }
      }

      const fresh = rawQuotes.filter(([venue, q]) => {
        if (!q || q.expiresAt <= snapshot.serverTime) return false;
        if (q.ask <= 0 || q.bid <= 0) return false;
        if (blocked.includes(`${venue}|${q.instrument}`)) return false;
        return true;
      });

      if (fresh.length >= 2) {
        liveAssetsCount += 1;
        let hasPositive = false;
        for (const [lv, lq] of fresh) {
          for (const [sv, sq] of fresh) {
            if (lv === sv && lq.instrument === sq.instrument) continue;
            if (
              Math.abs(lq.time - sq.time) <= maxSkew &&
              sq.bid > lq.ask &&
              priceUnitsComparable(equity, lq, sq, maxRatio)
            ) {
              hasPositive = true;
              break;
            }
          }
          if (hasPositive) break;
        }
        if (hasPositive) positiveSpreadAssetsCount += 1;
      }

      if (symbolFilter && !symbolFilter.has(asset)) continue;
      if (category !== "all" && category !== assetCategory) continue;

      for (const [longVenue, longQ] of fresh) {
        if (allowedExchanges && !allowedExchanges.has(longVenue)) continue;
        const longExec = EXECUTABLE_EXCHANGES.has(longVenue);
        if (executableOnly && !longExec) continue;
        const longQuoteCurr = longQ.quoteCurrency ?? "USDT";

        for (const [shortVenue, shortQ] of fresh) {
          if (allowedExchanges && !allowedExchanges.has(shortVenue)) continue;
          const shortExec = EXECUTABLE_EXCHANGES.has(shortVenue);
          if (executableOnly && !shortExec) continue;
          if (longVenue === shortVenue && longQ.instrument === shortQ.instrument)
            continue;

          if (venueMode === "cross_exchange" && longVenue === shortVenue)
            continue;
          if (venueMode === "same_exchange" && longVenue !== shortVenue)
            continue;

          const shortQuoteCurr = shortQ.quoteCurrency ?? "USDT";
          if (!matchesQuoteFilter(longQuoteCurr, shortQuoteCurr, quoteFilter))
            continue;

          const legDeltaMs = Math.abs(longQ.time - shortQ.time);
          if (legDeltaMs > maxSkew) continue;
          if (!priceUnitsComparable(equity, longQ, shortQ, maxRatio)) continue;

          const grossPct = ((shortQ.bid - longQ.ask) / longQ.ask) * 100;
          if (grossPct < minGross) continue;

          const minTopBook = Math.min(longQ.askUsdt, shortQ.bidUsdt);
          if (minTopBook < minBook) continue;

          const bKey = `${asset}|${longVenue}|${longQ.instrument}|${shortVenue}|${shortQ.instrument}`;
          const bStats = baselineMap.get(bKey);
          const validSamples = bStats?.[1] ?? 0;
          const coveragePct = Math.min(
            100,
            (validSamples / expectedSamples) * 100
          );
          if (coveragePct < minCov) continue;

          const histMeanPct = bStats ? bStats[0] / 100 : null;
          const deviationPct =
            histMeanPct !== null ? grossPct - histMeanPct : null;
          if (deviationPct === null || deviationPct < minDev) continue;

          const estFeePct = estimateRoundtripFeePct(longVenue, shortVenue);
          const botExecutable = longExec && shortExec;
          const riskFlags: string[] = [];
          if (coveragePct < 85) riskFlags.push("LOW_COVERAGE");
          if (minTopBook < 1000) riskFlags.push("THIN_TOP_BOOK");
          if (estFeePct >= deviationPct) riskFlags.push("FEE_EXCEEDS_DEVIATION");
          if (legDeltaMs > 3000) riskFlags.push("WIDE_LEG_DELTA");
          if (equity && asset.startsWith("US.") && equityOffHours)
            riskFlags.push("EQUITY_OFF_HOURS");
          if (!botExecutable) riskFlags.push("DISCOVERY_ONLY_VENUE");

          candidates.push({
            pair_id: `${asset}:${longVenue}|${longQ.instrument}->${shortVenue}|${shortQ.instrument}`,
            asset,
            symbol: displaySymbol(asset, listing?.symbol),
            category: assetCategory,
            long_leg: {
              exchange: longVenue,
              contract: longQ.instrument,
              quote: longQuoteCurr,
              ask1: round6(longQ.ask),
              ask1_usdt: round4(longQ.askUsdt),
              default_taker_bps: DEFAULT_TAKER_BPS[longVenue],
            },
            short_leg: {
              exchange: shortVenue,
              contract: shortQ.instrument,
              quote: shortQuoteCurr,
              bid1: round6(shortQ.bid),
              bid1_usdt: round4(shortQ.bidUsdt),
              default_taker_bps: DEFAULT_TAKER_BPS[shortVenue],
            },
            gross_open_spread_pct: round4(grossPct),
            hist_mean_pct: histMeanPct !== null ? round4(histMeanPct) : null,
            deviation_pct: round4(deviationPct),
            est_roundtrip_fee_pct: estFeePct,
            coverage_pct: round4(coveragePct),
            valid_samples: validSamples,
            min_top_book_usdt: round4(minTopBook),
            leg_delta_ms: legDeltaMs,
            bot_executable: botExecutable,
            risk_flags: riskFlags,
            chart_url: this.chartUrl(asset),
          });
        }
      }
    }

    candidates.sort((a, b) => {
      if (sortBy === "gross_spread_desc") {
        return b.gross_open_spread_pct - a.gross_open_spread_pct;
      }
      if (sortBy === "top_book_desc") {
        return b.min_top_book_usdt - a.min_top_book_usdt;
      }
      return (b.deviation_pct ?? -Infinity) - (a.deviation_pct ?? -Infinity);
    });

    const onlineExchanges = (snapshot.venues || []).filter(
      (v) => v.count > 0
    ).length;

    return {
      tier: this.apiKey ? "pro_realtime" : "free_cached",
      snapshot_ts_ms: snapshot.updatedAt || snapshot.serverTime,
      mean_window: window,
      market_summary: {
        online_exchanges: onlineExchanges,
        live_assets: liveAssetsCount,
        positive_spread_assets: positiveSpreadAssetsCount,
        matched_pairs_total: candidates.length,
      },
      opportunities: candidates.slice(0, limit),
    };
  }

  private async resolveSingleAsset(
    symbolOrAsset: string,
    longVenue: ExchangeId,
    shortVenue: ExchangeId
  ): Promise<{ asset: string; symbol: string; equity: boolean }> {
    const [catalog, snapshot] = await Promise.all([
      this.getCatalog(),
      this.getMarket(),
    ]);
    const matches = this.resolveMatchingAssets(
      [symbolOrAsset],
      catalog,
      snapshot
    );
    if (!matches || matches.size === 0) {
      throw new Error(
        `Asset '${symbolOrAsset}' not found on MarsEdge. Try ticker like 'BTC', 'ETH', 'NVDA', or 'US.NVDA'.`
      );
    }
    // Prefer asset that actually lists both venues
    let chosen = [...matches][0];
    for (const candidate of matches) {
      const venues = catalog.listed?.[candidate]?.venues ?? [];
      if (venues.includes(longVenue) && venues.includes(shortVenue)) {
        chosen = candidate;
        break;
      }
    }
    const listing = catalog.listed?.[chosen];
    return {
      asset: chosen,
      symbol: displaySymbol(chosen, listing?.symbol),
      equity: isEquityAsset(chosen, listing?.kind),
    };
  }

  async getPairHistory(params: PairHistoryParams) {
    const longEx = normalizeExchangeId(params.long_exchange);
    const shortEx = normalizeExchangeId(params.short_exchange);
    const window: MeanWindow = params.window ?? "7d";
    const thresholdBpsStr = nearestHistoryThresholdBps(
      params.event_threshold_pct ?? 0.25
    );
    const actualThresholdPct = Number(thresholdBpsStr) / 100;

    const { asset } = await this.resolveSingleAsset(
      params.symbol,
      longEx,
      shortEx
    );

    const longParam = params.long_contract
      ? `${longEx}|${params.long_contract}`
      : longEx;
    const shortParam = params.short_contract
      ? `${shortEx}|${params.short_contract}`
      : shortEx;

    const qs = new URLSearchParams({
      asset,
      long: longParam,
      short: shortParam,
      range: window,
      threshold: thresholdBpsStr,
    });

    const [raw, snapshot, baselineMap] = await Promise.all([
      this.fetchJson<RawHistoryResponse>(
        `/history?${qs.toString()}`,
        15_000,
        window === "30d" ? 4 : 1
      ),
      this.getMarket(),
      this.getBaselineMap(window),
    ]);

    const expectedSamples = WINDOW_TO_HOURS[window] * 3600;
    let validSamples = 0;
    let weightedSumPct = 0;
    let minPct = Infinity;
    let maxPct = -Infinity;
    const weightedPoints: Array<{ pct: number; weight: number }> = [];

    for (const b of raw.buckets) {
      const w = Math.max(1, b.samples);
      validSamples += b.samples;
      const midPct = b.lastBps / 100;
      const lowPct = b.lowBps / 100;
      const highPct = b.highBps / 100;
      weightedSumPct += midPct * w;
      if (lowPct < minPct) minPct = lowPct;
      if (highPct > maxPct) maxPct = highPct;
      weightedPoints.push({ pct: midPct, weight: w });
    }

    // Prefer exact C++ baseline mean & sample count if contract names are resolved
    const liveLong = this.findLiveQuote(
      snapshot,
      asset,
      longEx,
      params.long_contract
    );
    const liveShort = this.findLiveQuote(
      snapshot,
      asset,
      shortEx,
      params.short_contract
    );
    const exactKey =
      liveLong && liveShort
        ? `${asset}|${longEx}|${liveLong.instrument}|${shortEx}|${liveShort.instrument}`
        : "";
    const exactBaseline = exactKey ? baselineMap.get(exactKey) : undefined;

    const totalWeight = weightedPoints.reduce((acc, p) => acc + p.weight, 0);
    const meanPct = exactBaseline
      ? exactBaseline[0] / 100
      : totalWeight > 0
        ? weightedSumPct / totalWeight
        : 0;
    if (exactBaseline) {
      validSamples = exactBaseline[1];
    }

    let varianceSum = 0;
    for (const p of weightedPoints) {
      varianceSum += p.weight * (p.pct - meanPct) ** 2;
    }
    const stdPct =
      totalWeight > 0 ? Math.sqrt(varianceSum / totalWeight) : 0;

    weightedPoints.sort((a, b) => a.pct - b.pct);
    const percentile = (q: number): number => {
      if (weightedPoints.length === 0) return 0;
      const target = totalWeight * q;
      let acc = 0;
      for (const p of weightedPoints) {
        acc += p.weight;
        if (acc >= target) return p.pct;
      }
      return weightedPoints[weightedPoints.length - 1].pct;
    };

    const liveSpreadPct =
      liveLong && liveShort
        ? ((liveShort.bid - liveLong.ask) / liveLong.ask) * 100
        : null;
    const zScore =
      liveSpreadPct !== null && stdPct > 1e-9
        ? (liveSpreadPct - meanPct) / stdPct
        : 0;

    const qualifyingEpisodes = raw.events[0]?.totalEvents ?? 0;
    const longestSecs = raw.events[0]?.longestSeconds ?? 0;
    const topDurations = raw.events.map((e) => e.seconds).sort((a, b) => a - b);
    const medianTopDurationSecs =
      topDurations.length > 0
        ? topDurations[Math.floor(topDurations.length / 2)]
        : 0;
    const revertedTopCount = raw.events.filter(
      (e) => e.endMs < raw.toMs - 5000
    ).length;

    return {
      pair_id: `${asset}:${longParam}->${shortParam}`,
      window,
      sampling_spec: {
        interval_sec: 1,
        valid_samples: validSamples,
        expected_samples: expectedSamples,
        coverage_pct: round4(
          Math.min(100, (validSamples / expectedSamples) * 100)
        ),
        quote_ttl_sec: 20,
        max_leg_delta_sec: 8,
      },
      distribution: {
        mean_pct: round4(meanPct),
        std_pct: round4(stdPct),
        min_pct: Number.isFinite(minPct) ? round4(minPct) : 0,
        p10_pct: round4(percentile(0.1)),
        p50_pct: round4(percentile(0.5)),
        p90_pct: round4(percentile(0.9)),
        p99_pct: round4(percentile(0.99)),
        max_pct: Number.isFinite(maxPct) ? round4(maxPct) : 0,
        live_spread_pct:
          liveSpreadPct !== null ? round4(liveSpreadPct) : null,
        current_z_score: round4(zScore),
      },
      reversion_stats: {
        event_threshold_pct: actualThresholdPct,
        qualifying_episodes: qualifyingEpisodes,
        top_sample_count: raw.events.length,
        top_sample_reverted_count: revertedTopCount,
        median_top_event_duration_secs: medianTopDurationSecs,
        longest_duration_secs: longestSecs,
      },
      top_events: raw.events.slice(0, 5).map((e) => ({
        start_ts_ms: e.startMs,
        duration_secs: e.seconds,
        peak_spread_pct: round4(e.peakBps / 100),
        peak_min_book_usdt: round4(e.notional),
        peak_leg_delta_ms: e.skewMs,
        reverted: e.endMs < raw.toMs - 5000,
      })),
      chart_url: this.chartUrl(asset),
    };
  }

  private findLiveQuote(
    snapshot: RawMarketSnapshot,
    asset: string,
    venue: ExchangeId,
    contract?: string
  ): RawMarketQuote | undefined {
    const primary = snapshot.assets?.[asset]?.[venue];
    const variants = snapshot.variants?.[asset]?.[venue] ?? [];
    const all = primary ? [primary, ...variants] : [...variants];
    if (!contract) return all[0];
    const target = contract.trim().toUpperCase();
    return all.find((q) => q.instrument.toUpperCase() === target);
  }

  async simulateNetPnl(params: SimulateNetPnlParams) {
    const longEx = normalizeExchangeId(params.long_exchange);
    const shortEx = normalizeExchangeId(params.short_exchange);
    const { asset, equity } = await this.resolveSingleAsset(
      params.symbol,
      longEx,
      shortEx
    );

    const [snapshot, baseline24h] = await Promise.all([
      this.getMarket(),
      this.getBaselineMap("24h"),
    ]);

    const longQ = this.findLiveQuote(
      snapshot,
      asset,
      longEx,
      params.long_contract
    );
    const shortQ = this.findLiveQuote(
      snapshot,
      asset,
      shortEx,
      params.short_contract
    );

    if (!longQ || !shortQ) {
      throw new Error(
        `Live orderbook quote unavailable for ${asset} (${longEx} -> ${shortEx}). Verify contract names via marsedge_scan_spreads.`
      );
    }

    const entrySpreadPct = ((shortQ.bid - longQ.ask) / longQ.ask) * 100;
    const bKey = `${asset}|${longEx}|${longQ.instrument}|${shortEx}|${shortQ.instrument}`;
    const bStats = baseline24h.get(bKey);
    const mean24hPct = bStats ? bStats[0] / 100 : 0;
    const coverage24hPct = bStats
      ? Math.min(100, (bStats[1] / (24 * 3600)) * 100)
      : 0;

    const exitSpreadPct = params.target_exit_spread_pct ?? mean24hPct;
    const perLeg = params.per_leg_usdt;

    const longBps = params.long_fee_bps ?? DEFAULT_TAKER_BPS[longEx];
    const shortBps = params.short_fee_bps ?? DEFAULT_TAKER_BPS[shortEx];

    const grossCapturePct = entrySpreadPct - exitSpreadPct;
    const grossCaptureUsdt = perLeg * (grossCapturePct / 100);
    const exchangeFees4Legs = perLeg * ((2 * (longBps + shortBps)) / 10_000);
    const marsedgeTokenFee = calcMarsEdgeTokenFee(perLeg, 4);

    const minTopBook = Math.min(longQ.askUsdt, shortQ.bidUsdt);
    // Estimate top-of-book overflow slippage if per_leg_usdt exceeds 50% of 1st-level depth
    let estimatedSlippage = 0;
    if (perLeg > minTopBook * 0.5) {
      const ratio = perLeg / Math.max(minTopBook, 1);
      estimatedSlippage = perLeg * 0.0004 * ratio;
    }

    const totalCostsUsdt =
      exchangeFees4Legs + estimatedSlippage + marsedgeTokenFee;
    const netPnlUsdt = grossCaptureUsdt - totalCostsUsdt;
    const netRoiPct = (netPnlUsdt / perLeg) * 100;
    const breakevenExitSpreadPct =
      entrySpreadPct - (totalCostsUsdt / perLeg) * 100;

    const riskFlags: string[] = [];
    if (coverage24hPct < 85) riskFlags.push("LOW_COVERAGE");
    if (minTopBook < perLeg * 2) riskFlags.push("THIN_TOP_BOOK");
    if (Math.abs(longQ.time - shortQ.time) > 3000)
      riskFlags.push("WIDE_LEG_DELTA");
    if (equity && asset.startsWith("US.") && isUsEquityOffHours(snapshot.serverTime))
      riskFlags.push("EQUITY_OFF_HOURS");
    if (
      !EXECUTABLE_EXCHANGES.has(longEx) ||
      !EXECUTABLE_EXCHANGES.has(shortEx)
    ) {
      riskFlags.push("DISCOVERY_ONLY_VENUE");
    }

    let verdict: "ACTIONABLE" | "MARGINAL_EDGE" | "UNPROFITABLE_AFTER_FEES";
    let verdictReason: string;
    if (netPnlUsdt <= 0) {
      verdict = "UNPROFITABLE_AFTER_FEES";
      verdictReason = `4-leg fees & slippage (${round4(totalCostsUsdt)} USDT) exceed expected gross spread capture (${round4(grossCaptureUsdt)} USDT).`;
    } else if (
      riskFlags.includes("LOW_COVERAGE") ||
      riskFlags.includes("THIN_TOP_BOOK") ||
      netRoiPct < 0.05
    ) {
      verdict = "MARGINAL_EDGE";
      verdictReason = `Positive net PnL (+${round4(netPnlUsdt)} USDT / +${round4(netRoiPct)}%), but flagged with [${riskFlags.join(", ") || "TIGHT_MARGIN"}]. Reduce clip size or wait for wider deviation.`;
    } else {
      verdict = "ACTIONABLE";
      verdictReason = `Clean net edge (+${round4(netPnlUsdt)} USDT / +${round4(netRoiPct)}% per leg notional) with ${round4(coverage24hPct)}% 24h sample coverage and ${round4(minTopBook)} USDT top-of-book depth.`;
    }

    return {
      pair_id: `${asset}:${longEx}|${longQ.instrument}->${shortEx}|${shortQ.instrument}`,
      verdict,
      verdict_reason: verdictReason,
      entry_spread_pct: round4(entrySpreadPct),
      exit_spread_pct: round4(exitSpreadPct),
      min_top_book_usdt: round4(minTopBook),
      coverage_24h_pct: round4(coverage24hPct),
      cost_breakdown_usdt: {
        gross_spread_capture: round4(grossCaptureUsdt),
        exchange_fees_4legs: round4(exchangeFees4Legs),
        estimated_slippage: round4(estimatedSlippage),
        marsedge_token_fee: marsedgeTokenFee,
      },
      expected_net_pnl_usdt: round4(netPnlUsdt),
      expected_net_roi_pct: round4(netRoiPct),
      breakeven_exit_spread_pct: round4(breakevenExitSpreadPct),
      risk_flags: riskFlags,
      scope_note:
        "Orderbook + fee simulation only; exchange funding settlements occur independently per venue.",
      chart_url: this.chartUrl(asset),
    };
  }
}
