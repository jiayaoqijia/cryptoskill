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
  annualizedCarryAprPct,
  buildPairChartUrl,
  calcBreakevenHoldHours,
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

test("bilateral funding carry, -USDG suffix lookup, APR, breakeven hours, and FUNDING_TRAP math are exact", () => {
  const nowMs = 1_798_105_200_000;
  const mockDoc = {
    updatedAt: nowMs,
    venueCount: 4,
    contractCount: 4,
    venues: {
      hyperliquid: { "xyz:NVDA": [1.5, 1, nowMs + 20 * 60_000] },
      binance: { BTCUSDT: [1.0, 8, nowMs + 180 * 60_000] },
      bybit: { ALTUSDT: [-60.0, 4, nowMs + 18 * 60_000] },
      // Bare base ticker fallback for Lighter RH -USDG tokenized equity contracts
      lighter_rh: { AAPL: [-2.0, 1, nowMs + 35 * 60_000] },
    },
  };

  // 0. Suffix fallback: AAPL-USDG resolves bare 'AAPL' entry (-2.0 bps/h = -0.02%/h)
  const aaplRh = lookupLegFunding(mockDoc, "lighter_rh", "AAPL-USDG", nowMs);
  assert.ok(aaplRh);
  assert.equal(aaplRh.rate_pct, -0.02);
  assert.equal(aaplRh.interval_h, 1);

  // 1. Mixed interval 8h normalization + APR + breakeven hours
  const longBin = lookupLegFunding(mockDoc, "binance", "BTCUSDT", nowMs);
  const shortHl = lookupLegFunding(mockDoc, "hyperliquid", "xyz:NVDA", nowMs);
  const healthyEval = evaluatePairFunding(longBin, shortHl, 0.35);
  assert.equal(healthyEval.net_funding_8h_equiv_pct, 0.11);
  assert.equal(annualizedCarryAprPct(0.11), 120.45);
  // If gross entry spread (+0.12%) >= 4-leg fee (0.098%), breakeven hold hours is 0
  assert.equal(calcBreakevenHoldHours(0.12, 0.098, 0.11), 0);
  // If gross entry spread is -0.012% and 4-leg fee is 0.098%, deficit = 0.11% => 8 hours at 0.11%/8h
  assert.equal(calcBreakevenHoldHours(-0.012, 0.098, 0.11), 8);
  assert.equal(healthyEval.is_funding_trap, false);

  // 2. Hard FUNDING_TRAP
  const shortBybit = lookupLegFunding(mockDoc, "bybit", "ALTUSDT", nowMs);
  const trapEval = evaluatePairFunding(longBin, shortBybit, 0.45);
  assert.equal(trapEval.is_funding_trap, true);
  assert.equal(trapEval.imminent_45m_net_funding_pct, -0.6);

  // 3. Holding projection across 60 mins and 300 mins
  const proj60m = projectHoldingFunding(longBin, shortBybit, 60, 1000, nowMs);
  assert.equal(proj60m.long_settlements, 0);
  assert.equal(proj60m.short_settlements, 1);
  assert.equal(proj60m.projected_funding_net_usdt, -6);

  const proj300m = projectHoldingFunding(longBin, shortBybit, 300, 1000, nowMs);
  assert.equal(proj300m.long_settlements, 1);
  assert.equal(proj300m.short_settlements, 2);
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

test("MCP server v1.2.0 registers 8 tools, 2 resources, and 3 prompts over in-memory transport", async () => {
  assert.equal(VERSION, "1.2.0");
  const server = createMarsEdgeMcpServer();
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  const client = new Client({ name: "unit-test-client", version: "1.2.0" });

  await Promise.all([
    server.connect(serverTransport),
    client.connect(clientTransport),
  ]);

  const { tools } = await client.listTools();
  assert.deepEqual(
    tools.map((t) => t.name),
    [
      "marsedge_scan_spreads",
      "marsedge_scan_funding_carry",
      "marsedge_get_pair_history",
      "marsedge_simulate_net_pnl",
      "marsedge_bot_overview",
      "marsedge_bot_diagnose_logs",
      "marsedge_bot_configure_strategy",
      "marsedge_bot_set_run_state",
    ]
  );

  const { resources } = await client.listResources();
  assert.deepEqual(
    resources.map((r) => r.uri),
    ["marsedge://skill/perp-arbitrage", "marsedge://market/venues-fees"]
  );
  const feeRes = await client.readResource({
    uri: "marsedge://market/venues-fees",
  });
  const feeDoc = JSON.parse(feeRes.contents[0].text);
  assert.equal(feeDoc.venues.length, 15);

  const { prompts } = await client.listPrompts();
  assert.deepEqual(
    prompts.map((p) => p.name),
    [
      "scan-actionable-perp-spreads",
      "scan-delta-neutral-funding-carry",
      "audit-tokenized-us-stock-perps",
    ]
  );
  const promptOut = await client.getPrompt({
    name: "audit-tokenized-us-stock-perps",
    arguments: { tickers: "NVDA,AAPL" },
  });
  assert.match(promptOut.messages[0].content.text, /NVDA/);

  await client.close();
  await server.close();
});

test("Remote Streamable HTTP MCP server v1.2.0 serves 4 public tools, resources, and prompts", async () => {
  const httpServer = createMarsEdgeHttpServer();
  await new Promise((resolve) => httpServer.listen(0, "127.0.0.1", resolve));
  const addr = httpServer.address();
  const baseUrl = `http://127.0.0.1:${addr.port}/mcp`;

  try {
    const headMcp = await fetch(baseUrl, { method: "HEAD" });
    assert.equal(headMcp.status, 200);
    const headHealth = await fetch(`http://127.0.0.1:${addr.port}/healthz`, {
      method: "HEAD",
    });
    assert.equal(headHealth.status, 200);

    const metaResp = await fetch(baseUrl, {
      headers: { Accept: "application/json" },
    });
    assert.equal(metaResp.status, 200);
    const meta = await metaResp.json();
    assert.equal(meta.protocol, "mcp-streamable-http");
    assert.equal(meta.version, "1.2.0");
    assert.equal(meta.tools.length, 4);
    assert.equal(meta.live_briefing_en, "https://marsedge.vip/en/spread/live.md");
    assert.equal(
      meta.ai_plugin_manifest,
      "https://marsedge.vip/.well-known/ai-plugin.json"
    );
    assert.equal(meta.openapi_spec, "https://marsedge.vip/openapi.json");

    const openApiResp = await fetch(`http://127.0.0.1:${addr.port}/openapi.json`);
    assert.equal(openApiResp.status, 200);
    const openApiJson = await openApiResp.json();
    assert.equal(openApiJson.openapi, "3.0.3");
    assert.ok(openApiJson.paths["/api/agent/v1/spreads"]);
    assert.ok(openApiJson.paths["/api/agent/v1/funding-carry"]);
    const simParams =
      openApiJson.paths["/api/agent/v1/simulate-pnl"].get.parameters.map(
        (p) => p.name
      );
    assert.ok(simParams.includes("leverage"));
    const carryParams =
      openApiJson.paths["/api/agent/v1/funding-carry"].get.parameters.map(
        (p) => p.name
      );
    assert.ok(carryParams.includes("funding_interval_filter"));

    const serverCardResp = await fetch(
      `http://127.0.0.1:${addr.port}/mcp/server-card`
    );
    assert.equal(serverCardResp.status, 200);
    const serverCardJson = await serverCardResp.json();
    assert.equal(serverCardJson.serverInfo.name, "vip.marsedge/marsedge");

    const glamaSubResp = await fetch(
      `http://127.0.0.1:${addr.port}/mcp/.well-known/glama.json`
    );
    assert.equal(glamaSubResp.status, 200);

    const venuesResp = await fetch(
      `http://127.0.0.1:${addr.port}/api/agent/v1/venues`
    );
    assert.equal(venuesResp.status, 200);
    const venuesJson = await venuesResp.json();
    assert.equal(venuesJson.venues.length, 15);

    const notFoundRestResp = await fetch(
      `http://127.0.0.1:${addr.port}/api/agent/v1/unknown-route`
    );
    assert.equal(notFoundRestResp.status, 404);

    const discResp = await fetch(baseUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 99, method: "server/discover" }),
    });
    assert.equal(discResp.status, 200);
    const discJson = await discResp.json();
    assert.equal(discJson.id, 99);
    assert.equal(discJson.result.name, "vip.marsedge/marsedge");

    const client = new Client({ name: "http-test-client", version: "1.2.0" });
    const transport = new StreamableHTTPClientTransport(new URL(baseUrl));
    await client.connect(transport);
    const { tools } = await client.listTools();
    assert.deepEqual(
      tools.map((t) => t.name),
      [
        "marsedge_scan_spreads",
        "marsedge_scan_funding_carry",
        "marsedge_get_pair_history",
        "marsedge_simulate_net_pnl",
      ]
    );
    const { prompts } = await client.listPrompts();
    assert.equal(prompts.length, 3);
    await client.close();
  } finally {
    await new Promise((resolve) => httpServer.close(resolve));
  }
});
