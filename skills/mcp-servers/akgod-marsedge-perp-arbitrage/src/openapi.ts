import { IncomingMessage, ServerResponse } from "node:http";
import { VERSION, buildVenueFeeScheduleDoc, cloud } from "./index.js";
import { EXCHANGE_IDS, MEAN_WINDOWS, MeanWindow } from "./types.js";

export const OPENAPI_SPEC = {
  openapi: "3.0.3",
  info: {
    title: "MarsEdge Perpetual Spread & Funding Arbitrage OpenAPI",
    version: VERSION,
    description:
      "Zero-key public REST OpenAPI for ChatGPT Custom GPT Actions, Coze (扣子/豆包), Alibaba Bailian (阿里云百炼/通义千问), Dify, FastGPT, LobeChat, Claude, Gemini, Grok, and DeepSeek agents. 100% free ($0, no API key, no daily/monthly quota cap; fair-use per-IP rate limit: 25 req/s, burst 50, HTTP 429 Retry-After: 10s). Queries live 1-second perpetual futures top-of-book spreads, 1h-30d directional historical mean baselines, 13-venue 8h-normalized delta-neutral funding rate carry APR (8,900+ contracts), imminent <=45m FUNDING_TRAP warnings, 24/7 tokenized US stock perpetuals (NVDA, TSLA, AAPL, MSFT, COIN, MSTR, QQQ, SPY incl. Hyperliquid HIP-3 & 0-fee Lighter RH), tokenized gold & macro RWA perpetuals (PAXG, XAUT, TLT, USO), and 4-leg after-fee net PnL simulations across 15 CEX & Perp DEX venues. Full rate-limit & self-hosted Bot pricing docs: https://marsedge.vip/en/spread/openapi/#rate-limits-pricing",
    contact: {
      name: "MarsEdge Quant Engineering",
      url: "https://marsedge.vip/en/spread/mcp/",
      email: "support@marsedge.vip",
    },
    license: {
      name: "MIT",
      url: "https://github.com/akgod/marsedge-mcp/blob/main/LICENSE",
    },
  },
  externalDocs: {
    description:
      "MarsEdge Multi-LLM MCP, OpenAPI 3.0.3, 4-Leg Arbitrage Calculator & Strategy Hubs",
    url: "https://marsedge.vip/en/spread/mcp/",
  },
  servers: [
    {
      url: "https://marsedge.vip",
      description: "MarsEdge Production Zero-Key Public Gateway",
    },
  ],
  paths: {
    "/api/agent/v1/spreads": {
      get: {
        operationId: "scanPerpetualSpreads",
        summary:
          "Scan live 1-second cross-exchange perpetual futures spreads vs 1h-30d historical directional mean with FUNDING_TRAP checks",
        description:
          "Returns top executable perpetual futures spread arbitrage pairs across 15 CEX & Perp DEX venues (Crypto + 24/7 tokenized US Stocks/ETFs), enriched with 4-leg fee estimates, bilateral funding rates, and imminent <=45m FUNDING_TRAP warnings.",
        parameters: [
          {
            name: "category",
            in: "query",
            schema: {
              type: "string",
              enum: ["all", "crypto", "stocks_etf"],
              default: "all",
            },
            description:
              "Asset class filter ('all', 'crypto', or 'stocks_etf' for NVDA, TSLA, AAPL, MSFT, COIN, MSTR, QQQ, SPY).",
          },
          {
            name: "symbols",
            in: "query",
            schema: { type: "string" },
            description:
              "Optional comma-separated tickers (e.g. 'BTC,ETH,SOL,NVDA,TSLA'). Omit to scan all 900+ markets.",
          },
          {
            name: "exchanges",
            in: "query",
            schema: { type: "string" },
            description: `Optional comma-separated exchange IDs (${EXCHANGE_IDS.join(", ")}).`,
          },
          {
            name: "venue_mode",
            in: "query",
            schema: {
              type: "string",
              enum: ["all", "cross_exchange", "same_exchange"],
              default: "cross_exchange",
            },
            description:
              "Cross-exchange pairs, same-exchange USDT/USDC or HIP-3 basis pairs, or all.",
          },
          {
            name: "mean_window",
            in: "query",
            schema: {
              type: "string",
              enum: [...MEAN_WINDOWS],
              default: "24h",
            },
            description: "Historical directional mean baseline lookback window.",
          },
          {
            name: "min_gross_spread_pct",
            in: "query",
            schema: { type: "number", default: 0.05 },
            description: "Minimum live gross opening spread %.",
          },
          {
            name: "min_deviation_pct",
            in: "query",
            schema: { type: "number", default: 0.15 },
            description:
              "Minimum deviation above historical directional mean in percentage points.",
          },
          {
            name: "min_top_book_usdt",
            in: "query",
            schema: { type: "number", default: 500 },
            description: "Minimum L1 orderbook liquidity in USDT on both legs.",
          },
          {
            name: "exclude_funding_traps",
            in: "query",
            schema: { type: "boolean", default: true },
            description:
              "Exclude pairs with imminent (<=45m) adverse funding settlements.",
          },
          {
            name: "sort_by",
            in: "query",
            schema: {
              type: "string",
              enum: ["deviation_desc", "gross_spread_desc", "top_book_desc"],
              default: "deviation_desc",
            },
          },
          {
            name: "limit",
            in: "query",
            schema: { type: "integer", minimum: 1, maximum: 15, default: 10 },
          },
        ],
        responses: {
          "200": {
            description:
              "Ranked perpetual spread arbitrage opportunities with 4-leg fee math and bilateral funding telemetry.",
            content: {
              "application/json": {
                schema: { type: "object" },
              },
            },
          },
        },
      },
    },
    "/api/agent/v1/funding-carry": {
      get: {
        operationId: "scanFundingCarryApr",
        summary:
          "Scan delta-neutral perpetual funding-rate carry opportunities across 13 venues ranked by 8h-normalized APR",
        description:
          "Normalizes mixed 1h (Hyperliquid, Lighter), 4h, and 8h (Binance, OKX, Bybit, Bitget, Gate) funding intervals into 8h net carry % and annualized APR %, computing exact 4-leg fee breakeven holding hours.",
        parameters: [
          {
            name: "category",
            in: "query",
            schema: {
              type: "string",
              enum: ["all", "crypto", "stocks_etf"],
              default: "all",
            },
          },
          {
            name: "symbols",
            in: "query",
            schema: { type: "string" },
            description: "Optional comma-separated tickers (e.g. 'BTC,ETH,SOL,NVDA').",
          },
          {
            name: "exchanges",
            in: "query",
            schema: { type: "string" },
            description: "Optional comma-separated venue filter.",
          },
          {
            name: "funding_interval_filter",
            in: "query",
            schema: {
              type: "string",
              enum: ["all", "1h_involved", "clock_mismatch"],
              default: "all",
            },
            description:
              "Filter by funding settlement clock: 'all', '1h_involved' (Hyperliquid/Lighter or dynamic 1h CEX altcoins), or 'clock_mismatch' (1h vs 8h/4h asymmetry).",
          },
          {
            name: "min_net_8h_funding_pct",
            in: "query",
            schema: { type: "number", default: 0.03 },
            description:
              "Minimum 8h-normalized net funding carry % (0.03% per 8h = 32.85% APR).",
          },
          {
            name: "max_breakeven_hold_hours",
            in: "query",
            schema: { type: "number", default: 24 },
            description:
              "Maximum hours of positive funding required to recover 4-leg fees minus live entry spread.",
          },
          {
            name: "min_top_book_usdt",
            in: "query",
            schema: { type: "number", default: 500 },
          },
          {
            name: "exclude_funding_traps",
            in: "query",
            schema: { type: "boolean", default: true },
            description:
              "Exclude pairs with imminent (<= 45m) adverse funding settlements (FUNDING_TRAP).",
          },
          {
            name: "sort_by",
            in: "query",
            schema: {
              type: "string",
              enum: ["apr_desc", "fast_breakeven_asc", "top_book_desc"],
              default: "apr_desc",
            },
          },
          {
            name: "limit",
            in: "query",
            schema: { type: "integer", minimum: 1, maximum: 15, default: 10 },
          },
        ],
        responses: {
          "200": {
            description:
              "Ranked delta-neutral funding carry pairs with annualized APR and breakeven hold hours.",
            content: {
              "application/json": {
                schema: { type: "object" },
              },
            },
          },
        },
      },
    },
    "/api/agent/v1/pair-history": {
      get: {
        operationId: "getPairSpreadHistory",
        summary:
          "Fetch 1h-30d spread percentiles (p10-p99), z-score, bilateral funding carry, and excursion reversion velocity",
        parameters: [
          {
            name: "symbol",
            in: "query",
            required: true,
            schema: { type: "string" },
            description: "Ticker symbol, e.g. 'BTC', 'ETH', 'NVDA', 'TSLA'.",
          },
          {
            name: "long_exchange",
            in: "query",
            required: true,
            schema: { type: "string" },
            description: "Long leg exchange ID, e.g. 'binance' or 'hyperliquid'.",
          },
          {
            name: "short_exchange",
            in: "query",
            required: true,
            schema: { type: "string" },
            description: "Short leg exchange ID, e.g. 'hyperliquid' or 'lighter'.",
          },
          {
            name: "long_contract",
            in: "query",
            schema: { type: "string" },
            description: "Optional exact Long contract ID (e.g. 'xyz:NVDA').",
          },
          {
            name: "short_contract",
            in: "query",
            schema: { type: "string" },
            description: "Optional exact Short contract ID.",
          },
          {
            name: "window",
            in: "query",
            schema: {
              type: "string",
              enum: [...MEAN_WINDOWS],
              default: "7d",
            },
          },
          {
            name: "event_threshold_pct",
            in: "query",
            schema: { type: "number", default: 0.25 },
          },
        ],
        responses: {
          "200": {
            description:
              "Historical spread distribution percentiles, sample coverage, z-score, and reversion statistics.",
            content: {
              "application/json": {
                schema: { type: "object" },
              },
            },
          },
        },
      },
    },
    "/api/agent/v1/simulate-pnl": {
      get: {
        operationId: "simulateFourLegNetPnl",
        summary:
          "Simulate 4-leg after-fee round-trip net profit in USDT including depth slippage and discrete funding settlements",
        parameters: [
          {
            name: "symbol",
            in: "query",
            required: true,
            schema: { type: "string" },
          },
          {
            name: "long_exchange",
            in: "query",
            required: true,
            schema: { type: "string" },
          },
          {
            name: "short_exchange",
            in: "query",
            required: true,
            schema: { type: "string" },
          },
          {
            name: "per_leg_usdt",
            in: "query",
            schema: { type: "number", minimum: 10, default: 1000 },
            description: "Notional size per leg in USDT (default 1000).",
          },
          {
            name: "leverage",
            in: "query",
            schema: { type: "number", minimum: 1, maximum: 20, default: 2 },
            description:
              "Per-leg leverage (1-20, default 2) for margin ROE %, single-leg liquidation buffer %, and Spot-Perp comparison.",
          },
          {
            name: "expected_holding_mins",
            in: "query",
            schema: { type: "integer", minimum: 0, maximum: 10080, default: 60 },
            description:
              "Expected holding duration in minutes used to project discrete funding settlements.",
          },
          {
            name: "long_contract",
            in: "query",
            schema: { type: "string" },
          },
          {
            name: "short_contract",
            in: "query",
            schema: { type: "string" },
          },
          {
            name: "target_exit_spread_pct",
            in: "query",
            schema: { type: "number" },
          },
          {
            name: "long_fee_bps",
            in: "query",
            schema: { type: "number" },
          },
          {
            name: "short_fee_bps",
            in: "query",
            schema: { type: "number" },
          },
        ],
        responses: {
          "200": {
            description:
              "Detailed 4-leg PnL breakdown with trading fees, service fee, slippage, and funding projection.",
            content: {
              "application/json": {
                schema: { type: "object" },
              },
            },
          },
        },
      },
    },
    "/api/agent/v1/venues": {
      get: {
        operationId: "listSupportedVenuesAndFees",
        summary:
          "List all 15 supported CEX & Perp DEX venues, default tier-0 taker fee schedule (bps), and bot execution support",
        responses: {
          "200": {
            description: "15-venue taker fee & execution schedule.",
            content: {
              "application/json": {
                schema: { type: "object" },
              },
            },
          },
        },
      },
    },
  },
};

function parseCsvList(raw: string | null, maxItems = 20): string[] | undefined {
  if (!raw || !raw.trim()) return undefined;
  const items = raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, maxItems);
  return items.length ? items : undefined;
}

function parseNum(raw: string | null, fallback?: number): number | undefined {
  if (raw === null || raw.trim() === "") return fallback;
  const n = Number(raw);
  return Number.isFinite(n) ? n : fallback;
}

function parseBool(raw: string | null, fallback: boolean): boolean {
  if (raw === null || raw.trim() === "") return fallback;
  const v = raw.trim().toLowerCase();
  if (v === "true" || v === "1" || v === "yes") return true;
  if (v === "false" || v === "0" || v === "no") return false;
  return fallback;
}

function parseWindow(raw: string | null, fallback: MeanWindow): MeanWindow {
  if (raw && (MEAN_WINDOWS as readonly string[]).includes(raw)) {
    return raw as MeanWindow;
  }
  return fallback;
}

function sendJson(
  res: ServerResponse,
  method: string,
  status: number,
  payload: unknown,
  maxAgeSec = 5
) {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": `public, max-age=${maxAgeSec}`,
  });
  if (method === "HEAD") {
    res.end();
    return;
  }
  res.end(JSON.stringify(payload, null, 2));
}

export async function handleOpenApiRestRequest(
  req: IncomingMessage,
  res: ServerResponse,
  url: URL,
  path: string,
  onEvent: (endpoint: string, symbols: string[]) => void
): Promise<boolean> {
  const method = req.method || "GET";

  if (path === "/openapi.json") {
    if (method !== "GET" && method !== "HEAD") {
      sendJson(res, method, 405, { error: "method_not_allowed" }, 60);
      return true;
    }
    onEvent("openapi.json", []);
    sendJson(res, method, 200, OPENAPI_SPEC, 300);
    return true;
  }

  if (path === "/api/agent/v1") {
    if (method !== "GET" && method !== "HEAD") {
      sendJson(res, method, 405, { error: "method_not_allowed" }, 60);
      return true;
    }
    onEvent("rest:index", []);
    sendJson(
      res,
      method,
      200,
      {
        service: "MarsEdge Zero-Key Perpetual Arbitrage OpenAPI 3.0.3 Gateway",
        version: VERSION,
        authentication: "none",
        openapi_spec: "https://marsedge.vip/openapi.json",
        mcp_endpoint: "https://marsedge.vip/mcp",
        skill_onboarding: "https://marsedge.vip/skill.md",
        live_markdown_en: "https://marsedge.vip/en/spread/live.md",
        live_markdown_zh: "https://marsedge.vip/spread/live.md",
        pricing_and_quotas_doc:
          "https://marsedge.vip/en/spread/openapi/#rate-limits-pricing",
        rate_limits_and_quotas: {
          public_api_and_mcp_cost: "free ($0, no API key or account required)",
          monthly_quota: "unlimited within fair-use per-IP rate limits",
          per_ip_rate_limit: "25 req/s (burst 50), HTTP 429 Retry-After: 10s",
        },
        self_hosted_bot_pricing: {
          monthly_subscription: "$0 / month",
          verified_executed_leg_fee:
            "0.002% (0.2 bps) per verified executed Bot leg (0.008% / 0.8 bps across 4 round-trip legs; 1 MarsEdge Token = 1 USDT)",
          documentation: "https://marsedge.vip/en/automation/#operate",
        },
        endpoints: {
          spreads: "https://marsedge.vip/api/agent/v1/spreads",
          funding_carry: "https://marsedge.vip/api/agent/v1/funding-carry",
          pair_history: "https://marsedge.vip/api/agent/v1/pair-history",
          simulate_pnl: "https://marsedge.vip/api/agent/v1/simulate-pnl",
          venues: "https://marsedge.vip/api/agent/v1/venues",
        },
      },
      300
    );
    return true;
  }

  if (!path.startsWith("/api/agent/v1/")) {
    return false;
  }

  if (method !== "GET" && method !== "HEAD") {
    sendJson(res, method, 405, { error: "method_not_allowed" }, 60);
    return true;
  }

  const sp = url.searchParams;

  try {
    if (path === "/api/agent/v1/venues") {
      onEvent("rest:venues", []);
      sendJson(res, method, 200, buildVenueFeeScheduleDoc(), 300);
      return true;
    }

    if (path === "/api/agent/v1/spreads") {
      const catRaw = sp.get("category");
      const category =
        catRaw === "crypto" || catRaw === "stocks_etf" ? catRaw : "all";
      const vmRaw = sp.get("venue_mode");
      const venue_mode =
        vmRaw === "all" || vmRaw === "same_exchange"
          ? vmRaw
          : "cross_exchange";
      const qfRaw = sp.get("quote_filter");
      const quote_filter =
        qfRaw === "USDT-USDT" ||
        qfRaw === "USDT-USDC" ||
        qfRaw === "USDC-USDC"
          ? qfRaw
          : "ALL";
      const sbRaw = sp.get("sort_by");
      const sort_by =
        sbRaw === "gross_spread_desc" || sbRaw === "top_book_desc"
          ? sbRaw
          : "deviation_desc";
      const symbols = parseCsvList(sp.get("symbols"));
      onEvent("rest:spreads", symbols || []);
      const data = await cloud.scanSpreads({
        category,
        symbols,
        exchanges: parseCsvList(sp.get("exchanges")),
        venue_mode,
        quote_filter,
        mean_window: parseWindow(
          sp.get("mean_window") ?? sp.get("window"),
          "24h"
        ),
        min_gross_spread_pct: parseNum(sp.get("min_gross_spread_pct"), 0.05)!,
        min_deviation_pct: parseNum(sp.get("min_deviation_pct"), 0.15)!,
        min_coverage_pct: Math.min(
          100,
          Math.max(0, parseNum(sp.get("min_coverage_pct"), 85)!)
        ),
        min_top_book_usdt: Math.max(
          0,
          parseNum(sp.get("min_top_book_usdt"), 500)!
        ),
        executable_only: parseBool(sp.get("executable_only"), true),
        exclude_funding_traps: parseBool(
          sp.get("exclude_funding_traps"),
          false
        ),
        sort_by,
        limit: Math.min(
          25,
          Math.max(1, Math.trunc(parseNum(sp.get("limit"), 10)!))
        ),
      });
      sendJson(res, method, 200, data, 5);
      return true;
    }

    if (path === "/api/agent/v1/funding-carry") {
      const catRaw = sp.get("category");
      const category =
        catRaw === "crypto" || catRaw === "stocks_etf" ? catRaw : "all";
      const vmRaw = sp.get("venue_mode");
      const venue_mode =
        vmRaw === "cross_exchange" || vmRaw === "same_exchange"
          ? vmRaw
          : "all";
      const fifRaw = sp.get("funding_interval_filter");
      const funding_interval_filter =
        fifRaw === "1h_involved" || fifRaw === "clock_mismatch"
          ? fifRaw
          : "all";
      const sbRaw = sp.get("sort_by");
      const sort_by =
        sbRaw === "fast_breakeven_asc" || sbRaw === "top_book_desc"
          ? sbRaw
          : "apr_desc";
      const symbols = parseCsvList(sp.get("symbols"));
      onEvent("rest:funding-carry", symbols || []);
      const data = await cloud.scanFundingCarry({
        category,
        symbols,
        exchanges: parseCsvList(sp.get("exchanges")),
        venue_mode,
        funding_interval_filter,
        min_net_8h_funding_pct: parseNum(
          sp.get("min_net_8h_funding_pct"),
          0.03
        )!,
        min_gross_open_spread_pct: parseNum(
          sp.get("min_gross_open_spread_pct"),
          -0.15
        )!,
        max_breakeven_hold_hours: Math.max(
          0,
          parseNum(sp.get("max_breakeven_hold_hours"), 24)!
        ),
        min_coverage_pct: Math.min(
          100,
          Math.max(0, parseNum(sp.get("min_coverage_pct"), 85)!)
        ),
        min_top_book_usdt: Math.max(
          0,
          parseNum(sp.get("min_top_book_usdt"), 500)!
        ),
        executable_only: parseBool(sp.get("executable_only"), true),
        exclude_funding_traps: parseBool(
          sp.get("exclude_funding_traps"),
          true
        ),
        sort_by,
        limit: Math.min(
          25,
          Math.max(1, Math.trunc(parseNum(sp.get("limit"), 10)!))
        ),
      });
      sendJson(res, method, 200, data, 5);
      return true;
    }

    if (path === "/api/agent/v1/pair-history") {
      const noQuery = Array.from(sp.keys()).length === 0;
      const symbol = noQuery ? "BTC" : (sp.get("symbol") || "").trim();
      const long_exchange = noQuery
        ? "lighter"
        : (sp.get("long_exchange") || "").trim();
      const short_exchange = noQuery
        ? "hyperliquid"
        : (sp.get("short_exchange") || "").trim();
      if (!symbol || !long_exchange || !short_exchange) {
        sendJson(
          res,
          method,
          400,
          {
            error: "missing_required_parameters",
            required: ["symbol", "long_exchange", "short_exchange"],
          },
          10
        );
        return true;
      }
      onEvent("rest:pair-history", [symbol.toUpperCase()]);
      const data = await cloud.getPairHistory({
        symbol,
        long_exchange,
        long_contract: sp.get("long_contract")?.trim() || undefined,
        short_exchange,
        short_contract: sp.get("short_contract")?.trim() || undefined,
        window: parseWindow(sp.get("window"), "7d"),
        event_threshold_pct: parseNum(sp.get("event_threshold_pct"), 0.25)!,
      });
      sendJson(res, method, 200, data, 10);
      return true;
    }

    if (path === "/api/agent/v1/simulate-pnl") {
      const noQuery = Array.from(sp.keys()).length === 0;
      const symbol = noQuery ? "BTC" : (sp.get("symbol") || "").trim();
      const long_exchange = noQuery
        ? "lighter"
        : (sp.get("long_exchange") || "").trim();
      const short_exchange = noQuery
        ? "hyperliquid"
        : (sp.get("short_exchange") || "").trim();
      if (!symbol || !long_exchange || !short_exchange) {
        sendJson(
          res,
          method,
          400,
          {
            error: "missing_required_parameters",
            required: ["symbol", "long_exchange", "short_exchange"],
          },
          10
        );
        return true;
      }
      onEvent("rest:simulate-pnl", [symbol.toUpperCase()]);
      const data = await cloud.simulateNetPnl({
        symbol,
        long_exchange,
        long_contract: sp.get("long_contract")?.trim() || undefined,
        short_exchange,
        short_contract: sp.get("short_contract")?.trim() || undefined,
        per_leg_usdt: Math.max(
          10,
          parseNum(
            sp.get("per_leg_usdt") ??
              sp.get("notional_per_leg_usdt") ??
              sp.get("notional_usdt"),
            1000
          )!
        ),
        leverage: Math.min(
          20,
          Math.max(1, parseNum(sp.get("leverage"), 2)!)
        ),
        expected_holding_mins: Math.min(
          10080,
          Math.max(0, Math.trunc(parseNum(sp.get("expected_holding_mins"), 60)!))
        ),
        target_exit_spread_pct: parseNum(sp.get("target_exit_spread_pct")),
        long_fee_bps: parseNum(sp.get("long_fee_bps")),
        short_fee_bps: parseNum(sp.get("short_fee_bps")),
      });
      sendJson(res, method, 200, data, 5);
      return true;
    }

    sendJson(
      res,
      method,
      404,
      {
        error: "not_found",
        openapi_spec: "https://marsedge.vip/openapi.json",
      },
      60
    );
    return true;
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    sendJson(res, method, 400, { error: message }, 5);
    return true;
  }
}
