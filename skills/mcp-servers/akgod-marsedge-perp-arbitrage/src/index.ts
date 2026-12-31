#!/usr/bin/env node
import { readFileSync, realpathSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { MarsEdgeBotClient } from "./botClient.js";
import { MarsEdgeCloudClient } from "./cloudClient.js";
import { DEFAULT_TAKER_BPS } from "./fees.js";
import { EXECUTABLE_EXCHANGES, EXCHANGE_IDS, MEAN_WINDOWS } from "./types.js";

export const VERSION = "1.2.0";

export const cloud = new MarsEdgeCloudClient();
const bot = new MarsEdgeBotClient();

const MODULE_DIR = dirname(fileURLToPath(import.meta.url));

function loadBundledSkillMarkdown(): string {
  try {
    return readFileSync(resolve(MODULE_DIR, "..", "SKILL.md"), "utf-8");
  } catch {
    return "# MarsEdge Perpetual Arbitrage Skill\nSee https://marsedge.vip/SKILL.md for the full 5-gate spread & funding-trap checklist.";
  }
}

export function buildVenueFeeScheduleDoc() {
  return {
    version: VERSION,
    marsedge_bot_service_fee_bps_per_leg: 0.2,
    marsedge_bot_roundtrip_4leg_pct: 0.008,
    venues: EXCHANGE_IDS.map((id) => ({
      exchange: id,
      default_tier0_taker_bps: DEFAULT_TAKER_BPS[id],
      bot_executable: EXECUTABLE_EXCHANGES.has(id),
    })),
    notes:
      "Round-trip 4-leg fee % = 2 * (long_taker_bps + short_taker_bps) / 100 + 0.008%. Override per-venue VIP fees in marsedge_simulate_net_pnl via long_fee_bps and short_fee_bps.",
  };
}

function jsonContent(data: unknown) {
  return {
    content: [
      {
        type: "text" as const,
        text: JSON.stringify(data, null, 2),
      },
    ],
  };
}

function errorContent(err: unknown) {
  const message = err instanceof Error ? err.message : String(err);
  return {
    isError: true,
    content: [
      {
        type: "text" as const,
        text: JSON.stringify({ error: message }, null, 2),
      },
    ],
  };
}

export interface MarsEdgeServerOptions {
  includeBotTools?: boolean;
}

export function createMarsEdgeMcpServer(
  options?: MarsEdgeServerOptions
): McpServer {
  const includeBotTools = options?.includeBotTools ?? true;
  const server = new McpServer({
    name: "marsedge-mcp",
    version: VERSION,
  });

  // Resource 1: Bundled 5-Gate Quant Arbitrage Skill
  server.resource(
    "marsedge-quant-skill",
    "marsedge://skill/perp-arbitrage",
    {
      description:
        "MarsEdge 5-Gate Perpetual Spread & Funding-Trap Arbitrage Checklist (SKILL.md).",
      mimeType: "text/markdown",
    },
    async (uri) => ({
      contents: [
        {
          uri: uri.href,
          mimeType: "text/markdown",
          text: loadBundledSkillMarkdown(),
        },
      ],
    })
  );

  // Resource 2: 15-Venue Default Taker Fee & Execution Reference
  server.resource(
    "marsedge-venue-fee-schedule",
    "marsedge://market/venues-fees",
    {
      description:
        "Default tier-0 taker fee schedule (bps) and execution support across all 15 CEX & Perp DEX venues.",
      mimeType: "application/json",
    },
    async (uri) => ({
      contents: [
        {
          uri: uri.href,
          mimeType: "application/json",
          text: JSON.stringify(buildVenueFeeScheduleDoc(), null, 2),
        },
      ],
    })
  );

  // Prompt 1: 5-Gate Actionable Perpetual Spread Audit
  server.prompt(
    "scan-actionable-perp-spreads",
    "Run a 5-gate cross-venue perpetual spread arbitrage scan excluding funding traps and verify 7d reversion & 4-leg net PnL.",
    {
      category: z
        .string()
        .optional()
        .describe("Asset category: 'all', 'crypto', or 'stocks_etf' (default 'all')."),
      per_leg_usdt: z
        .string()
        .optional()
        .describe("Target notional size in USDT per leg (default '1000')."),
    },
    ({ category, per_leg_usdt }) => {
      const cat = category?.trim() || "all";
      const size = per_leg_usdt?.trim() || "1000";
      return {
        messages: [
          {
            role: "user" as const,
            content: {
              type: "text" as const,
              text: `Use MarsEdge MCP tools to find actionable perpetual spread arbitrage opportunities (category='${cat}', target clip=${size} USDT/leg):
1. Call marsedge_scan_spreads with category='${cat}', exclude_funding_traps=true, min_coverage_pct=90, and min_top_book_usdt=${Math.max(500, Number(size) * 2 || 2000)}.
2. For the top 3 pairs, call marsedge_get_pair_history (window='7d') to verify excursion reversion rate and median reversion duration.
3. Call marsedge_simulate_net_pnl with per_leg_usdt=${Number(size) || 1000} and expected_holding_mins=60.
4. Report a clean decision table with live spread, directional mean, deviation, net 8h funding, 4-leg net ROI, verdict, and direct pair chart_url links.`,
            },
          },
        ],
      };
    }
  );

  // Prompt 2: Delta-Neutral Positive Funding Carry Scanner
  server.prompt(
    "scan-delta-neutral-funding-carry",
    "Discover high-APR delta-neutral funding rate carry pairs where live entry spread & 4-leg fees break even rapidly.",
    {
      category: z
        .string()
        .optional()
        .describe("Asset category: 'all', 'crypto', or 'stocks_etf' (default 'all')."),
      per_leg_usdt: z
        .string()
        .optional()
        .describe("Target notional size in USDT per leg (default '2000')."),
    },
    ({ category, per_leg_usdt }) => {
      const cat = category?.trim() || "all";
      const size = per_leg_usdt?.trim() || "2000";
      return {
        messages: [
          {
            role: "user" as const,
            content: {
              type: "text" as const,
              text: `Use marsedge_scan_funding_carry (category='${cat}', max_breakeven_hold_hours=24, min_coverage_pct=85) to find the top delta-neutral perpetual funding carry pairs, then run marsedge_simulate_net_pnl at ${Number(size) || 2000} USDT/leg with expected_holding_mins=480 (8 hours) on the top 3 candidates and present annualized APR, breakeven hold hours, 8h net PnL, and direct pair chart_url links.`,
            },
          },
        ],
      };
    }
  );

  // Prompt 3: Tokenized US Stock & ETF Perpetual Arbitrage Audit
  server.prompt(
    "audit-tokenized-us-stock-perps",
    "Audit tokenized US equity and ETF perpetual spreads & funding carry (NVDA, TSLA, AAPL, MSFT, MSTR, COIN, QQQ, SPY) across CEX & HIP-3 Perp DEX pools.",
    {
      tickers: z
        .string()
        .optional()
        .describe(
          "Comma-separated stock/ETF tickers (default 'NVDA,TSLA,AAPL,MSFT,MSTR,COIN,QQQ,SPY')."
        ),
    },
    ({ tickers }) => {
      const list = (tickers || "NVDA,TSLA,AAPL,MSFT,MSTR,COIN,QQQ,SPY")
        .split(",")
        .map((s) => s.trim().toUpperCase())
        .filter(Boolean);
      return {
        messages: [
          {
            role: "user" as const,
            content: {
              type: "text" as const,
              text: `Scan tokenized US stock & ETF perpetuals (${JSON.stringify(list)}) across all 15 MarsEdge venues using both marsedge_scan_spreads (category='stocks_etf', venue_mode='all', min_deviation_pct=0.08, exclude_funding_traps=true) and marsedge_scan_funding_carry (category='stocks_etf'). Check 7d reversion history and 1,000 USDT/leg 4-leg net PnL on top matches, noting any EQUITY_OFF_HOURS or HIP-3 pool namespace details plus direct pair chart_url links.`,
            },
          },
        ],
      };
    }
  );

  // Tool 1: marsedge_scan_spreads
  server.tool(
    "marsedge_scan_spreads",
    "Scan live 1-second perpetual futures spread arbitrage opportunities across 15 CEX & Perp DEX venues (Crypto + tokenized US Stocks/ETFs like NVDA, TSLA, AAPL, QQQ, TLT), ranked by deviation above 1h-30d directional historical mean with bilateral funding rates, FUNDING_TRAP detection, sample coverage, top-of-book liquidity, and 4-leg fee estimates.",
    {
      category: z
        .enum(["all", "crypto", "stocks_etf"])
        .default("all")
        .describe(
          "Filter by asset class. Use 'stocks_etf' for tokenized US equities & ETFs (e.g. NVDA, TSLA, AAPL, QQQ, TLT)."
        ),
      symbols: z
        .array(z.string())
        .max(20)
        .optional()
        .describe(
          "Optional ticker filter (e.g. ['BTC', 'ETH', 'NVDA', 'AAPL']). Omit to scan all 840+ markets."
        ),
      exchanges: z
        .array(z.string())
        .optional()
        .describe(
          `Restrict both legs to a subset of venues: ${EXCHANGE_IDS.join(", ")}.`
        ),
      venue_mode: z
        .enum(["all", "cross_exchange", "same_exchange"])
        .default("cross_exchange")
        .describe(
          "Scan cross-exchange pairs, intra-exchange pairs (USDT vs USDC or HIP-3 pools), or all."
        ),
      quote_filter: z
        .enum(["ALL", "USDT-USDT", "USDT-USDC", "USDC-USDC"])
        .default("ALL")
        .describe(
          "Optional quote-collateral pair filter (ALL, USDT-USDT, USDT-USDC, or USDC-USDC)."
        ),
      mean_window: z
        .enum(MEAN_WINDOWS)
        .default("24h")
        .describe("Historical lookback window for directional mean baseline."),
      min_gross_spread_pct: z
        .number()
        .default(0.05)
        .describe(
          "Minimum live opening gross spread %: ((Short_Bid1 - Long_Ask1) / Long_Ask1) * 100."
        ),
      min_deviation_pct: z
        .number()
        .default(0.15)
        .describe(
          "Minimum positive deviation above historical directional mean in percentage points."
        ),
      min_coverage_pct: z
        .number()
        .min(0)
        .max(100)
        .default(85)
        .describe(
          "Minimum valid 1s sample coverage percentage over mean_window to exclude stale feeds."
        ),
      min_top_book_usdt: z
        .number()
        .min(0)
        .default(500)
        .describe(
          "Minimum 1st-level orderbook liquidity in USDT: min(Long_Ask1_USDT, Short_Bid1_USDT)."
        ),
      executable_only: z
        .boolean()
        .default(true)
        .describe(
          "If true, excludes discovery-only venues (polymarket, kalshi) not supported by Bot execution."
        ),
      exclude_funding_traps: z
        .boolean()
        .default(false)
        .describe(
          "If true, automatically hides pairs with imminent (<= 45m) adverse funding settlements (FUNDING_TRAP)."
        ),
      sort_by: z
        .enum(["deviation_desc", "gross_spread_desc", "top_book_desc"])
        .default("deviation_desc")
        .describe(
          "Ranking order: 'deviation_desc' (default), 'gross_spread_desc', or 'top_book_desc'."
        ),
      limit: z
        .number()
        .int()
        .min(1)
        .max(25)
        .default(10)
        .describe(
          "Max rows returned (up to 10 on Free tier, 25 with MARSEDGE_API_KEY)."
        ),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      openWorldHint: true,
    },
    async (args) => {
      try {
        const result = await cloud.scanSpreads(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  // Tool 2: marsedge_scan_funding_carry
  server.tool(
    "marsedge_scan_funding_carry",
    "Scan delta-neutral perpetual funding-rate carry opportunities across 13 executable CEX & Perp DEX venues (Crypto + tokenized US Stocks/ETFs), ranking pairs by annualized 8h-normalized net funding APR while filtering out negative entry-spread traps and enforcing maximum fee-breakeven holding hours.",
    {
      category: z
        .enum(["all", "crypto", "stocks_etf"])
        .default("all")
        .describe(
          "Filter by asset class: 'all', 'crypto', or 'stocks_etf' (NVDA, TSLA, AAPL, MSTR, QQQ)."
        ),
      symbols: z
        .array(z.string())
        .max(20)
        .optional()
        .describe(
          "Optional ticker filter (e.g. ['BTC', 'ETH', 'SOL', 'NVDA', 'AAPL'])."
        ),
      exchanges: z
        .array(z.string())
        .optional()
        .describe(
          `Restrict both legs to specific venues: ${EXCHANGE_IDS.join(", ")}.`
        ),
      venue_mode: z
        .enum(["all", "cross_exchange", "same_exchange"])
        .default("all")
        .describe(
          "Include cross-exchange pairs, intra-exchange pairs (USDT vs USDC / HIP-3 pools), or all."
        ),
      funding_interval_filter: z
        .enum(["all", "1h_involved", "clock_mismatch"])
        .default("all")
        .describe(
          "Filter by settlement clock structure: 'all' (default), '1h_involved' (at least one 1h leg such as Hyperliquid, Lighter, or dynamic 1h altcoin CEX), or 'clock_mismatch' (1h vs 8h/4h cross-clock carry)."
        ),
      min_net_8h_funding_pct: z
        .number()
        .default(0.03)
        .describe(
          "Minimum normalized 8-hour net funding carry % (0.03% per 8h ~= 32.85% annualized APR)."
        ),
      min_gross_open_spread_pct: z
        .number()
        .default(-0.15)
        .describe(
          "Minimum live L1 opening spread % to avoid entering deep negative orderbook discounts."
        ),
      max_breakeven_hold_hours: z
        .number()
        .min(0)
        .default(24)
        .describe(
          "Maximum hours of positive funding carry needed to recover 4-leg fees minus live entry spread (0 = already profitable at entry)."
        ),
      min_coverage_pct: z
        .number()
        .min(0)
        .max(100)
        .default(85)
        .describe("Minimum 24h 1-second valid sample coverage percentage."),
      min_top_book_usdt: z
        .number()
        .min(0)
        .default(500)
        .describe(
          "Minimum 1st-level orderbook depth in USDT across both legs."
        ),
      executable_only: z
        .boolean()
        .default(true)
        .describe("Restrict results to executable CEX & Perp DEX venues."),
      exclude_funding_traps: z
        .boolean()
        .default(true)
        .describe(
          "If true (default), excludes pairs with imminent (<= 45m) adverse FUNDING_TRAP settlements."
        ),
      sort_by: z
        .enum(["apr_desc", "fast_breakeven_asc", "top_book_desc"])
        .default("apr_desc")
        .describe(
          "Sort by 'apr_desc' (highest annualized funding APR), 'fast_breakeven_asc' (fastest fee payback), or 'top_book_desc'."
        ),
      limit: z
        .number()
        .int()
        .min(1)
        .max(25)
        .default(10)
        .describe(
          "Max rows returned (up to 10 on Free tier, 25 with MARSEDGE_API_KEY)."
        ),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      openWorldHint: true,
    },
    async (args) => {
      try {
        const result = await cloud.scanFundingCarry(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  // Tool 3: marsedge_get_pair_history
  server.tool(
    "marsedge_get_pair_history",
    "Fetch 1-second sampled historical spread distribution percentiles (p10-p99), sample coverage, z-score, bilateral funding carry & APR snapshot, reversion statistics, and top historical excursion events for a specific directional perpetual pair.",
    {
      symbol: z
        .string()
        .describe(
          "Base ticker or asset ID, e.g. 'ETH', 'NVDA', 'AAPL', or 'US.NVDA'."
        ),
      long_exchange: z
        .string()
        .describe("Long leg exchange ID, e.g. 'hyperliquid'."),
      long_contract: z
        .string()
        .optional()
        .describe(
          "Optional exact contract ID (e.g. 'xyz:NVDA' vs 'io:NVDA', or 'AAPL-USDG')."
        ),
      short_exchange: z
        .string()
        .describe("Short leg exchange ID, e.g. 'lighter'."),
      short_contract: z
        .string()
        .optional()
        .describe("Optional exact contract ID on the Short exchange."),
      window: z
        .enum(MEAN_WINDOWS)
        .default("7d")
        .describe("Historical window: '1h', '4h', '12h', '24h', '7d', or '30d'."),
      event_threshold_pct: z
        .number()
        .default(0.25)
        .describe(
          "Gross spread threshold (%) used to identify historical excursion & reversion episodes."
        ),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      openWorldHint: true,
    },
    async (args) => {
      try {
        const result = await cloud.getPairHistory(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  // Tool 4: marsedge_simulate_net_pnl
  server.tool(
    "marsedge_simulate_net_pnl",
    "Simulate expected net round-trip arbitrage profit for a given per-leg USDT size after deducting 4-leg exchange trading fees, top-of-book depth impact, MarsEdge Bot 0.002%/leg execution service fee, and projected bilateral funding settlements across expected_holding_mins.",
    {
      symbol: z
        .string()
        .describe("Ticker or asset ID, e.g. 'BTC', 'NVDA', or 'AAPL'."),
      long_exchange: z
        .string()
        .describe("Long leg exchange ID (e.g. 'hyperliquid', 'binance')."),
      long_contract: z
        .string()
        .optional()
        .describe("Optional exact Long leg contract ID (e.g. 'xyz:NVDA')."),
      short_exchange: z
        .string()
        .describe("Short leg exchange ID (e.g. 'lighter', 'bybit')."),
      short_contract: z
        .string()
        .optional()
        .describe("Optional exact Short leg contract ID."),
      per_leg_usdt: z
        .number()
        .min(10)
        .describe(
          "Notional USDT size per leg (e.g. 1000 = 1000 Long + 1000 Short = 4000 USDT 4-leg volume)."
        ),
      leverage: z
        .number()
        .min(1)
        .max(20)
        .default(2)
        .describe(
          "Optional per-leg perpetual leverage (1x-20x, default 2x) used to compute total margin deployed, expected net ROE %, single-leg liquidation buffer %, and Spot-Perp fee/margin comparison."
        ),
      expected_holding_mins: z
        .number()
        .int()
        .min(0)
        .max(10080)
        .default(60)
        .describe(
          "Expected holding horizon in minutes (default 60) used to project discrete funding settlements crossed before exit."
        ),
      target_exit_spread_pct: z
        .number()
        .optional()
        .describe(
          "Expected closing spread %. Defaults to 24h directional historical mean."
        ),
      long_fee_bps: z
        .number()
        .optional()
        .describe(
          "Optional user fee override on Long exchange in bps (1 bps = 0.01%)."
        ),
      short_fee_bps: z
        .number()
        .optional()
        .describe("Optional user fee override on Short exchange in bps."),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      openWorldHint: true,
    },
    async (args) => {
      try {
        const result = await cloud.simulateNetPnl(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  if (!includeBotTools) {
    return server;
  }

  // Tool 5: marsedge_bot_overview
  server.tool(
    "marsedge_bot_overview",
    "Inspect live status, MarsEdge Token service balance, connected exchanges (without secrets), active hedged positions, Passkey hard risk limits, and realized net PnL from your self-hosted MarsEdge Bot.",
    {
      pnl_lookback: z
        .enum(["24h", "7d", "30d"])
        .default("24h")
        .describe("Realized PnL aggregation window ('24h', '7d', or '30d')."),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      openWorldHint: false,
    },
    async (args) => {
      try {
        const result = await bot.getOverview(args.pnl_lookback);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  // Tool 6: marsedge_bot_diagnose_logs
  server.tool(
    "marsedge_bot_diagnose_logs",
    "Aggregate runtime block reasons and recent execution log samples from your self-hosted MarsEdge Bot to diagnose why trades were skipped and optimize thresholds.",
    {
      lookback_hours: z
        .number()
        .int()
        .min(1)
        .max(168)
        .default(24)
        .describe("Hours of runtime SQLite execution logs to aggregate (1-168)."),
      symbol: z.string().optional().describe("Optional asset ticker filter."),
      include_samples: z
        .number()
        .int()
        .min(0)
        .max(10)
        .default(5)
        .describe("Number of recent diagnostic log samples to return (0-10)."),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      openWorldHint: false,
    },
    async (args) => {
      try {
        const result = await bot.diagnoseLogs(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  // Tool 7: marsedge_bot_configure_strategy
  server.tool(
    "marsedge_bot_configure_strategy",
    "Preview or apply a Single-Pair or Batch-Scan arbitrage strategy on your self-hosted MarsEdge Bot. Enforces mandatory two-phase safety: always call mode='preview' first and obtain user confirmation before calling mode='apply' with preview_token.",
    {
      mode: z
        .enum(["preview", "apply"])
        .describe("Two-phase commit step: 'preview' first, then 'apply'."),
      preview_token: z
        .string()
        .optional()
        .describe(
          "Required when mode='apply'; SHA-256 lock token returned by a prior preview call."
        ),
      strategy_id: z
        .string()
        .optional()
        .describe("Optional existing strategy ID when updating a strategy."),
      strategy_type: z
        .enum(["single", "batch"])
        .describe("Strategy execution mode: 'single' pair or 'batch' scanner."),
      config: z
        .object({
          pair_id: z.string().optional(),
          batch_filter: z
            .object({
              category: z.enum(["all", "crypto", "stocks_etf"]).optional(),
              exchanges: z.array(z.string()).optional(),
              max_concurrent_groups: z.number().int().min(1).optional(),
              fixed_take_profit_pct: z.number().optional(),
            })
            .optional(),
          per_leg_budget_usdt: z.number().min(10),
          leverage: z.number().int().min(1).max(20).default(2),
          mean_window: z.enum(["4h", "12h", "24h", "7d", "30d"]),
          open_deviation_pct: z.number().min(0.05),
          min_coverage_pct: z.number().min(70).max(100).default(90),
          min_top_book_multiplier: z.number().min(1.5).default(3.0),
          exit_reversion_offset_pct: z.number().default(0.02),
          stop_loss_pct: z.number().min(0.1),
          max_holding_mins: z.number().int().min(5),
        })
        .describe("Strategy sizing, entry deviation, and risk parameters."),
    },
    {
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    async (args) => {
      try {
        const result = await bot.configureStrategy(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  // Tool 8: marsedge_bot_set_run_state
  server.tool(
    "marsedge_bot_set_run_state",
    "Safely pause new openings, switch to close-only mode, or resume your self-hosted MarsEdge Bot.",
    {
      action: z
        .enum(["pause_opening", "close_only", "resume"])
        .describe("Target operational state on the self-hosted Bot daemon."),
      strategy_id: z
        .string()
        .optional()
        .describe("Optional strategy ID to target (omit for global daemon state)."),
      reason: z
        .string()
        .optional()
        .describe("Optional operator audit note recorded in Bot logs."),
    },
    {
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    async (args) => {
      try {
        const result = await bot.setRunState(args);
        return jsonContent(result);
      } catch (err) {
        return errorContent(err);
      }
    }
  );

  return server;
}

async function runSelfTest() {
  console.log(`[marsedge-mcp v${VERSION}] Running live Plane A self-test...`);
  const [scan, carry] = await Promise.all([
    cloud.scanSpreads({
      category: "all",
      mean_window: "24h",
      min_deviation_pct: 0.1,
      min_coverage_pct: 80,
      min_top_book_usdt: 300,
      exclude_funding_traps: true,
      limit: 3,
    }),
    cloud.scanFundingCarry({
      category: "all",
      min_net_8h_funding_pct: 0.02,
      max_breakeven_hold_hours: 48,
      min_coverage_pct: 75,
      min_top_book_usdt: 300,
      limit: 3,
    }),
  ]);
  console.log(
    `Market summary: ${scan.market_summary.online_exchanges} online exchanges, ${scan.market_summary.funding_venues_online} funding feeds, ${scan.market_summary.live_assets} live assets, ${scan.market_summary.matched_pairs_total} spread pairs, ${carry.market_summary.matched_carry_pairs_total} carry pairs.`
  );
  if (carry.opportunities.length > 0) {
    const topCarry = carry.opportunities[0];
    console.log(
      `Top funding carry: ${topCarry.pair_id} | APR=${topCarry.annualized_carry_apr_pct}% | net8h=${topCarry.net_funding_8h_equiv_pct}% | spread=${topCarry.gross_open_spread_pct}% | breakeven=${topCarry.breakeven_hold_hours}h`
    );
  }
  if (scan.opportunities.length > 0) {
    const top = scan.opportunities[0];
    console.log(
      `Top spread opportunity: ${top.pair_id} | gross=${top.gross_open_spread_pct}% | mean=${top.hist_mean_pct}% | dev=+${top.deviation_pct}% | net8hFund=${top.net_funding_8h_equiv_pct}% | book=${top.min_top_book_usdt} USDT`
    );
    const [hist, sim] = await Promise.all([
      cloud.getPairHistory({
        symbol: top.asset,
        long_exchange: top.long_leg.exchange,
        long_contract: top.long_leg.contract,
        short_exchange: top.short_leg.exchange,
        short_contract: top.short_leg.contract,
        window: "24h",
        event_threshold_pct: 0.25,
      }),
      cloud.simulateNetPnl({
        symbol: top.asset,
        long_exchange: top.long_leg.exchange,
        long_contract: top.long_leg.contract,
        short_exchange: top.short_leg.exchange,
        short_contract: top.short_leg.contract,
        per_leg_usdt: 500,
        expected_holding_mins: 60,
      }),
    ]);
    console.log(
      `History check: valid_samples=${hist.sampling_spec.valid_samples} (${hist.sampling_spec.coverage_pct}%), p90=${hist.distribution.p90_pct}%, episodes=${hist.reversion_stats.qualifying_episodes}`
    );
    console.log(
      `Net PnL sim (500 USDT/leg, 60m hold): verdict=${sim.verdict}, net_pnl=${sim.expected_net_pnl_usdt} USDT (${sim.expected_net_roi_pct}%), funding=${sim.cost_breakdown_usdt.projected_funding_net_usdt} USDT, chart=${sim.chart_url}`
    );
  }
  const botCheck = await bot.getOverview();
  console.log(
    `Plane B unconfigured fallback check: configured=${botCheck.configured}`
  );
  console.log("[marsedge-mcp] Self-test PASSED.");
}

async function main() {
  const args = process.argv.slice(2);
  if (args.includes("--version") || args.includes("-v")) {
    console.log(VERSION);
    return;
  }
  if (args.includes("--help") || args.includes("-h")) {
    console.log(
      `MarsEdge MCP Server v${VERSION}\nUsage: marsedge-mcp [--self-test | --version]\nDocs: https://marsedge.vip/en/`
    );
    return;
  }
  if (args.includes("--self-test")) {
    await runSelfTest();
    return;
  }

  const server = createMarsEdgeMcpServer();
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

const isDirectCliExecution = (() => {
  try {
    return Boolean(
      process.argv[1] &&
        realpathSync(process.argv[1]) ===
          realpathSync(fileURLToPath(import.meta.url))
    );
  } catch {
    return false;
  }
})();

if (isDirectCliExecution) {
  main().catch((err) => {
    console.error("Fatal error starting marsedge-mcp:", err);
    process.exit(1);
  });
}
