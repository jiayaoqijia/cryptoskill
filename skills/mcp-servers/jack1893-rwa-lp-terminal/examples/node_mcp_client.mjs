#!/usr/bin/env node
// Zero-dependency Node.js (18+) quickstart for RWA LP Pools REST API & Remote MCP Server.
// Docs: https://rwalp.app/docs | OpenAPI: https://rwalp.app/openapi.json

const BASE_URL = 'https://rwalp.app';
const API_KEY = (process.env.RWALP_API_KEY || '').trim(); // Optional Pro API key

function buildHeaders(extra = {}) {
  return {
    Accept: 'application/json',
    ...(API_KEY ? { 'X-API-Key': API_KEY } : {}),
    ...extra,
  };
}

async function main() {
  // 1. REST API: Top Wide V3 tokenized stock LP pools across all 5 chains
  const restRes = await fetch(
    `${BASE_URL}/api/pools.json?mechanism=wide_v3&minTvl=20000&sort=fee1k20_7d&limit=5`,
    { headers: buildHeaders() },
  );
  const restData = await restRes.json();
  console.log('=== Top 5 Wide V3 RWA LP Pools (/api/pools.json) ===');
  for (const p of restData.pools || []) {
    console.log(
      `- ${p.pair} [${p.chain} · ${p.venue} · ${p.poolType}] TVL=$${p.tvlUsd.toLocaleString('en-US')} | 7d Net $/1k=$${p.feePer1k20_7d} | conc=${p.activeConc ?? 'n/a'}x`,
    );
  }

  // 2. Remote MCP Server: Run inspect_pool_risks via JSON-RPC 2.0
  const mcpRes = await fetch(`${BASE_URL}/mcp`, {
    method: 'POST',
    headers: buildHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({
      jsonrpc: '2.0',
      id: 1,
      method: 'tools/call',
      params: { name: 'inspect_pool_risks', arguments: { ticker: 'NVDA' } },
    }),
  });
  const mcpData = await mcpRes.json();
  console.log('\n=== MCP Risk Audit (inspect_pool_risks) ===');
  console.log(mcpData?.result?.content?.[0]?.text || JSON.stringify(mcpData, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
