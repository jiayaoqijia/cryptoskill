import { EXCHANGE_IDS, ExchangeId } from "./types.js";

/**
 * Standard public tier-0 taker fees in basis points (1 bps = 0.01%).
 * Users with VIP tiers can override fees in marsedge_simulate_net_pnl.
 */
export const DEFAULT_TAKER_BPS: Record<ExchangeId, number> = {
  binance: 5.0,
  okx: 5.0,
  bybit: 5.5,
  bitget: 6.0,
  gate: 5.0,
  kucoin: 6.0,
  mexc: 2.0,
  htx: 5.0,
  hyperliquid: 4.5,
  lighter: 0.0,
  lighter_rh: 0.0,
  aster: 3.5,
  arcus: 4.0,
  polymarket: 5.0,
  kalshi: 7.0,
};

/** MarsEdge Bot charges 0.002% (0.2 bps) per verified executed leg volume. */
export const MARSEDGE_FEE_PER_LEG_RATE = 0.00002;
export const MARSEDGE_ROUNDTRIP_PCT = 0.008; // 4 legs * 0.002%

const ALIAS_MAP: Record<string, ExchangeId> = {
  polymarket_perps: "polymarket",
  kalshi_perps: "kalshi",
  lighter_robinhood: "lighter_rh",
};

const VALID_SET = new Set<string>(EXCHANGE_IDS);

export function normalizeExchangeId(raw: string): ExchangeId {
  const cleaned = raw.trim().toLowerCase();
  if (ALIAS_MAP[cleaned]) return ALIAS_MAP[cleaned];
  if (VALID_SET.has(cleaned)) return cleaned as ExchangeId;
  throw new Error(
    `Unknown exchange '${raw}'. Supported venues: ${EXCHANGE_IDS.join(", ")}`
  );
}

/**
 * Baseline 4-leg round-trip percentage cost:
 * 2 * (longTakerPct + shortTakerPct) + 0.008% MarsEdge Token fee.
 */
export function estimateRoundtripFeePct(
  longExchange: ExchangeId,
  shortExchange: ExchangeId,
  longFeeBpsOverride?: number,
  shortFeeBpsOverride?: number
): number {
  const longBps = longFeeBpsOverride ?? DEFAULT_TAKER_BPS[longExchange];
  const shortBps = shortFeeBpsOverride ?? DEFAULT_TAKER_BPS[shortExchange];
  // Open (long + short) + Close (long + short) = 2x each venue's single-fill fee.
  const exchangeRoundtripPct = (2 * (longBps + shortBps)) / 100;
  return round6(exchangeRoundtripPct + MARSEDGE_ROUNDTRIP_PCT);
}

/**
 * MarsEdge Token deduction for a 4-leg round trip, rounded up to 0.000001.
 */
export function calcMarsEdgeTokenFee(perLegUsdt: number, legs = 4): number {
  const raw = perLegUsdt * legs * MARSEDGE_FEE_PER_LEG_RATE;
  return Math.ceil(raw * 1_000_000 - 1e-12) / 1_000_000;
}

export function round4(value: number): number {
  return Math.round(value * 10_000) / 10_000;
}

export function round6(value: number): number {
  return Math.round(value * 1_000_000) / 1_000_000;
}
