export const EXCHANGE_IDS = [
  "binance",
  "okx",
  "bybit",
  "bitget",
  "gate",
  "kucoin",
  "mexc",
  "htx",
  "hyperliquid",
  "lighter",
  "lighter_rh",
  "aster",
  "arcus",
  "polymarket",
  "kalshi",
] as const;

export type ExchangeId = (typeof EXCHANGE_IDS)[number];

export const EXECUTABLE_EXCHANGES: ReadonlySet<ExchangeId> = new Set([
  "binance",
  "okx",
  "bybit",
  "bitget",
  "gate",
  "kucoin",
  "mexc",
  "htx",
  "hyperliquid",
  "lighter",
  "lighter_rh",
  "aster",
  "arcus",
]);

export const MEAN_WINDOWS = ["1h", "4h", "12h", "24h", "7d", "30d"] as const;
export type MeanWindow = (typeof MEAN_WINDOWS)[number];

export const WINDOW_TO_HOURS: Record<MeanWindow, number> = {
  "1h": 1,
  "4h": 4,
  "12h": 12,
  "24h": 24,
  "7d": 168,
  "30d": 720,
};

export const HISTORY_THRESHOLDS_BPS = [1, 2, 5, 10, 25, 50, 100, 200] as const;

export interface RawMarketQuote {
  instrument: string;
  bid: number;
  ask: number;
  bidUsdt: number;
  askUsdt: number;
  time: number;
  receivedAt: number;
  expiresAt: number;
  nativeBid?: number;
  nativeAsk?: number;
  quoteCurrency?: string;
  settlementCurrency?: string;
  rateToUsdt?: number;
  priceUnit?: number;
}

export interface RawMarketSnapshot {
  serverTime: number;
  updatedAt: number;
  pollSeconds: number;
  retentionDays: number;
  quoteMaxAgeMs: number;
  pairMaxSkewMs: number;
  catalogVersion: number;
  corporateActions?: {
    version: string;
    maxPriceRatio: number;
    blocked?: Record<string, string[]>;
    affected?: string[];
  };
  venues: Array<{
    id: string;
    name: string;
    sampledAt: number;
    count: number;
    expected: number;
  }>;
  assets: Record<string, Record<string, RawMarketQuote>>;
  variants?: Record<string, Record<string, RawMarketQuote[]>>;
}

export interface RawCatalogListing {
  symbol: string;
  name: string;
  kind: string;
  venues: string[];
  contracts?: Array<[string, string, string?, string?]>;
}

export interface RawCatalogResponse {
  catalogVersion: number;
  venues: Array<{ id: string; name: string }>;
  listed: Record<string, RawCatalogListing>;
}

export interface RawBaselineResponse {
  asOf: number;
  hours: number;
  corporateActionsVersion: string;
  /** [asset, longVenue, longInstrument, shortVenue, shortInstrument, meanBps, validSamples] */
  routes: Array<[string, string, string, string, string, number, number]>;
}

/** [rateBps, intervalHours, nextFundingMs] */
export type RawFundingTuple = [number, number, number];

export interface RawFundingResponse {
  updatedAt: number;
  venueCount: number;
  contractCount: number;
  venues: Record<string, Record<string, RawFundingTuple>>;
}

export interface LegFundingInfo {
  /** Per-settlement funding rate in % (+0.01 = +1 bps; positive => Long pays Short) */
  rate_pct: number;
  /** Settlement interval in hours (e.g. 1, 4, 8) */
  interval_h: number;
  /** Minutes remaining until the next funding settlement (>= 0) */
  next_settlement_mins: number;
  /** Epoch timestamp (ms) of the next funding settlement */
  next_funding_ts_ms: number;
}

export interface PairFundingEvaluation {
  long_funding: LegFundingInfo | null;
  short_funding: LegFundingInfo | null;
  /** Normalized 8-hour equivalent net funding carry % for Long A + Short B (+ earns, - pays) */
  net_funding_8h_equiv_pct: number | null;
  /** Expected net funding % settling within the next 45 minutes (- means adverse imminent payout) */
  imminent_45m_net_funding_pct: number;
  /** True when imminent (<= 45m) adverse funding <= -0.15% (-15 bps) or wipes out >= 50% of edge */
  is_funding_trap: boolean;
  trap_reason: string | null;
}

export interface RawHistoryBucket {
  time: number;
  lowBps: number;
  highBps: number;
  lastBps: number;
  samples: number;
  firstMs: number;
  lastMs: number;
  peakMs: number;
}

export interface RawHistoryEvent {
  startMs: number;
  endMs: number;
  seconds: number;
  peakBps: number;
  peakMs: number;
  notional: number;
  skewMs: number;
  totalEvents: number;
  longestSeconds: number;
}

export interface RawHistoryResponse {
  fromMs: number;
  toMs: number;
  bucketMs: number;
  buckets: RawHistoryBucket[];
  events: RawHistoryEvent[];
  skewMs: number;
  corporateActionExcluded: boolean;
}

export interface SpreadOpportunity {
  pair_id: string;
  asset: string;
  symbol: string;
  category: "crypto" | "stocks_etf";
  long_leg: {
    exchange: ExchangeId;
    contract: string;
    quote: string;
    ask1: number;
    ask1_usdt: number;
    default_taker_bps: number;
    funding_rate_pct: number | null;
    funding_interval_h: number | null;
    next_funding_mins: number | null;
    quote_ts_ms: number;
    quote_age_ms: number;
  };
  short_leg: {
    exchange: ExchangeId;
    contract: string;
    quote: string;
    bid1: number;
    bid1_usdt: number;
    default_taker_bps: number;
    funding_rate_pct: number | null;
    funding_interval_h: number | null;
    next_funding_mins: number | null;
    quote_ts_ms: number;
    quote_age_ms: number;
  };
  gross_open_spread_pct: number;
  hist_mean_pct: number | null;
  deviation_pct: number | null;
  est_roundtrip_fee_pct: number;
  net_funding_8h_equiv_pct: number | null;
  imminent_45m_net_funding_pct: number;
  coverage_pct: number;
  valid_samples: number;
  min_top_book_usdt: number;
  leg_delta_ms: number;
  bot_executable: boolean;
  risk_flags: string[];
  chart_url: string;
}

export interface FundingCarryOpportunity {
  pair_id: string;
  asset: string;
  symbol: string;
  category: "crypto" | "stocks_etf";
  long_leg: {
    exchange: ExchangeId;
    contract: string;
    quote: string;
    ask1: number;
    ask1_usdt: number;
    default_taker_bps: number;
    funding_rate_pct: number;
    funding_interval_h: number;
    next_funding_mins: number;
    quote_ts_ms: number;
    quote_age_ms: number;
  };
  short_leg: {
    exchange: ExchangeId;
    contract: string;
    quote: string;
    bid1: number;
    bid1_usdt: number;
    default_taker_bps: number;
    funding_rate_pct: number;
    funding_interval_h: number;
    next_funding_mins: number;
    quote_ts_ms: number;
    quote_age_ms: number;
  };
  net_funding_8h_equiv_pct: number;
  imminent_45m_net_funding_pct: number;
  annualized_carry_apr_pct: number;
  gross_open_spread_pct: number;
  hist_24h_mean_pct: number | null;
  est_roundtrip_fee_pct: number;
  breakeven_hold_hours: number | null;
  coverage_24h_pct: number;
  min_top_book_usdt: number;
  leg_delta_ms: number;
  bot_executable: boolean;
  risk_flags: string[];
  chart_url: string;
}
