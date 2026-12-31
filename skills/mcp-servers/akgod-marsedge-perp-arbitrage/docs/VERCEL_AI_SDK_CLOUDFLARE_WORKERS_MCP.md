# Vercel AI SDK (`@ai-sdk/mcp`), Next.js Edge & Cloudflare Workers Crypto Perpetual Arbitrage Agent Tutorial

Connect **Next.js App Router (`runtime = 'edge'`)**, **Vercel AI SDK (`@ai-sdk/mcp` `createMCPClient`)**, and **Cloudflare Workers / Cloudflare Agents SDK** directly to **`https://marsedge.vip/mcp`** — a real, zero-key, zero-auth **Streamable HTTP MCP server** (`$0`, no `Authorization` header, no `x402` paywall) covering 15 CEX & Perp DEX venues (Binance, OKX, Bybit, Bitget, Gate, MEXC, KuCoin, HTX, Hyperliquid + HIP-3, Lighter, Aster, EdgeX, Grvt, Variational, Paradex) across 800+ crypto, 24/7 tokenized US stock (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `MSTR`, `QQQ`), and gold (`PAXG`, `XAUT`) perpetual pairs.

- **English Web Guide**: https://marsedge.vip/en/spread/vercel-ai-sdk-nextjs-cloudflare-workers-mcp-arbitrage/
- **中文网页教程**: https://marsedge.vip/spread/vercel-ai-sdk-nextjs-cloudflare-workers-mcp-arbitrage/

---

## Why V8 Edge Agents Use `https://marsedge.vip/mcp`

1. **Works in V8 Isolates (`No child_process`)**: Cloudflare Workers and Next.js Edge Runtime cannot spawn `npx` `stdio` processes. `https://marsedge.vip/mcp` speaks stateless Streamable HTTP over standard Web `fetch`.
2. **Zero `fapi.binance.com` `HTTP 451` / `api.bybit.com` `HTTP 403` Blocks**: US Vercel Serverless/Edge regions (`iad1` Washington D.C.) and North American Cloudflare Worker PoPs receive normalized 1-second `Bid1/Ask1` order-book spreads and 30-day ClickHouse `p10–p99` percentiles at `HTTP 200` (`Access-Control-Allow-Origin: *`).
3. **Strict Plane A / Plane B Secret Isolation**: All 4 hosted tools (`marsedge_scan_spreads`, `marsedge_scan_funding_carry`, `marsedge_get_pair_history`, `marsedge_simulate_net_pnl`) are `readOnlyHint: true` and accept zero exchange credentials. Keep trade execution keys off-edge inside a static-`/32`-IP self-hosted Ubuntu VPS (`MarsEdge Bot`).

---

## 1. Next.js App Router (`@ai-sdk/mcp` + `streamText`)

```bash
npm install ai @ai-sdk/mcp @ai-sdk/anthropic
```

```typescript
// app/api/arbitrage-agent/route.ts
import { createMCPClient } from '@ai-sdk/mcp';
import { streamText } from 'ai';
import { anthropic } from '@ai-sdk/anthropic';

export const runtime = 'edge';

export async function POST(req: Request) {
  const { prompt } = await req.json();

  const mcpClient = await createMCPClient({
    transport: {
      type: 'http',
      url: 'https://marsedge.vip/mcp',
    },
  });

  try {
    const tools = await mcpClient.tools();
    const result = streamText({
      model: anthropic('claude-sonnet-4-5'),
      system:
        'You are a quantitative perpetual futures arbitrage analyst. Verify 30d p90 percentiles and run marsedge_simulate_net_pnl (verdicts: ACTIONABLE, MARGINAL_EDGE, FUNDING_TRAP, UNPROFITABLE_AFTER_FEES) before proposing any route.',
      tools,
      prompt:
        prompt ??
        'Scan top 3 BTC, ETH, or NVDA perpetual funding carry pairs without 45m FUNDING_TRAP and simulate per_leg_usdt=10000 over expected_holding_mins=480.',
      maxSteps: 5,
    });
    return result.toDataStreamResponse();
  } finally {
    await mcpClient.close();
  }
}
```

---

## 2. Cloudflare Workers V8 Isolate (`@ai-sdk/mcp` + `generateText`)

```typescript
// src/index.ts
import { createMCPClient } from '@ai-sdk/mcp';
import { generateText } from 'ai';
import { createOpenAI } from '@ai-sdk/openai';

export interface Env {
  OPENAI_API_KEY: string;
}

export default {
  async fetch(_request: Request, env: Env): Promise<Response> {
    const mcp = await createMCPClient({
      transport: {
        type: 'http',
        url: 'https://marsedge.vip/mcp',
      },
    });

    try {
      const tools = await mcp.tools();
      const openai = createOpenAI({ apiKey: env.OPENAI_API_KEY });
      const { text } = await generateText({
        model: openai('gpt-4.1'),
        tools,
        maxSteps: 4,
        prompt:
          'Find 1h vs 8h clock_mismatch perpetual funding carry opportunities >= 25% APR with min_top_book_usdt >= 5000 and run dry-run simulate_net_pnl.',
      });
      return Response.json({ ok: true, report: text });
    } finally {
      await mcp.close();
    }
  },
};
```
