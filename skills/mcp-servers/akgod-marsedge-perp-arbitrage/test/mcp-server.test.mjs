import assert from "node:assert/strict";
import test from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import {
  DEFAULT_TAKER_BPS,
  calcMarsEdgeTokenFee,
  estimateRoundtripFeePct,
  normalizeExchangeId,
} from "../dist/fees.js";
import {
  buildPairChartUrl,
  evaluatePairFunding,
  lookupLegFunding,
  projectHoldingFunding,
} from "../dist/funding.js";
import { createMarsEdgeHttpServer } from "../dist/httpServer.js";
import { VERSION, createMarsEdgeMcpServer } from "../dist/index.js";

test("normalizeExchangeId resolves canonical venues and aliases", () => {
  assert.equal(normalizeExchangeId("Hyperliquid"), "hyperliquid");
  assert.equal(normalizeExchangeId("polymarket_perps"), "polymarket");
  assert.equal(normalizeExchangeId("kalshi_perps"), "kalshi");
  assert.throws(() => normalizeExchangeId("unknown_venue"));
});

test("4-leg round-trip fee and service token math are exact", () => {
  assert.equal(DEFAULT_TAKER_BPS.hyperliquid, 4.5);
  assert.equal(DEFAULT_TAKER_BPS.lighter, 0.0);
  assert.equal(estimateRoundtripFeePct("hyperliquid", "lighter"), 0.098);
  assert.equal(calcMarsEdgeTokenFee(1000, 4), 0.08);
});

test("bilateral funding carry, imminent FUNDING_TRAP detection, and holding projections are exact", () => {
  const nowMs = 1_798_105_200_000; // exact hour boundary
  const mockDoc = {
    updatedAt: nowMs,
    venueCount: 3,
    contractCount: 3,
    venues: {
      // Hyperliquid 1h funding: +1.5 bps (+0.015%/h), settles in 20m
      hyperliquid: { "xyz:NVDA": [1.5, 1, nowMs + 20 * 60_000] },
      // Binance 8h funding: +1.0 bps (+0.01%/8h), settles in 180m
      binance: { BTCUSDT: [1.0, 8, nowMs + 180 * 60_000] },
      // Bybit 4h funding: -60 bps (-0.60%/4h => Short pays 0.60%!), settles in 18m
      bybit: { ALTUSDT: [-60.0, 4, nowMs + 18 * 60_000] },
    },
  };

  // 1. Mixed interval 8h normalization: Long Binance (+0.01%/8h => pays 0.01%) + Short Hyperliquid (+0.015%/1h => earns 0.12%/8h) => +0.11%/8h
  const longBin = lookupLegFunding(mockDoc, "binance", "BTCUSDT", nowMs);
  const shortHl = lookupLegFunding(mockDoc, "hyperliquid", "xyz:NVDA", nowMs);
  const healthyEval = evaluatePairFunding(longBin, shortHl, 0.35);
  assert.equal(healthyEval.net_funding_8h_equiv_pct, 0.11);
  assert.equal(healthyEval.imminent_45m_net_funding_pct, 0.015);
  assert.equal(healthyEval.is_funding_trap, false);

  // 2. Hard FUNDING_TRAP: Long Binance (+0.01% in 180m) + Short Bybit (-0.60% in 18m => Short pays 0.60%!)
  const shortBybit = lookupLegFunding(mockDoc, "bybit", "ALTUSDT", nowMs);
  const trapEval = evaluatePairFunding(longBin, shortBybit, 0.45);
  assert.equal(trapEval.is_funding_trap, true);
  assert.equal(trapEval.imminent_45m_net_funding_pct, -0.6);
  assert.match(trapEval.trap_reason, /Short pays 0\.6% in 18m/);

  // 3. Holding projection across 60 mins on 1000 USDT/leg: crosses 1 Bybit settlement (-6 USDT), 0 Binance settlements
  const proj60m = projectHoldingFunding(longBin, shortBybit, 60, 1000, nowMs);
  assert.equal(proj60m.long_settlements, 0);
  assert.equal(proj60m.short_settlements, 1);
  assert.equal(proj60m.projected_funding_net_pct, -0.6);
  assert.equal(proj60m.projected_funding_net_usdt, -6);

  // 4. Holding projection across 300 mins (5h): crosses 1 Binance (at 180m) and 2 Bybit (at 18m and 258m)
  const proj300m = projectHoldingFunding(longBin, shortBybit, 300, 1000, nowMs);
  assert.equal(proj300m.long_settlements, 1);
  assert.equal(proj300m.short_settlements, 2);
  assert.equal(proj300m.projected_funding_net_pct, -1.21);
  assert.equal(proj300m.projected_funding_net_usdt, -12.1);
});

test("buildPairChartUrl formats exact two-leg modal deep links", () => {
  const url = buildPairChartUrl({
    webUrl: "https://marsedge.vip",
    lang: "en",
    symbol: "NVDA",
    longVenue: "hyperliquid",
    longContract: "xyz:NVDA",
    shortVenue: "lighter",
    shortContract: "NVDA-USDC",
    range: "7d",
  });
  assert.equal(
    url,
    "https://marsedge.vip/en/spread/?asset=NVDA&long=hyperliquid%7Cxyz%3ANVDA&short=lighter%7CNVDA-USDC&range=7d#board"
  );
});

test("MCP server v1.1.0 registers all 7 tools with funding args over in-memory transport", async () => {
  assert.equal(VERSION, "1.1.0");
  const server = createMarsEdgeMcpServer();
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  const client = new Client({ name: "unit-test-client", version: "1.1.0" });

  await Promise.all([
    server.connect(serverTransport),
    client.connect(clientTransport),
  ]);

  const { tools } = await client.listTools();
  const names = tools.map((t) => t.name);
  assert.deepEqual(names, [
    "marsedge_scan_spreads",
    "marsedge_get_pair_history",
    "marsedge_simulate_net_pnl",
    "marsedge_bot_overview",
    "marsedge_bot_diagnose_logs",
    "marsedge_bot_configure_strategy",
    "marsedge_bot_set_run_state",
  ]);

  const scanTool = tools.find((t) => t.name === "marsedge_scan_spreads");
  assert.ok(scanTool.inputSchema.properties.exclude_funding_traps);
  const simTool = tools.find((t) => t.name === "marsedge_simulate_net_pnl");
  assert.ok(simTool.inputSchema.properties.expected_holding_mins);

  const botOverview = await client.callTool({
    name: "marsedge_bot_overview",
    arguments: { pnl_lookback: "24h" },
  });
  const parsed = JSON.parse(botOverview.content[0].text);
  assert.equal(parsed.configured, false);

  await client.close();
  await server.close();
});

test("Remote Streamable HTTP MCP server v1.1.0 serves GET metadata and POST MCP tools/list", async () => {
  const httpServer = createMarsEdgeHttpServer();
  await new Promise((resolve) => httpServer.listen(0, "127.0.0.1", resolve));
  const addr = httpServer.address();
  const baseUrl = `http://127.0.0.1:${addr.port}/mcp`;

  try {
    const metaResp = await fetch(baseUrl, {
      headers: { Accept: "application/json" },
    });
    assert.equal(metaResp.status, 200);
    const meta = await metaResp.json();
    assert.equal(meta.protocol, "mcp-streamable-http");
    assert.equal(meta.version, "1.1.0");
    assert.equal(meta.tools.length, 3);

    const client = new Client({ name: "http-test-client", version: "1.1.0" });
    const transport = new StreamableHTTPClientTransport(new URL(baseUrl));
    await client.connect(transport);
    const { tools } = await client.listTools();
    assert.deepEqual(
      tools.map((t) => t.name),
      [
        "marsedge_scan_spreads",
        "marsedge_get_pair_history",
        "marsedge_simulate_net_pnl",
      ]
    );
    await client.close();
  } finally {
    await new Promise((resolve) => httpServer.close(resolve));
  }
});
