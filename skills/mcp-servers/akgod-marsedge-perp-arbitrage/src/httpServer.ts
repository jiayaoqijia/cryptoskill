#!/usr/bin/env node
import { realpathSync } from "node:fs";
import { appendFile } from "node:fs/promises";
import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { VERSION, createMarsEdgeMcpServer } from "./index.js";
import { handleOpenApiRestRequest } from "./openapi.js";

const HOST = process.env.HOST || "127.0.0.1";
const PORT = Number(process.env.PORT || "3015");
const MCP_EVENT_LOG = process.env.MCP_EVENT_LOG || "";

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
  "Access-Control-Allow-Headers":
    "Content-Type, Accept, Authorization, MCP-Protocol-Version, Mcp-Session-Id, Last-Event-Id",
  "Access-Control-Expose-Headers": "Mcp-Session-Id, MCP-Protocol-Version",
};

const SERVER_INFO_DOC = {
  name: "vip.marsedge/marsedge",
  title: "MarsEdge Perpetual Spread & Funding Arbitrage Remote MCP Server",
  version: VERSION,
  protocol: "mcp-streamable-http",
  endpoint: "https://marsedge.vip/mcp",
  authentication:
    "none (zero-key public 1s orderbook, 13-venue funding carry/trap & 30d historical mean tools)",
  documentation: "https://marsedge.vip/SKILL.md",
  skill_url: "https://marsedge.vip/skill.md",
  mcp_guide_en: "https://marsedge.vip/en/spread/mcp/",
  mcp_guide_zh: "https://marsedge.vip/spread/mcp/",
  live_briefing_en: "https://marsedge.vip/en/spread/live.md",
  live_briefing_zh: "https://marsedge.vip/spread/live.md",
  llms_txt: "https://marsedge.vip/llms.txt",
  llms_full_txt: "https://marsedge.vip/llms-full.txt",
  openapi_spec: "https://marsedge.vip/openapi.json",
  rest_endpoints: {
    spreads: "https://marsedge.vip/api/agent/v1/spreads",
    funding_carry: "https://marsedge.vip/api/agent/v1/funding-carry",
    pair_history: "https://marsedge.vip/api/agent/v1/pair-history",
    simulate_pnl: "https://marsedge.vip/api/agent/v1/simulate-pnl",
    venues: "https://marsedge.vip/api/agent/v1/venues",
  },
  ai_plugin_manifest: "https://marsedge.vip/.well-known/ai-plugin.json",
  mcp_server_card: "https://marsedge.vip/.well-known/mcp/server-card.json",
  a2a_agent_card: "https://marsedge.vip/.well-known/agent-card.json",
  website: "https://marsedge.vip/en/spread/",
  website_zh: "https://marsedge.vip/spread/",
  strategy_hubs: {
    funding_rate_arbitrage: "https://marsedge.vip/en/spread/funding-rate-arbitrage/",
    tools_comparison: "https://marsedge.vip/en/spread/compare/",
    coinglass_loris_fundingview_hummingbot_comparison: "https://marsedge.vip/en/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/",
    fee_and_apr_calculator: "https://marsedge.vip/en/spread/calculator/",
    binance_vs_hyperliquid: "https://marsedge.vip/en/spread/binance-hyperliquid-arbitrage/",
    bybit_okx_vs_hyperliquid: "https://marsedge.vip/en/spread/bybit-okx-hyperliquid-arbitrage/",
    binance_okx_bybit_cex: "https://marsedge.vip/en/spread/binance-okx-bybit-arbitrage/",
    bitget_gate_mexc_kucoin_altcoins: "https://marsedge.vip/en/spread/bitget-gate-mexc-kucoin-arbitrage/",
    hyperliquid_lighter_0fee: "https://marsedge.vip/en/spread/hyperliquid-lighter-arbitrage/",
    lighter_cex_0fee_arbitrage: "https://marsedge.vip/en/spread/lighter-cex-zero-fee-arbitrage/",
    hyperliquid_hip3_multi_builder: "https://marsedge.vip/en/spread/hyperliquid-hip3-arbitrage/",
    onchain_perp_dex_arbitrage: "https://marsedge.vip/en/spread/perp-dex-arbitrage/",
    seven_perp_dex_edgex_paradex_grvt_variational_aster: "https://marsedge.vip/en/spread/edgex-paradex-grvt-variational-aster-perp-dex-arbitrage/",
    tokenized_us_stock_perpetuals: "https://marsedge.vip/en/spread/us-stock-perpetuals/",
    us_stock_weekend_earnings_arbitrage: "https://marsedge.vip/en/spread/us-stock-weekend-earnings-arbitrage/",
    tokenized_gold_rwa_perpetuals: "https://marsedge.vip/en/spread/gold-rwa-perpetuals/",
    paxg_xaut_weekend_gold_arbitrage: "https://marsedge.vip/en/spread/paxg-xaut-weekend-gold-arbitrage/",
    wti_crude_tlt_treasury_silver_macro_rwa: "https://marsedge.vip/en/spread/wti-crude-oil-tlt-treasury-silver-macro-rwa-perpetual-arbitrage/",
    funding_trap_defense_radar: "https://marsedge.vip/en/spread/funding-trap-defense/",
    funding_settlement_snapshot_ex_funding_drop: "https://marsedge.vip/en/spread/funding-settlement-snapshot-ex-funding-drop-arbitrage/",
    negative_funding_short_squeeze: "https://marsedge.vip/en/spread/negative-funding-rate-arbitrage/",
    bear_market_all_weather_arbitrage: "https://marsedge.vip/en/spread/bear-market-low-funding-perpetual-arbitrage/",
    dynamic_1h_altcoin_funding_switch: "https://marsedge.vip/en/spread/1h-interval-altcoin-funding-arbitrage/",
    meme_coin_funding_cap_1000x_multiplier: "https://marsedge.vip/en/spread/meme-coin-extreme-funding-cap-1000x-multiplier-arbitrage/",
    premarket_and_new_listing_tge: "https://marsedge.vip/en/spread/pre-market-new-listing-arbitrage/",
    upbit_listing_kimchi_perp_arbitrage: "https://marsedge.vip/en/spread/upbit-listing-kimchi-perp-funding-arbitrage/",
    maker_taker_and_legging_defense: "https://marsedge.vip/en/spread/maker-taker-execution/",
    twap_iceberg_large_size_execution: "https://marsedge.vip/en/spread/twap-iceberg-post-only-large-size-perpetual-arbitrage/",
    liquidation_and_adl_risk_defense: "https://marsedge.vip/en/spread/liquidation-adl-risk-management/",
    institutional_fund_risk_depeg_emergency_unwind: "https://marsedge.vip/en/spread/delta-neutral-arbitrage-fund-counterparty-depeg-emergency-unwind/",
    funding_portfolio_sizing_rebalancing: "https://marsedge.vip/en/spread/funding-arbitrage-portfolio-sizing/",
    cross_chain_usdc_usdt_arbitrum_rebalancing: "https://marsedge.vip/en/spread/cross-chain-usdc-usdt-arbitrum-hyperliquid-lighter-rebalancing/",
    perpetual_arbitrage_tax_pnl_subledger: "https://marsedge.vip/en/spread/perpetual-arbitrage-tax-pnl-accounting/",
    stablecoin_susde_vs_diy_yield: "https://marsedge.vip/en/spread/delta-neutral-stablecoin-yield/",
    hlp_binance_smart_arb_vs_diy: "https://marsedge.vip/en/spread/hyperliquid-hlp-binance-smart-arbitrage-vs-diy/",
    yield_bearing_margin_bfusd_usde: "https://marsedge.vip/en/spread/yield-bearing-margin-bfusd-usde-arbitrage/",
    spot_perp_vs_perp_perp_roe: "https://marsedge.vip/en/spread/spot-perp-vs-perp-perp-arbitrage/",
    coin_m_inverse_vs_usdt_linear_convexity: "https://marsedge.vip/en/spread/coin-m-inverse-vs-usdt-linear-perpetual-arbitrage/",
    quarterly_delivery_vs_perpetual_arbitrage: "https://marsedge.vip/en/spread/quarterly-delivery-futures-vs-perpetual-arbitrage/",
    deepseek_qwen_doubao_ai_workflow: "https://marsedge.vip/en/spread/deepseek-qwen-doubao-arbitrage/",
    ai_agent_7llm_arbitrage_prompt_library: "https://marsedge.vip/en/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/",
    docker_perpetual_arbitrage_bots: "https://marsedge.vip/en/spread/docker-perpetual-arbitrage-bot/",
    api_key_agent_wallet_passkey_security: "https://marsedge.vip/en/spread/arbitrage-bot-api-key-security-hyperliquid-agent-wallet/",
    aws_tokyo_vps_latency_colocation: "https://marsedge.vip/en/spread/aws-tokyo-vps-latency-colocation-perpetual-arbitrage/",
    tradingview_webhook_vs_native_bot: "https://marsedge.vip/en/spread/tradingview-webhook-vs-native-arbitrage-bot/",
    polymarket_kalshi_event_arbitrage: "https://marsedge.vip/en/spread/polymarket-kalshi-event-arbitrage/",
    cursor_cherry_studio_lobechat_mcp: "https://marsedge.vip/en/spread/cursor-cherry-studio-lobechat-mcp/",
    cli_agents_openclaw_mcp: "https://marsedge.vip/en/spread/claude-code-gemini-codex-openclaw-mcp/",
    openapi_coze_bailian_gpt_hub: "https://marsedge.vip/en/spread/openapi/",
    coze_dify_bailian_gpt_actions_tutorial: "https://marsedge.vip/en/spread/coze-dify-bailian-gpt-actions-arbitrage/",
    langchain_crewai_pydanticai_mastra_agents: "https://marsedge.vip/en/spread/langchain-crewai-pydanticai-arbitrage-agent/",
    vercel_ai_sdk_nextjs_cloudflare_workers_mcp: "https://marsedge.vip/en/spread/vercel-ai-sdk-nextjs-cloudflare-workers-mcp-arbitrage/",
    python_typescript_rest_api_guide: "https://marsedge.vip/en/spread/python-typescript-perpetual-arbitrage-api/",
    google_colab_jupyter_notebook: "https://marsedge.vip/en/spread/google-colab-jupyter-perpetual-arbitrage/",
    n8n_telegram_webhook_alerts: "https://marsedge.vip/en/spread/n8n-telegram-arbitrage-alerts/",
    usdt_usdc_basis_arbitrage: "https://marsedge.vip/en/spread/usdt-usdc-basis-arbitrage/",
    orderbook_vs_mark_price_backtest: "https://marsedge.vip/en/spread/perpetual-arbitrage-backtest-orderbook-vs-mark-price/",
    vip_fee_tiers_bnb_hype_staking: "https://marsedge.vip/en/spread/vip-fee-tiers-bnb-hype-staking-arbitrage/",
    quant_formula_glossary: "https://marsedge.vip/en/spread/glossary/",
    self_hosted_execution_bot: "https://marsedge.vip/en/automation/",
  },
  local_stdio_package: "https://marsedge.vip/mcp/marsedge-mcp-server.tgz",
  github: "https://github.com/akgod/marsedge-mcp",
  glama_connector: "https://glama.ai/mcp/connectors/vip.marsedge/marsedge",
  tools: [
    {
      name: "marsedge_scan_spreads",
      description:
        "Scan live 1-second perpetual futures entry spreads across 15 CEX & Perp DEX venues (Crypto + US Stocks/ETFs like NVDA, TSLA, AAPL, MSFT, MSTR, COIN, QQQ) ranked against 1h-30d directional historical means with bilateral funding rates and FUNDING_TRAP detection.",
    },
    {
      name: "marsedge_scan_funding_carry",
      description:
        "Scan delta-neutral perpetual funding-rate carry opportunities across 13 executable CEX & Perp DEX venues ranked by annualized 8h-normalized net funding APR and 4-leg fee breakeven holding hours.",
    },
    {
      name: "marsedge_get_pair_history",
      description:
        "Compute weighted 1h-30d spread percentiles (p10-p99), z-score, 1s valid sample coverage, bilateral funding carry & APR snapshot, and excursion reversion velocity for a directional contract pair.",
    },
    {
      name: "marsedge_simulate_net_pnl",
      description:
        "Simulate 4-leg round-trip net profit in USDT after exchange fees, top-of-book depth slippage, service costs, and projected discrete funding settlements across expected_holding_mins.",
    },
  ],
  resources: [
    "marsedge://skill/perp-arbitrage",
    "marsedge://market/venues-fees",
  ],
  prompts: [
    "scan-actionable-perp-spreads",
    "scan-delta-neutral-funding-carry",
    "audit-tokenized-us-stock-perps",
  ],
  quickstart: {
    mcpServers_http: {
      mcpServers: {
        marsedge: {
          url: "https://marsedge.vip/mcp",
        },
      },
    },
    claude_code_cli:
      "claude mcp add --transport http marsedge https://marsedge.vip/mcp",
    local_npx_stdio: "npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz",
  },
};

function logMcpRpcEvent(req: IncomingMessage, body: unknown) {
  if (!MCP_EVENT_LOG) return;
  const msgs = Array.isArray(body) ? body : [body];
  const ip = String(
    req.headers["x-real-ip"] ||
      req.headers["x-forwarded-for"] ||
      req.socket.remoteAddress ||
      ""
  )
    .split(",")[0]
    .trim();
  const ua = String(req.headers["user-agent"] || "").slice(0, 160);
  const ts = Math.floor(Date.now() / 1000);
  const lines: string[] = [];
  for (const msg of msgs) {
    if (!msg || typeof msg !== "object") continue;
    const rec = msg as Record<string, unknown>;
    const rpcMethod = typeof rec.method === "string" ? rec.method : "unknown";
    const params =
      rec.params && typeof rec.params === "object"
        ? (rec.params as Record<string, unknown>)
        : undefined;
    const tool =
      rpcMethod === "tools/call" && typeof params?.name === "string"
        ? params.name
        : undefined;
    const args =
      params?.arguments && typeof params.arguments === "object"
        ? (params.arguments as Record<string, unknown>)
        : undefined;
    const symbols: string[] = [];
    if (typeof args?.symbol === "string" && args.symbol.trim()) {
      symbols.push(args.symbol.trim().toUpperCase());
    }
    if (Array.isArray(args?.symbols)) {
      for (const s of args.symbols) {
        if (typeof s === "string" && s.trim()) {
          symbols.push(s.trim().toUpperCase());
        }
      }
    }
    lines.push(
      JSON.stringify({
        ts,
        ip,
        ua,
        rpc_method: rpcMethod,
        tool,
        symbols: symbols.slice(0, 10),
      })
    );
  }
  if (lines.length) {
    appendFile(MCP_EVENT_LOG, lines.join("\n") + "\n").catch(() => {});
  }
}

function applyCors(res: ServerResponse) {
  for (const [k, v] of Object.entries(CORS_HEADERS)) {
    res.setHeader(k, v);
  }
}

export function createMarsEdgeHttpServer() {
  return createServer(async (req: IncomingMessage, res: ServerResponse) => {
    applyCors(res);
    const method = req.method || "GET";
    const url = new URL(req.url || "/", "http://127.0.0.1");
    const path = url.pathname.replace(/\/+$/, "") || "/";

    if (method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    if (path === "/health" || path === "/healthz") {
      res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
      if (method === "HEAD") {
        res.end();
        return;
      }
      res.end(
        JSON.stringify({
          ok: true,
          service: "marsedge-mcp-http",
          version: VERSION,
        })
      );
      return;
    }

    const handledRest = await handleOpenApiRestRequest(
      req,
      res,
      url,
      path,
      (endpoint, symbols) => {
        logMcpRpcEvent(req, {
          method: endpoint,
          params: { name: endpoint, arguments: { symbols } },
        });
      }
    );
    if (handledRest) {
      return;
    }

    if (
      path === "/.well-known/glama.json" ||
      path === "/mcp/.well-known/glama.json"
    ) {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=3600",
      });
      if (method === "HEAD") {
        res.end();
        return;
      }
      res.end(
        JSON.stringify(
          {
            $schema: "https://glama.ai/mcp/schemas/connector.json",
            maintainers: [{ email: "support@marsedge.vip" }],
          },
          null,
          2
        )
      );
      return;
    }

    if (
      path === "/.well-known/mcp/server-card.json" ||
      path === "/mcp/server-card" ||
      path === "/mcp/server-card.json" ||
      path === "/discovery/resources" ||
      path === "/mcp/discovery/resources"
    ) {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=3600",
      });
      if (method === "HEAD") {
        res.end();
        return;
      }
      res.end(
        JSON.stringify(
          {
            serverInfo: {
              name: SERVER_INFO_DOC.name,
              title: SERVER_INFO_DOC.title,
              version: VERSION,
              websiteUrl: SERVER_INFO_DOC.website,
              documentationUrl: SERVER_INFO_DOC.documentation,
            },
            transports: [
              {
                type: "streamable-http",
                url: SERVER_INFO_DOC.endpoint,
                authentication: "none",
              },
              {
                type: "stdio",
                command: "npx",
                args: ["-y", SERVER_INFO_DOC.local_stdio_package],
              },
            ],
            tools: SERVER_INFO_DOC.tools,
            resources: [
              {
                uri: "marsedge://skill/perp-arbitrage",
                mimeType: "text/markdown",
                name: "Universal Quant Arbitrage Skill",
              },
              {
                uri: "marsedge://market/venues-fees",
                mimeType: "application/json",
                name: "15-Venue Default Taker Fee & Execution Schedule",
              },
            ],
            prompts: [
              {
                name: "scan-actionable-perp-spreads",
                description:
                  "5-gate cross-venue perpetual spread arbitrage scan excluding funding traps.",
              },
              {
                name: "scan-delta-neutral-funding-carry",
                description:
                  "High-APR delta-neutral funding carry scan with breakeven hold-hour verification.",
              },
              {
                name: "audit-tokenized-us-stock-perps",
                description:
                  "Cross-venue tokenized US stock & ETF perpetual arbitrage audit (NVDA, TSLA, AAPL, MSFT, MSTR, COIN, QQQ, SPY).",
              },
            ],
          },
          null,
          2
        )
      );
      return;
    }

    if (
      path === "/.well-known/skills/index.json" ||
      path === "/.well-known/agent-skills/index.json"
    ) {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=3600",
      });
      if (method === "HEAD") {
        res.end();
        return;
      }
      res.end(
        JSON.stringify(
          {
            version: "1.0",
            skills: [
              {
                name: "marsedge-perp-arbitrage",
                title: "MarsEdge Crypto & Tokenized Stock Perpetual Spread & Funding Arbitrage Skill",
                description:
                  "Zero-key 15-venue 1-second L1 order-book spread scanner, 13-venue 8h-normalized funding carry APR & <=45m FUNDING_TRAP detector, 30-day ClickHouse p10-p99 spread distribution, and 4-leg net PnL simulator.",
                url: "https://marsedge.vip/skill.md",
                mcp_endpoint: "https://marsedge.vip/mcp",
                openapi_url: "https://marsedge.vip/openapi.json",
                authentication: "none",
              },
            ],
          },
          null,
          2
        )
      );
      return;
    }

    if (
      path === "/.well-known/api-catalog" ||
      path === "/.well-known/ai-catalog.json" ||
      path === "/.well-known/agent-descriptions" ||
      path === "/.well-known/ard.json"
    ) {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=3600",
      });
      if (method === "HEAD") {
        res.end();
        return;
      }
      res.end(
        JSON.stringify(
          {
            name: SERVER_INFO_DOC.name,
            title: SERVER_INFO_DOC.title,
            version: VERSION,
            authentication: "none",
            mcp_endpoint: SERVER_INFO_DOC.endpoint,
            openapi_spec: SERVER_INFO_DOC.openapi_spec,
            skill_markdown: SERVER_INFO_DOC.skill_url,
            mcp_server_card: SERVER_INFO_DOC.mcp_server_card,
            a2a_agent_card: SERVER_INFO_DOC.a2a_agent_card,
            llms_txt: SERVER_INFO_DOC.llms_txt,
            linkset: [
              {
                anchor: "https://marsedge.vip/api/agent/v1/",
                "service-desc": [
                  {
                    href: "https://marsedge.vip/openapi.json",
                    type: "application/openapi+json",
                  },
                ],
                "service-doc": [
                  {
                    href: "https://marsedge.vip/en/spread/openapi/",
                    type: "text/html",
                  },
                ],
              },
            ],
          },
          null,
          2
        )
      );
      return;
    }

    if (
      path !== "/mcp" &&
      path !== "/api/mcp" &&
      path !== "/mcp/v1" &&
      path !== "/api/mcp/v1"
    ) {
      res.writeHead(404, { "Content-Type": "application/json; charset=utf-8" });
      if (method === "HEAD") {
        res.end();
        return;
      }
      res.end(
        JSON.stringify({
          error: "not_found",
          endpoint: "https://marsedge.vip/mcp",
        })
      );
      return;
    }

    if (method === "DELETE") {
      res.writeHead(204);
      res.end();
      return;
    }

    if (method === "HEAD") {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=300",
      });
      res.end();
      return;
    }

    if (method === "GET") {
      const accept = (req.headers.accept || "").toLowerCase();
      if (
        accept.includes("text/event-stream") &&
        !accept.includes("text/html") &&
        !accept.includes("application/json") &&
        !accept.includes("*/*")
      ) {
        res.writeHead(405, {
          Allow: "GET, HEAD, POST, DELETE, OPTIONS",
          "Content-Type": "application/json; charset=utf-8",
        });
        res.end(
          JSON.stringify({
            jsonrpc: "2.0",
            error: {
              code: -32000,
              message:
                "Stateless MCP endpoint: send JSON-RPC requests via HTTP POST.",
            },
            id: null,
          })
        );
        return;
      }
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=300",
      });
      res.end(JSON.stringify(SERVER_INFO_DOC, null, 2));
      return;
    }

    if (method !== "POST") {
      res.writeHead(405, {
        Allow: "GET, HEAD, POST, DELETE, OPTIONS",
        "Content-Type": "application/json; charset=utf-8",
      });
      res.end(JSON.stringify({ error: "method_not_allowed" }));
      return;
    }

    const chunks: Buffer[] = [];
    let total = 0;
    for await (const chunk of req) {
      const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
      total += buf.length;
      if (total > 65536) {
        res.writeHead(413, {
          "Content-Type": "application/json; charset=utf-8",
        });
        res.end(JSON.stringify({ error: "payload_too_large" }));
        return;
      }
      chunks.push(buf);
    }

    let parsedBody: unknown;
    try {
      parsedBody = JSON.parse(Buffer.concat(chunks).toString("utf-8"));
    } catch {
      res.writeHead(400, { "Content-Type": "application/json; charset=utf-8" });
      res.end(
        JSON.stringify({
          jsonrpc: "2.0",
          error: { code: -32700, message: "Parse error" },
          id: null,
        })
      );
      return;
    }

    const accept = (req.headers.accept || "").toLowerCase();
    if (
      !accept.includes("application/json") ||
      !accept.includes("text/event-stream")
    ) {
      req.headers.accept = "application/json, text/event-stream";
    }

    logMcpRpcEvent(req, parsedBody);

    // Support non-standard directory discovery probe (`server/discover`) used by
    // AIVE-MCP-Discover and modelmarket.dev census crawlers without requiring prior initialize.
    if (
      parsedBody &&
      typeof parsedBody === "object" &&
      !Array.isArray(parsedBody) &&
      (parsedBody as Record<string, unknown>).method === "server/discover"
    ) {
      const rpcId =
        "id" in (parsedBody as Record<string, unknown>)
          ? (parsedBody as Record<string, unknown>).id
          : null;
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
      });
      res.end(
        JSON.stringify({
          jsonrpc: "2.0",
          id: rpcId ?? null,
          result: SERVER_INFO_DOC,
        })
      );
      return;
    }

    const mcpServer = createMarsEdgeMcpServer({ includeBotTools: false });
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
      enableJsonResponse: true,
    });

    res.on("close", () => {
      transport.close().catch(() => {});
      mcpServer.close().catch(() => {});
    });

    try {
      await mcpServer.connect(transport);
      await transport.handleRequest(req, res, parsedBody);
    } catch {
      if (!res.headersSent) {
        res.writeHead(500, {
          "Content-Type": "application/json; charset=utf-8",
        });
        res.end(
          JSON.stringify({
            jsonrpc: "2.0",
            error: { code: -32603, message: "Internal MCP error" },
            id: null,
          })
        );
      }
    }
  });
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
  const srv = createMarsEdgeHttpServer();
  srv.listen(PORT, HOST, () => {
    console.log(
      `[marsedge-mcp-http v${VERSION}] Listening on http://${HOST}:${PORT}/mcp`
    );
  });
}
