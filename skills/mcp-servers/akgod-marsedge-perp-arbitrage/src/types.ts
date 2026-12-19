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
  };
  short_leg: {
    exchange: ExchangeId;
    contract: string;
    quote: string;
    bid1: number;
    bid1_usdt: number;
    default_taker_bps: number;
  };
  gross_open_spread_pct: number;
  hist_mean_pct: number | null;
  deviation_pct: number | null;
  est_roundtrip_fee_pct: number;
  coverage_pct: number;
  valid_samples: number;
  min_top_book_usdt: number;
  leg_delta_ms: number;
  bot_executable: boolean;
  risk_flags: string[];
  chart_url: string;
}
