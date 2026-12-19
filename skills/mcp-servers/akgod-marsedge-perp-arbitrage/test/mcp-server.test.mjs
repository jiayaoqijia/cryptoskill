import assert from "node:assert/strict";
import test from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import {
  DEFAULT_TAKER_BPS,
  calcMarsEdgeTokenFee,
  estimateRoundtripFeePct,
  normalizeExchangeId,
} from "../dist/fees.js";
import { createMarsEdgeMcpServer } from "../dist/index.js";

test("normalizeExchangeId resolves canonical venues and aliases", () => {
  assert.equal(normalizeExchangeId("Hyperliquid"), "hyperliquid");
  assert.equal(normalizeExchangeId("polymarket_perps"), "polymarket");
  assert.equal(normalizeExchangeId("kalshi_perps"), "kalshi");
  assert.throws(() => normalizeExchangeId("unknown_venue"));
});

test("4-leg round-trip fee and service token math are exact", () => {
  // Hyperliquid (4.5 bps) + Lighter (0 bps) => 2 * (0.045% + 0%) + 0.008% = 0.098%
  assert.equal(DEFAULT_TAKER_BPS.hyperliquid, 4.5);
  assert.equal(DEFAULT_TAKER_BPS.lighter, 0.0);
  assert.equal(estimateRoundtripFeePct("hyperliquid", "lighter"), 0.098);
  // 1000 USDT/leg * 4 legs * 0.00002 = 0.08
  assert.equal(calcMarsEdgeTokenFee(1000, 4), 0.08);
});

test("MCP server registers all 7 tools over in-memory MCP transport", async () => {
  const server = createMarsEdgeMcpServer();
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  const client = new Client({ name: "unit-test-client", version: "1.0.0" });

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

  // Verify local unconfigured bot overview returns clean deterministic JSON without network calls
  const botOverview = await client.callTool({
    name: "marsedge_bot_overview",
    arguments: { pnl_lookback: "24h" },
  });
  const parsed = JSON.parse(botOverview.content[0].text);
  assert.equal(parsed.configured, false);

  await client.close();
  await server.close();
});
