#!/usr/bin/env node
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { MarsEdgeBotClient } from "./botClient.js";
import { MarsEdgeCloudClient } from "./cloudClient.js";
import { EXCHANGE_IDS, MEAN_WINDOWS } from "./types.js";

export const VERSION = "1.1.0";

const cloud = new MarsEdgeCloudClient();
const bot = new MarsEdgeBotClient();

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

export function createMarsEdgeMcpServer(options?: MarsEdgeServerOptions): McpServer {
  const includeBotTools = options?.includeBotTools ?? true;
  const server = new McpServer({
    name: "marsedge-mcp",
    version: VERSION,
  });

  // Tool 1: marsedge_scan_spreads
  server.tool(
    "marsedge_scan_spreads",
    "Scan live 1-second perpetual futures spread arbitrage opportunities across 15 CEX & Perp DEX venues (Crypto + tokenized US Stocks/ETFs like NVDA, TSLA, QQQ, TLT), ranked by deviation above 1h-30d directional historical mean with bilateral funding rates, FUNDING_TRAP detection, sample coverage, top-of-book liquidity, and 4-leg fee estimates.",
    {
      category: z
        .enum(["all", "crypto", "stocks_etf"])
        .default("all")
        .describe(
          "Filter by asset class. Use 'stocks_etf' for tokenized US equities & ETFs (e.g. NVDA, TSLA, QQQ, TLT)."
        ),
      symbols: z
        .array(z.string())
        .max(20)
        .optional()
        .describe(
          "Optional ticker filter (e.g. ['BTC', 'ETH', 'NVDA']). Omit to scan all 820+ markets."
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
        .default("ALL"),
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
        .default("deviation_desc"),
      limit: z
        .number()
        .int()
        .min(1)
        .max(25)
        .default(10)
        .describe("Max rows returned (up to 10 on Free tier, 25 with MARSEDGE_API_KEY)."),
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

  // Tool 2: marsedge_get_pair_history
  server.tool(
    "marsedge_get_pair_history",
    "Fetch 1-second sampled historical spread distribution percentiles (p10-p99), sample coverage, z-score, bilateral funding carry snapshot, reversion statistics, and top historical excursion events for a specific directional perpetual pair.",
    {
      symbol: z
        .string()
        .describe("Base ticker or asset ID, e.g. 'ETH', 'NVDA', or 'US.NVDA'."),
      long_exchange: z.string().describe("Long leg exchange ID, e.g. 'hyperliquid'."),
      long_contract: z
        .string()
        .optional()
        .describe(
          "Optional exact contract ID (e.g. 'xyz:NVDA' vs 'io:NVDA', or 'BTCUSDC')."
        ),
      short_exchange: z.string().describe("Short leg exchange ID, e.g. 'lighter'."),
      short_contract: z.string().optional(),
      window: z.enum(MEAN_WINDOWS).default("7d"),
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

  // Tool 3: marsedge_simulate_net_pnl
  server.tool(
    "marsedge_simulate_net_pnl",
    "Simulate expected net round-trip arbitrage profit for a given per-leg USDT size after deducting 4-leg exchange trading fees, top-of-book depth impact, MarsEdge Bot 0.002%/leg execution service fee, and projected bilateral funding settlements across expected_holding_mins.",
    {
      symbol: z.string().describe("Ticker or asset ID, e.g. 'BTC' or 'NVDA'."),
      long_exchange: z.string(),
      long_contract: z.string().optional(),
      short_exchange: z.string(),
      short_contract: z.string().optional(),
      per_leg_usdt: z
        .number()
        .min(10)
        .describe(
          "Notional USDT size per leg (e.g. 1000 = 1000 Long + 1000 Short = 4000 USDT 4-leg volume)."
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
        .describe("Expected closing spread %. Defaults to 24h directional historical mean."),
      long_fee_bps: z
        .number()
        .optional()
        .describe("Optional user fee override on Long exchange in bps (1 bps = 0.01%)."),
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

  // Tool 4: marsedge_bot_overview
  server.tool(
    "marsedge_bot_overview",
    "Inspect live status, MarsEdge Token service balance, connected exchanges (without secrets), active hedged positions, Passkey hard risk limits, and realized net PnL from your self-hosted MarsEdge Bot.",
    {
      pnl_lookback: z.enum(["24h", "7d", "30d"]).default("24h"),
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

  // Tool 5: marsedge_bot_diagnose_logs
  server.tool(
    "marsedge_bot_diagnose_logs",
    "Aggregate runtime block reasons and recent execution log samples from your self-hosted MarsEdge Bot to diagnose why trades were skipped and optimize thresholds.",
    {
      lookback_hours: z.number().int().min(1).max(168).default(24),
      symbol: z.string().optional().describe("Optional asset filter."),
      include_samples: z.number().int().min(0).max(10).default(5),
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

  // Tool 6: marsedge_bot_configure_strategy
  server.tool(
    "marsedge_bot_configure_strategy",
    "Preview or apply a Single-Pair or Batch-Scan arbitrage strategy on your self-hosted MarsEdge Bot. Enforces mandatory two-phase safety: always call mode='preview' first and obtain user confirmation before calling mode='apply' with preview_token.",
    {
      mode: z.enum(["preview", "apply"]),
      preview_token: z
        .string()
        .optional()
        .describe("Required when mode='apply'; returned by a prior preview call."),
      strategy_id: z.string().optional(),
      strategy_type: z.enum(["single", "batch"]),
      config: z.object({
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
      }),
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

  // Tool 7: marsedge_bot_set_run_state
  server.tool(
    "marsedge_bot_set_run_state",
    "Safely pause new openings, switch to close-only mode, or resume your self-hosted MarsEdge Bot.",
    {
      action: z.enum(["pause_opening", "close_only", "resume"]),
      strategy_id: z.string().optional(),
      reason: z.string().optional(),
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
  const scan = await cloud.scanSpreads({
    category: "all",
    mean_window: "24h",
    min_deviation_pct: 0.1,
    min_coverage_pct: 80,
    min_top_book_usdt: 300,
    limit: 3,
  });
  console.log(
    `Market summary: ${scan.market_summary.online_exchanges} online exchanges, ${scan.market_summary.funding_venues_online} funding feeds, ${scan.market_summary.live_assets} live assets, ${scan.market_summary.matched_pairs_total} qualifying pairs.`
  );
  if (scan.opportunities.length > 0) {
    const top = scan.opportunities[0];
    console.log(
      `Top opportunity: ${top.pair_id} | gross=${top.gross_open_spread_pct}% | mean=${top.hist_mean_pct}% | dev=+${top.deviation_pct}% | net8hFund=${top.net_funding_8h_equiv_pct}% | book=${top.min_top_book_usdt} USDT`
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
  console.log(`Plane B unconfigured fallback check: configured=${botCheck.configured}`);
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
