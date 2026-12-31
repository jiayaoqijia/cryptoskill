import {
  DEFAULT_TAKER_BPS,
  calcMarsEdgeTokenFee,
  estimateRoundtripFeePct,
  normalizeExchangeId,
  round4,
  round6,
} from "./fees.js";
import {
  annualizedCarryAprPct,
  buildPairChartUrl,
  calcBreakevenHoldHours,
  evaluatePairFunding,
  lookupLegFunding,
  projectHoldingFunding,
} from "./funding.js";
import {
  EXECUTABLE_EXCHANGES,
  ExchangeId,
  FundingCarryOpportunity,
  HISTORY_THRESHOLDS_BPS,
  MeanWindow,
  RawBaselineResponse,
  RawCatalogResponse,
  RawFundingResponse,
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
  exclude_funding_traps?: boolean;
  sort_by?: "deviation_desc" | "gross_spread_desc" | "top_book_desc";
  limit?: number;
}

export interface ScanFundingCarryParams {
  category?: "all" | "crypto" | "stocks_etf";
  symbols?: string[];
  exchanges?: string[];
  venue_mode?: "all" | "cross_exchange" | "same_exchange";
  funding_interval_filter?: "all" | "1h_involved" | "clock_mismatch";
  min_net_8h_funding_pct?: number;
  min_gross_open_spread_pct?: number;
  max_breakeven_hold_hours?: number;
  min_coverage_pct?: number;
  min_top_book_usdt?: number;
  executable_only?: boolean;
  exclude_funding_traps?: boolean;
  sort_by?: "apr_desc" | "fast_breakeven_asc" | "top_book_desc";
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
  leverage?: number;
  expected_holding_mins?: number;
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

  private chartUrl(
    symbol: string,
    opts?: {
      longVenue?: string;
      longContract?: string;
      shortVenue?: string;
      shortContract?: string;
      range?: MeanWindow;
    }
  ): string {
    return buildPairChartUrl({
      webUrl: this.webUrl,
      lang: this.lang,
      symbol,
      longVenue: opts?.longVenue,
      longContract: opts?.longContract,
      shortVenue: opts?.shortVenue,
      shortContract: opts?.shortContract,
      range: opts?.range,
    });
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
        "User-Agent": "@marsedge/mcp-server/1.2.0",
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
        if (
          (res.status === 202 || res.status === 503) &&
          attempts < allow202Retries
        ) {
          attempts += 1;
          await new Promise((r) => setTimeout(r, 600 + attempts * 500));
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

  async getFunding(): Promise<RawFundingResponse | null> {
    try {
      return await this.fetchJson<RawFundingResponse>("/funding", 15_000);
    } catch {
      return null;
    }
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

  private collectFreshQuotesForAsset(
    asset: string,
    snapshot: RawMarketSnapshot,
    blocked: string[]
  ): Array<[ExchangeId, RawMarketQuote]> {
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
    return rawQuotes.filter(([venue, q]) => {
      if (!q || q.expiresAt <= snapshot.serverTime) return false;
      if (q.ask <= 0 || q.bid <= 0) return false;
      if (blocked.includes(`${venue}|${q.instrument}`)) return false;
      return true;
    });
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
    const excludeFundingTraps = params.exclude_funding_traps ?? false;
    const sortBy = params.sort_by ?? "deviation_desc";
    const maxCap = this.apiKey ? 25 : 10;
    const limit = Math.min(Math.max(1, params.limit ?? 10), maxCap);

    const allowedExchanges = params.exchanges?.length
      ? new Set<ExchangeId>(params.exchanges.map(normalizeExchangeId))
      : null;

    const [catalog, snapshot, baselineMap, fundingDoc] = await Promise.all([
      this.getCatalog(),
      this.getMarket(),
      this.getBaselineMap(window),
      this.getFunding(),
    ]);

    const nowMs = snapshot.serverTime || Date.now();
    const symbolFilter = this.resolveMatchingAssets(
      params.symbols,
      catalog,
      snapshot
    );
    const expectedSamples = WINDOW_TO_HOURS[window] * 3600;
    const equityOffHours = isUsEquityOffHours(nowMs);
    const maxSkew = snapshot.pairMaxSkewMs || 8000;
    const maxRatio = snapshot.corporateActions?.maxPriceRatio ?? 1.5;

    let liveAssetsCount = 0;
    let positiveSpreadAssetsCount = 0;
    let fundingTrapsExcluded = 0;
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

      const fresh = this.collectFreshQuotesForAsset(asset, snapshot, blocked);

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

      const sym = displaySymbol(asset, listing?.symbol);

      for (const [longVenue, longQ] of fresh) {
        if (allowedExchanges && !allowedExchanges.has(longVenue)) continue;
        const longExec = EXECUTABLE_EXCHANGES.has(longVenue);
        if (executableOnly && !longExec) continue;
        const longQuoteCurr = longQ.quoteCurrency ?? "USDT";
        const longFund = lookupLegFunding(
          fundingDoc,
          longVenue,
          longQ.instrument,
          nowMs
        );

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

          const shortFund = lookupLegFunding(
            fundingDoc,
            shortVenue,
            shortQ.instrument,
            nowMs
          );
          const fundingEval = evaluatePairFunding(
            longFund,
            shortFund,
            deviationPct
          );

          if (excludeFundingTraps && fundingEval.is_funding_trap) {
            fundingTrapsExcluded += 1;
            continue;
          }

          const estFeePct = estimateRoundtripFeePct(longVenue, shortVenue);
          const botExecutable = longExec && shortExec;
          const riskFlags: string[] = [];
          if (fundingEval.is_funding_trap) riskFlags.push("FUNDING_TRAP");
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
            symbol: sym,
            category: assetCategory,
            long_leg: {
              exchange: longVenue,
              contract: longQ.instrument,
              quote: longQuoteCurr,
              ask1: round6(longQ.ask),
              ask1_usdt: round4(longQ.askUsdt),
              default_taker_bps: DEFAULT_TAKER_BPS[longVenue],
              funding_rate_pct: longFund?.rate_pct ?? null,
              funding_interval_h: longFund?.interval_h ?? null,
              next_funding_mins: longFund?.next_settlement_mins ?? null,
              quote_ts_ms: longQ.time,
              quote_age_ms: Math.max(0, nowMs - longQ.time),
            },
            short_leg: {
              exchange: shortVenue,
              contract: shortQ.instrument,
              quote: shortQuoteCurr,
              bid1: round6(shortQ.bid),
              bid1_usdt: round4(shortQ.bidUsdt),
              default_taker_bps: DEFAULT_TAKER_BPS[shortVenue],
              funding_rate_pct: shortFund?.rate_pct ?? null,
              funding_interval_h: shortFund?.interval_h ?? null,
              next_funding_mins: shortFund?.next_settlement_mins ?? null,
              quote_ts_ms: shortQ.time,
              quote_age_ms: Math.max(0, nowMs - shortQ.time),
            },
            gross_open_spread_pct: round4(grossPct),
            hist_mean_pct: histMeanPct !== null ? round4(histMeanPct) : null,
            deviation_pct: round4(deviationPct),
            est_roundtrip_fee_pct: estFeePct,
            net_funding_8h_equiv_pct: fundingEval.net_funding_8h_equiv_pct,
            imminent_45m_net_funding_pct:
              fundingEval.imminent_45m_net_funding_pct,
            coverage_pct: round4(coveragePct),
            valid_samples: validSamples,
            min_top_book_usdt: round4(minTopBook),
            leg_delta_ms: legDeltaMs,
            bot_executable: botExecutable,
            risk_flags: riskFlags,
            chart_url: this.chartUrl(sym, {
              longVenue,
              longContract: longQ.instrument,
              shortVenue,
              shortContract: shortQ.instrument,
              range: window,
            }),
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
        funding_venues_online: fundingDoc?.venueCount ?? 0,
        live_assets: liveAssetsCount,
        positive_spread_assets: positiveSpreadAssetsCount,
        matched_pairs_total: candidates.length,
        funding_traps_excluded: fundingTrapsExcluded,
      },
      opportunities: candidates.slice(0, limit),
    };
  }

  /**
   * Scan delta-neutral positive funding-carry pairs across 13 executable CEX & Perp DEX venues,
   * combining normalized 8-hour net funding APR with live L1 entry spread and 4-leg fee breakeven hours.
   */
  async scanFundingCarry(params: ScanFundingCarryParams = {}) {
    const category = params.category ?? "all";
    const venueMode = params.venue_mode ?? "all";
    const intervalFilter = params.funding_interval_filter ?? "all";
    const minNet8h = params.min_net_8h_funding_pct ?? 0.03;
    const minGrossSpread = params.min_gross_open_spread_pct ?? -0.15;
    const maxBreakevenHours = params.max_breakeven_hold_hours ?? 24;
    const minCov = params.min_coverage_pct ?? 85;
    const minBook = params.min_top_book_usdt ?? 500;
    const executableOnly = params.executable_only ?? true;
    const excludeFundingTraps = params.exclude_funding_traps ?? true;
    const sortBy = params.sort_by ?? "apr_desc";
    const maxCap = this.apiKey ? 25 : 10;
    const limit = Math.min(Math.max(1, params.limit ?? 10), maxCap);

    const allowedExchanges = params.exchanges?.length
      ? new Set<ExchangeId>(params.exchanges.map(normalizeExchangeId))
      : null;

    const [catalog, snapshot, baseline24h, fundingDoc] = await Promise.all([
      this.getCatalog(),
      this.getMarket(),
      this.getBaselineMap("24h"),
      this.getFunding(),
    ]);

    if (!fundingDoc || !fundingDoc.venues) {
      throw new Error(
        "Live multi-venue funding feed is temporarily unavailable; retry shortly."
      );
    }

    const nowMs = snapshot.serverTime || Date.now();
    const symbolFilter = this.resolveMatchingAssets(
      params.symbols,
      catalog,
      snapshot
    );
    const expectedSamples24h = 24 * 3600;
    const equityOffHours = isUsEquityOffHours(nowMs);
    const maxSkew = snapshot.pairMaxSkewMs || 8000;
    const maxRatio = snapshot.corporateActions?.maxPriceRatio ?? 1.5;

    const candidates: FundingCarryOpportunity[] = [];
    let hourlyInvolvedCount = 0;
    let clockMismatchCount = 0;
    const assetKeys = new Set([
      ...Object.keys(snapshot.assets || {}),
      ...Object.keys(snapshot.variants || {}),
    ]);

    for (const asset of assetKeys) {
      if (symbolFilter && !symbolFilter.has(asset)) continue;
      const listing = catalog.listed?.[asset];
      const equity = isEquityAsset(asset, listing?.kind);
      const assetCategory: "crypto" | "stocks_etf" = equity
        ? "stocks_etf"
        : "crypto";
      if (category !== "all" && category !== assetCategory) continue;

      const blocked = snapshot.corporateActions?.blocked?.[asset] ?? [];
      if (blocked.includes("*")) continue;

      const fresh = this.collectFreshQuotesForAsset(asset, snapshot, blocked);
      if (fresh.length < 2) continue;
      const sym = displaySymbol(asset, listing?.symbol);

      for (const [longVenue, longQ] of fresh) {
        if (allowedExchanges && !allowedExchanges.has(longVenue)) continue;
        const longExec = EXECUTABLE_EXCHANGES.has(longVenue);
        if (executableOnly && !longExec) continue;
        const longFund = lookupLegFunding(
          fundingDoc,
          longVenue,
          longQ.instrument,
          nowMs
        );
        if (!longFund) continue;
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

          const legDeltaMs = Math.abs(longQ.time - shortQ.time);
          if (legDeltaMs > maxSkew) continue;
          if (!priceUnitsComparable(equity, longQ, shortQ, maxRatio)) continue;

          const minTopBook = Math.min(longQ.askUsdt, shortQ.bidUsdt);
          if (minTopBook < minBook) continue;

          const shortFund = lookupLegFunding(
            fundingDoc,
            shortVenue,
            shortQ.instrument,
            nowMs
          );
          if (!shortFund) continue;
          const hasHourly =
            longFund.interval_h === 1 || shortFund.interval_h === 1;
          const isClockMismatch = longFund.interval_h !== shortFund.interval_h;
          if (intervalFilter === "1h_involved" && !hasHourly) continue;
          if (intervalFilter === "clock_mismatch" && !isClockMismatch) continue;

          const grossPct = ((shortQ.bid - longQ.ask) / longQ.ask) * 100;
          if (grossPct < minGrossSpread) continue;

          const fundingEval = evaluatePairFunding(longFund, shortFund, grossPct);
          const net8hPct = fundingEval.net_funding_8h_equiv_pct;
          if (net8hPct === null || net8hPct < minNet8h) continue;
          if (excludeFundingTraps && fundingEval.is_funding_trap) continue;

          const bKey = `${asset}|${longVenue}|${longQ.instrument}|${shortVenue}|${shortQ.instrument}`;
          const bStats = baseline24h.get(bKey);
          const validSamples = bStats?.[1] ?? 0;
          const coverage24hPct = Math.min(
            100,
            (validSamples / expectedSamples24h) * 100
          );
          if (coverage24hPct < minCov) continue;

          const estFeePct = estimateRoundtripFeePct(longVenue, shortVenue);
          const breakevenHours = calcBreakevenHoldHours(
            grossPct,
            estFeePct,
            net8hPct
          );
          if (breakevenHours === null || breakevenHours > maxBreakevenHours)
            continue;

          const hist24hMeanPct = bStats ? round4(bStats[0] / 100) : null;
          const shortQuoteCurr = shortQ.quoteCurrency ?? "USDT";
          const botExecutable = longExec && shortExec;
          const riskFlags: string[] = [];
          if (fundingEval.is_funding_trap) riskFlags.push("FUNDING_TRAP");
          if (grossPct < 0) riskFlags.push("NEGATIVE_ENTRY_SPREAD");
          if (
            longFund.interval_h !== shortFund.interval_h
          ) {
            riskFlags.push("MIXED_FUNDING_INTERVALS");
          }
          if (coverage24hPct < 85) riskFlags.push("LOW_COVERAGE");
          if (minTopBook < 1000) riskFlags.push("THIN_TOP_BOOK");
          if (legDeltaMs > 3000) riskFlags.push("WIDE_LEG_DELTA");
          if (equity && asset.startsWith("US.") && equityOffHours)
            riskFlags.push("EQUITY_OFF_HOURS");

          if (hasHourly) hourlyInvolvedCount += 1;
          if (isClockMismatch) clockMismatchCount += 1;

          candidates.push({
            pair_id: `${asset}:${longVenue}|${longQ.instrument}->${shortVenue}|${shortQ.instrument}`,
            asset,
            symbol: sym,
            category: assetCategory,
            long_leg: {
              exchange: longVenue,
              contract: longQ.instrument,
              quote: longQuoteCurr,
              ask1: round6(longQ.ask),
              ask1_usdt: round4(longQ.askUsdt),
              default_taker_bps: DEFAULT_TAKER_BPS[longVenue],
              funding_rate_pct: longFund.rate_pct,
              funding_interval_h: longFund.interval_h,
              next_funding_mins: longFund.next_settlement_mins,
              quote_ts_ms: longQ.time,
              quote_age_ms: Math.max(0, nowMs - longQ.time),
            },
            short_leg: {
              exchange: shortVenue,
              contract: shortQ.instrument,
              quote: shortQuoteCurr,
              bid1: round6(shortQ.bid),
              bid1_usdt: round4(shortQ.bidUsdt),
              default_taker_bps: DEFAULT_TAKER_BPS[shortVenue],
              funding_rate_pct: shortFund.rate_pct,
              funding_interval_h: shortFund.interval_h,
              next_funding_mins: shortFund.next_settlement_mins,
              quote_ts_ms: shortQ.time,
              quote_age_ms: Math.max(0, nowMs - shortQ.time),
            },
            net_funding_8h_equiv_pct: net8hPct,
            imminent_45m_net_funding_pct:
              fundingEval.imminent_45m_net_funding_pct,
            annualized_carry_apr_pct: annualizedCarryAprPct(net8hPct),
            gross_open_spread_pct: round4(grossPct),
            hist_24h_mean_pct: hist24hMeanPct,
            est_roundtrip_fee_pct: estFeePct,
            breakeven_hold_hours: breakevenHours,
            coverage_24h_pct: round4(coverage24hPct),
            min_top_book_usdt: round4(minTopBook),
            leg_delta_ms: legDeltaMs,
            bot_executable: botExecutable,
            risk_flags: riskFlags,
            chart_url: this.chartUrl(sym, {
              longVenue,
              longContract: longQ.instrument,
              shortVenue,
              shortContract: shortQ.instrument,
              range: "24h",
            }),
          });
        }
      }
    }

    candidates.sort((a, b) => {
      if (sortBy === "fast_breakeven_asc") {
        const diff =
          (a.breakeven_hold_hours ?? Infinity) -
          (b.breakeven_hold_hours ?? Infinity);
        if (Math.abs(diff) > 1e-6) return diff;
        return b.annualized_carry_apr_pct - a.annualized_carry_apr_pct;
      }
      if (sortBy === "top_book_desc") {
        return b.min_top_book_usdt - a.min_top_book_usdt;
      }
      const aprDiff = b.annualized_carry_apr_pct - a.annualized_carry_apr_pct;
      if (Math.abs(aprDiff) > 1e-6) return aprDiff;
      return b.gross_open_spread_pct - a.gross_open_spread_pct;
    });

    return {
      tier: this.apiKey ? "pro_realtime" : "free_cached",
      snapshot_ts_ms: snapshot.updatedAt || snapshot.serverTime,
      funding_updated_ts_ms: fundingDoc.updatedAt,
      market_summary: {
        funding_venues_online: fundingDoc.venueCount,
        funding_contracts_tracked: fundingDoc.contractCount,
        matched_carry_pairs_total: candidates.length,
        clock_asymmetry_summary: {
          filter_applied: intervalFilter,
          hourly_1h_involved_pairs: hourlyInvolvedCount,
          cross_clock_mismatch_pairs: clockMismatchCount,
        },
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
        `Asset '${symbolOrAsset}' not found on MarsEdge. Try ticker like 'BTC', 'ETH', 'NVDA', 'AAPL', or 'US.NVDA'.`
      );
    }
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

    const { asset, symbol } = await this.resolveSingleAsset(
      params.symbol,
      longEx,
      shortEx
    );

    const [snapshot, catalog, baselineMap, fundingDoc] = await Promise.all([
      this.getMarket(),
      this.getCatalog(),
      this.getBaselineMap(window),
      this.getFunding(),
    ]);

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
    const catalogContracts = catalog.listed?.[asset]?.contracts ?? [];
    const findCatInst = (venue: ExchangeId): string | undefined => {
      const hit = catalogContracts.find((c) => c[0] === venue && c[1]);
      return hit ? hit[1] : undefined;
    };
    const resolvedLongContract =
      params.long_contract || liveLong?.instrument || findCatInst(longEx);
    const resolvedShortContract =
      params.short_contract || liveShort?.instrument || findCatInst(shortEx);

    const longParam = resolvedLongContract
      ? `${longEx}|${resolvedLongContract}`
      : longEx;
    const shortParam = resolvedShortContract
      ? `${shortEx}|${resolvedShortContract}`
      : shortEx;

    const qs = new URLSearchParams({
      asset,
      long: longParam,
      short: shortParam,
      range: window,
      threshold: thresholdBpsStr,
    });

    const raw = await this.fetchJson<RawHistoryResponse>(
      `/history?${qs.toString()}`,
      30_000,
      4
    );
    const buckets = Array.isArray(raw?.buckets) ? raw.buckets : [];
    const events = Array.isArray(raw?.events) ? raw.events : [];
    const rawToMs =
      typeof raw?.toMs === "number" ? raw.toMs : snapshot.serverTime || Date.now();

    const expectedSamples = WINDOW_TO_HOURS[window] * 3600;
    let validSamples = 0;
    let weightedSumPct = 0;
    let minPct = Infinity;
    let maxPct = -Infinity;
    const weightedPoints: Array<{ pct: number; weight: number }> = [];

    for (const b of buckets) {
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

    const exactKey =
      resolvedLongContract && resolvedShortContract
        ? `${asset}|${longEx}|${resolvedLongContract}|${shortEx}|${resolvedShortContract}`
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

    const nowMs = snapshot.serverTime || Date.now();
    const longFund = resolvedLongContract
      ? lookupLegFunding(fundingDoc, longEx, resolvedLongContract, nowMs)
      : null;
    const shortFund = resolvedShortContract
      ? lookupLegFunding(fundingDoc, shortEx, resolvedShortContract, nowMs)
      : null;
    const fundingEval = evaluatePairFunding(
      longFund,
      shortFund,
      liveSpreadPct !== null ? liveSpreadPct - meanPct : null
    );

    const qualifyingEpisodes = events[0]?.totalEvents ?? 0;
    const longestSecs = events[0]?.longestSeconds ?? 0;
    const topDurations = events.map((e) => e.seconds).sort((a, b) => a - b);
    const medianTopDurationSecs =
      topDurations.length > 0
        ? topDurations[Math.floor(topDurations.length / 2)]
        : 0;
    const revertedTopCount = events.filter(
      (e) => e.endMs < rawToMs - 5000
    ).length;

    const canonicalLongParam = resolvedLongContract
      ? `${longEx}|${resolvedLongContract}`
      : longParam;
    const canonicalShortParam = resolvedShortContract
      ? `${shortEx}|${resolvedShortContract}`
      : shortParam;

    return {
      pair_id: `${asset}:${canonicalLongParam}->${canonicalShortParam}`,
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
      funding_snapshot: {
        long_leg: longFund
          ? {
              rate_pct: longFund.rate_pct,
              interval_h: longFund.interval_h,
              next_settlement_mins: longFund.next_settlement_mins,
            }
          : null,
        short_leg: shortFund
          ? {
              rate_pct: shortFund.rate_pct,
              interval_h: shortFund.interval_h,
              next_settlement_mins: shortFund.next_settlement_mins,
            }
          : null,
        net_funding_8h_equiv_pct: fundingEval.net_funding_8h_equiv_pct,
        annualized_carry_apr_pct:
          fundingEval.net_funding_8h_equiv_pct !== null
            ? annualizedCarryAprPct(fundingEval.net_funding_8h_equiv_pct)
            : null,
        imminent_45m_net_funding_pct: fundingEval.imminent_45m_net_funding_pct,
        is_funding_trap: fundingEval.is_funding_trap,
        trap_reason: fundingEval.trap_reason,
      },
      reversion_stats: {
        event_threshold_pct: actualThresholdPct,
        qualifying_episodes: qualifyingEpisodes,
        top_sample_count: events.length,
        top_sample_reverted_count: revertedTopCount,
        median_top_event_duration_secs: medianTopDurationSecs,
        longest_duration_secs: longestSecs,
      },
      top_events: events.slice(0, 5).map((e) => ({
        start_ts_ms: e.startMs,
        duration_secs: e.seconds,
        peak_spread_pct: round4(e.peakBps / 100),
        peak_min_book_usdt: round4(e.notional),
        peak_leg_delta_ms: e.skewMs,
        reverted: e.endMs < rawToMs - 5000,
      })),
      chart_url: this.chartUrl(symbol, {
        longVenue: longEx,
        longContract: resolvedLongContract,
        shortVenue: shortEx,
        shortContract: resolvedShortContract,
        range: window,
      }),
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
    const { asset, symbol, equity } = await this.resolveSingleAsset(
      params.symbol,
      longEx,
      shortEx
    );

    const [snapshot, baseline24h, fundingDoc] = await Promise.all([
      this.getMarket(),
      this.getBaselineMap("24h"),
      this.getFunding(),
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

    const nowMs = snapshot.serverTime || Date.now();
    const entrySpreadPct = ((shortQ.bid - longQ.ask) / longQ.ask) * 100;
    const bKey = `${asset}|${longEx}|${longQ.instrument}|${shortEx}|${shortQ.instrument}`;
    const bStats = baseline24h.get(bKey);
    const mean24hPct = bStats ? bStats[0] / 100 : 0;
    const coverage24hPct = bStats
      ? Math.min(100, (bStats[1] / (24 * 3600)) * 100)
      : 0;

    const exitSpreadPct = params.target_exit_spread_pct ?? mean24hPct;
    const perLeg = params.per_leg_usdt;
    const leverage = Math.min(20, Math.max(1, params.leverage ?? 2));
    const expectedHoldingMins = params.expected_holding_mins ?? 60;

    const longBps = params.long_fee_bps ?? DEFAULT_TAKER_BPS[longEx];
    const shortBps = params.short_fee_bps ?? DEFAULT_TAKER_BPS[shortEx];

    const grossCapturePct = entrySpreadPct - exitSpreadPct;
    const grossCaptureUsdt = perLeg * (grossCapturePct / 100);
    const exchangeFees4Legs = perLeg * ((2 * (longBps + shortBps)) / 10_000);
    const marsedgeTokenFee = calcMarsEdgeTokenFee(perLeg, 4);

    const minTopBook = Math.min(longQ.askUsdt, shortQ.bidUsdt);
    let estimatedSlippage = 0;
    if (perLeg > minTopBook * 0.5) {
      const ratio = perLeg / Math.max(minTopBook, 1);
      estimatedSlippage = perLeg * 0.0004 * ratio;
    }

    const longFund = lookupLegFunding(
      fundingDoc,
      longEx,
      longQ.instrument,
      nowMs
    );
    const shortFund = lookupLegFunding(
      fundingDoc,
      shortEx,
      shortQ.instrument,
      nowMs
    );
    const fundingEval = evaluatePairFunding(
      longFund,
      shortFund,
      grossCapturePct
    );
    const holdingFunding = projectHoldingFunding(
      longFund,
      shortFund,
      expectedHoldingMins,
      perLeg,
      nowMs
    );

    const totalTradingCostsUsdt =
      exchangeFees4Legs + estimatedSlippage + marsedgeTokenFee;
    const netBeforeFundingUsdt = grossCaptureUsdt - totalTradingCostsUsdt;
    const netPnlUsdt =
      netBeforeFundingUsdt + holdingFunding.projected_funding_net_usdt;
    const netRoiPct = (netPnlUsdt / perLeg) * 100;
    const totalMarginDeployedUsdt = (2 * perLeg) / leverage;
    const expectedNetRoePct =
      totalMarginDeployedUsdt > 0
        ? (netPnlUsdt / totalMarginDeployedUsdt) * 100
        : 0;
    const estSingleLegLiqMovePct = Math.max(0, (1 / leverage - 0.01) * 100);
    const spotPerpMarginUsdt = perLeg * (1 + 1 / leverage);
    const spotPerpEstFeeUsdt = perLeg * 0.003;
    const feeSavingVsSpotPerpUsdt = spotPerpEstFeeUsdt - exchangeFees4Legs;
    const breakevenExitSpreadPct =
      entrySpreadPct -
      ((totalTradingCostsUsdt - holdingFunding.projected_funding_net_usdt) /
        perLeg) *
        100;

    const riskFlags: string[] = [];
    if (
      fundingEval.is_funding_trap ||
      holdingFunding.projected_funding_net_pct <= -0.15
    ) {
      riskFlags.push("FUNDING_TRAP");
    }
    if (coverage24hPct < 85) riskFlags.push("LOW_COVERAGE");
    if (minTopBook < perLeg * 2) riskFlags.push("THIN_TOP_BOOK");
    if (Math.abs(longQ.time - shortQ.time) > 3000)
      riskFlags.push("WIDE_LEG_DELTA");
    if (equity && asset.startsWith("US.") && isUsEquityOffHours(nowMs))
      riskFlags.push("EQUITY_OFF_HOURS");
    if (
      !EXECUTABLE_EXCHANGES.has(longEx) ||
      !EXECUTABLE_EXCHANGES.has(shortEx)
    ) {
      riskFlags.push("DISCOVERY_ONLY_VENUE");
    }

    let verdict:
      | "ACTIONABLE"
      | "MARGINAL_EDGE"
      | "FUNDING_TRAP"
      | "UNPROFITABLE_AFTER_FEES";
    let verdictReason: string;
    if (
      netPnlUsdt <= 0 &&
      (riskFlags.includes("FUNDING_TRAP") || netBeforeFundingUsdt > 0)
    ) {
      verdict = "FUNDING_TRAP";
      verdictReason =
        fundingEval.trap_reason ||
        `Adverse funding (${holdingFunding.projected_funding_net_usdt} USDT over ${holdingFunding.expected_holding_mins}m) wipes out after-fee orderbook spread profit (+${round4(netBeforeFundingUsdt)} USDT).`;
    } else if (netPnlUsdt <= 0) {
      verdict = "UNPROFITABLE_AFTER_FEES";
      verdictReason = `4-leg fees & slippage (${round4(totalTradingCostsUsdt)} USDT) exceed expected gross spread capture (${round4(grossCaptureUsdt)} USDT).`;
    } else if (
      riskFlags.includes("FUNDING_TRAP") ||
      riskFlags.includes("LOW_COVERAGE") ||
      riskFlags.includes("THIN_TOP_BOOK") ||
      netRoiPct < 0.05
    ) {
      verdict = "MARGINAL_EDGE";
      verdictReason = `Positive net PnL (+${round4(netPnlUsdt)} USDT / +${round4(netRoiPct)}%), but flagged with [${riskFlags.join(", ") || "TIGHT_MARGIN"}]${fundingEval.trap_reason ? ` — ${fundingEval.trap_reason}` : ""}.`;
    } else {
      verdict = "ACTIONABLE";
      verdictReason = `Clean net edge (+${round4(netPnlUsdt)} USDT / +${round4(netRoiPct)}% per leg notional, including ${holdingFunding.projected_funding_net_usdt >= 0 ? "+" : ""}${holdingFunding.projected_funding_net_usdt} USDT projected funding over ${holdingFunding.expected_holding_mins}m) with ${round4(coverage24hPct)}% 24h coverage and ${round4(minTopBook)} USDT top-of-book depth.`;
    }

    return {
      pair_id: `${asset}:${longEx}|${longQ.instrument}->${shortEx}|${shortQ.instrument}`,
      snapshot_ts_ms: nowMs,
      long_quote_ts_ms: longQ.time,
      short_quote_ts_ms: shortQ.time,
      long_quote_age_ms: Math.max(0, nowMs - longQ.time),
      short_quote_age_ms: Math.max(0, nowMs - shortQ.time),
      leg_delta_ms: Math.abs(longQ.time - shortQ.time),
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
        projected_funding_net_usdt: holdingFunding.projected_funding_net_usdt,
      },
      funding_projection: {
        expected_holding_mins: holdingFunding.expected_holding_mins,
        long_leg_funding: longFund
          ? {
              rate_pct: longFund.rate_pct,
              interval_h: longFund.interval_h,
              next_settlement_mins: longFund.next_settlement_mins,
              settlements_crossed: holdingFunding.long_settlements,
            }
          : null,
        short_leg_funding: shortFund
          ? {
              rate_pct: shortFund.rate_pct,
              interval_h: shortFund.interval_h,
              next_settlement_mins: shortFund.next_settlement_mins,
              settlements_crossed: holdingFunding.short_settlements,
            }
          : null,
        net_funding_8h_equiv_pct: holdingFunding.net_funding_8h_equiv_pct,
        projected_funding_net_pct: holdingFunding.projected_funding_net_pct,
        projected_funding_net_usdt: holdingFunding.projected_funding_net_usdt,
        imminent_45m_trap: fundingEval.is_funding_trap,
        trap_reason: fundingEval.trap_reason,
      },
      expected_net_pnl_usdt: round4(netPnlUsdt),
      expected_net_roi_pct: round4(netRoiPct),
      capital_efficiency: {
        per_leg_leverage: round4(leverage),
        total_margin_deployed_usdt: round4(totalMarginDeployedUsdt),
        expected_net_roe_pct: round4(expectedNetRoePct),
        est_single_leg_liq_move_pct: round4(estSingleLegLiqMovePct),
        spot_perp_cash_and_carry_comparison: {
          spot_perp_margin_usdt: round4(spotPerpMarginUsdt),
          spot_perp_est_4leg_fee_usdt: round4(spotPerpEstFeeUsdt),
          fee_saving_vs_spot_perp_usdt: round4(feeSavingVsSpotPerpUsdt),
        },
      },
      breakeven_exit_spread_pct: round4(breakevenExitSpreadPct),
      risk_flags: riskFlags,
      scope_note:
        "Combines 1s L1 orderbook spread, 4-leg fees, top-of-book depth slippage, and discrete funding settlements over expected_holding_mins (assuming current funding rates persist).",
      chart_url: this.chartUrl(symbol, {
        longVenue: longEx,
        longContract: longQ.instrument,
        shortVenue: shortEx,
        shortContract: shortQ.instrument,
        range: "24h",
      }),
    };
  }
}
