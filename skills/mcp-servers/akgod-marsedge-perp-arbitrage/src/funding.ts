import { round4 } from "./fees.js";
import {
  LegFundingInfo,
  MeanWindow,
  PairFundingEvaluation,
  RawFundingResponse,
  RawFundingTuple,
} from "./types.js";

/** Window (minutes) within which an upcoming adverse funding timestamp is considered imminent. */
export const IMMINENT_FUNDING_WINDOW_MINS = 45;

/** Hard adverse imminent funding threshold in percentage points (0.15% = 15 bps). */
export const ADVERSE_FUNDING_TRAP_PCT = 0.15;

/** Minimum adverse imminent payout (0.05% = 5 bps) required to trigger the >=50% edge-erosion trap rule. */
export const MIN_EDGE_EROSION_TRAP_PCT = 0.05;

const HOUR_MS = 3_600_000;

const QUOTE_SUFFIX_RE =
  /(?:[-_](?:USDG|USDC|USDT|USD)(?:[-_]SWAP)?|USDTM|USDCM)$/i;

function resolveFundingTuple(
  venueMap: Record<string, RawFundingTuple>,
  instrument: string
): RawFundingTuple | undefined {
  if (venueMap[instrument]) return venueMap[instrument];
  const upper = instrument.toUpperCase();
  if (venueMap[upper]) return venueMap[upper];

  const stripped = upper.replace(QUOTE_SUFFIX_RE, "");
  if (stripped && stripped !== upper && venueMap[stripped]) {
    return venueMap[stripped];
  }

  for (const [k, v] of Object.entries(venueMap)) {
    const ku = k.toUpperCase();
    if (ku === upper || (stripped && ku === stripped)) {
      return v;
    }
  }
  return undefined;
}

/**
 * Resolve a single leg's funding rate tuple from `/funding` snapshot and roll
 * slightly-past timestamps forward by `intervalHours` so countdowns remain >= 0.
 */
export function lookupLegFunding(
  doc: RawFundingResponse | null | undefined,
  venue: string,
  instrument: string,
  nowMs = Date.now()
): LegFundingInfo | null {
  if (!doc || !doc.venues) return null;
  const venueMap = doc.venues[venue];
  if (!venueMap) return null;

  const tuple = resolveFundingTuple(venueMap, instrument);
  if (!Array.isArray(tuple) || tuple.length < 3) return null;

  const [rateBps, rawIntervalH, rawNextMs] = tuple;
  if (!Number.isFinite(rateBps)) return null;

  const intervalH =
    Number.isFinite(rawIntervalH) && rawIntervalH >= 1
      ? Math.round(rawIntervalH)
      : 8;
  const stepMs = intervalH * HOUR_MS;

  let nextTsMs =
    Number.isFinite(rawNextMs) && rawNextMs > 0
      ? rawNextMs
      : (Math.floor(nowMs / stepMs) + 1) * stepMs;

  if (nextTsMs <= nowMs) {
    const stepsBehind = Math.floor((nowMs - nextTsMs) / stepMs) + 1;
    nextTsMs += stepsBehind * stepMs;
  }

  const nextMins = Math.max(0, Math.round((nextTsMs - nowMs) / 60_000));

  return {
    rate_pct: round4(rateBps / 100),
    interval_h: intervalH,
    next_settlement_mins: nextMins,
    next_funding_ts_ms: nextTsMs,
  };
}

/**
 * Convert an 8-hour equivalent net funding carry percentage into simple annualized APR %.
 * (3 x 8-hour windows per day x 365 days = 1,095 intervals/year).
 */
export function annualizedCarryAprPct(net8hPct: number): number {
  return round4(net8hPct * 3 * 365);
}

/**
 * Compute continuous-equivalent hours of positive net funding carry required to recover
 * net 4-leg fee friction after accounting for live opening orderbook spread:
 * - Returns `0` when `grossOpenSpreadPct >= estRoundtripFeePct` (already net-positive at entry).
 * - Returns `null` when `net8hPct <= 0` and entry spread does not cover 4-leg fees.
 */
export function calcBreakevenHoldHours(
  grossOpenSpreadPct: number,
  estRoundtripFeePct: number,
  net8hPct: number
): number | null {
  const upfrontDeficitPct = estRoundtripFeePct - grossOpenSpreadPct;
  if (upfrontDeficitPct <= 0) return 0;
  if (!Number.isFinite(net8hPct) || net8hPct <= 0) return null;
  const hourlyCarryPct = net8hPct / 8;
  return round4(upfrontDeficitPct / hourlyCarryPct);
}

/**
 * Evaluate bilateral funding carry (normalized to 8h) and detect imminent (<= 45m)
 * adverse funding traps for a Long A + Short B perpetual pair.
 *
 * Sign convention:
 * - Positive `rate_pct > 0` means Long pays Short (`-rate_pct` on Long leg, `+rate_pct` on Short leg).
 * - Negative `rate_pct < 0` means Short pays Long (`+abs(rate_pct)` on Long leg, `-abs(rate_pct)` on Short leg).
 */
export function evaluatePairFunding(
  longFunding: LegFundingInfo | null,
  shortFunding: LegFundingInfo | null,
  referenceEdgePct?: number | null
): PairFundingEvaluation {
  let net8hPct: number | null = null;
  if (longFunding && shortFunding) {
    const long8h =
      -longFunding.rate_pct * (8 / Math.max(1, longFunding.interval_h));
    const short8h =
      shortFunding.rate_pct * (8 / Math.max(1, shortFunding.interval_h));
    net8hPct = round4(long8h + short8h);
  }

  let imminentNetPct = 0;
  const imminentParts: string[] = [];

  if (
    longFunding &&
    longFunding.next_settlement_mins <= IMMINENT_FUNDING_WINDOW_MINS
  ) {
    const longCashflow = -longFunding.rate_pct;
    imminentNetPct += longCashflow;
    if (longCashflow < 0) {
      imminentParts.push(
        `Long pays ${round4(Math.abs(longCashflow))}% in ${longFunding.next_settlement_mins}m`
      );
    }
  }

  if (
    shortFunding &&
    shortFunding.next_settlement_mins <= IMMINENT_FUNDING_WINDOW_MINS
  ) {
    const shortCashflow = shortFunding.rate_pct;
    imminentNetPct += shortCashflow;
    if (shortCashflow < 0) {
      imminentParts.push(
        `Short pays ${round4(Math.abs(shortCashflow))}% in ${shortFunding.next_settlement_mins}m`
      );
    }
  }

  imminentNetPct = round4(imminentNetPct);

  const hardTrap = imminentNetPct <= -ADVERSE_FUNDING_TRAP_PCT;
  const edgeErosionTrap =
    imminentNetPct <= -MIN_EDGE_EROSION_TRAP_PCT &&
    typeof referenceEdgePct === "number" &&
    referenceEdgePct > 0 &&
    Math.abs(imminentNetPct) >= referenceEdgePct * 0.5;

  const isTrap = hardTrap || edgeErosionTrap;
  let trapReason: string | null = null;
  if (isTrap) {
    const detail = imminentParts.length
      ? ` (${imminentParts.join("; ")})`
      : "";
    trapReason = hardTrap
      ? `Imminent adverse funding ${imminentNetPct}% within ${IMMINENT_FUNDING_WINDOW_MINS}m exceeds -${ADVERSE_FUNDING_TRAP_PCT}% safety ceiling${detail}.`
      : `Imminent adverse funding ${imminentNetPct}% within ${IMMINENT_FUNDING_WINDOW_MINS}m erodes >=50% of spread edge (${round4(referenceEdgePct ?? 0)}%)${detail}.`;
  }

  return {
    long_funding: longFunding,
    short_funding: shortFunding,
    net_funding_8h_equiv_pct: net8hPct,
    imminent_45m_net_funding_pct: imminentNetPct,
    is_funding_trap: isTrap,
    trap_reason: trapReason,
  };
}

export interface HoldingFundingProjection {
  expected_holding_mins: number;
  long_settlements: number;
  short_settlements: number;
  projected_funding_net_pct: number;
  projected_funding_net_usdt: number;
  net_funding_8h_equiv_pct: number | null;
}

function countSettlementsInHorizon(
  leg: LegFundingInfo | null,
  horizonMs: number
): number {
  if (!leg || horizonMs < leg.next_funding_ts_ms) return 0;
  const stepMs = Math.max(1, leg.interval_h) * HOUR_MS;
  return 1 + Math.floor((horizonMs - leg.next_funding_ts_ms) / stepMs);
}

/**
 * Project discrete funding settlements crossed during `[nowMs, nowMs + expectedHoldingMins]`
 * assuming current per-leg funding rates persist across the holding horizon.
 */
export function projectHoldingFunding(
  longFunding: LegFundingInfo | null,
  shortFunding: LegFundingInfo | null,
  expectedHoldingMins: number,
  perLegUsdt: number,
  nowMs = Date.now()
): HoldingFundingProjection {
  const cleanMins = Math.max(0, Math.round(expectedHoldingMins));
  const horizonMs = nowMs + cleanMins * 60_000;

  const longSettlements =
    cleanMins > 0 ? countSettlementsInHorizon(longFunding, horizonMs) : 0;
  const shortSettlements =
    cleanMins > 0 ? countSettlementsInHorizon(shortFunding, horizonMs) : 0;

  const longNetPct = longFunding
    ? longSettlements * -longFunding.rate_pct
    : 0;
  const shortNetPct = shortFunding
    ? shortSettlements * shortFunding.rate_pct
    : 0;
  const totalNetPct = round4(longNetPct + shortNetPct);
  const totalNetUsdt = round4(perLegUsdt * (totalNetPct / 100));

  let net8hPct: number | null = null;
  if (longFunding && shortFunding) {
    net8hPct = round4(
      -longFunding.rate_pct * (8 / Math.max(1, longFunding.interval_h)) +
        shortFunding.rate_pct * (8 / Math.max(1, shortFunding.interval_h))
    );
  }

  return {
    expected_holding_mins: cleanMins,
    long_settlements: longSettlements,
    short_settlements: shortSettlements,
    projected_funding_net_pct: totalNetPct,
    projected_funding_net_usdt: totalNetUsdt,
    net_funding_8h_equiv_pct: net8hPct,
  };
}

export interface ChartDeepLinkOptions {
  webUrl: string;
  lang: "en" | "zh";
  symbol: string;
  longVenue?: string;
  longContract?: string;
  shortVenue?: string;
  shortContract?: string;
  range?: MeanWindow;
}

/**
 * Build an exact pair deep link that auto-opens the historical spread & reversion modal
 * on `marsedge.vip` (`?asset=NVDA&long=hyperliquid|xyz:NVDA&short=lighter|NVDA-USDC&range=24h#board`).
 */
export function buildPairChartUrl(opts: ChartDeepLinkOptions): string {
  const base = opts.webUrl.replace(/\/+$/, "");
  const prefix = opts.lang === "zh" ? "/spread/" : "/en/spread/";
  const params = new URLSearchParams();
  params.set("asset", opts.symbol);
  if (
    opts.longVenue &&
    opts.longContract &&
    opts.shortVenue &&
    opts.shortContract
  ) {
    params.set("long", `${opts.longVenue}|${opts.longContract}`);
    params.set("short", `${opts.shortVenue}|${opts.shortContract}`);
  }
  if (opts.range) {
    params.set("range", opts.range);
  }
  return `${base}${prefix}?${params.toString()}#board`;
}
