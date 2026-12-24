#!/usr/bin/env node
import { realpathSync } from "node:fs";
import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { VERSION, createMarsEdgeMcpServer } from "./index.js";

const HOST = process.env.HOST || "127.0.0.1";
const PORT = Number(process.env.PORT || "3015");

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
  "Access-Control-Allow-Headers":
    "Content-Type, Accept, Authorization, MCP-Protocol-Version, Mcp-Session-Id, Last-Event-Id",
  "Access-Control-Expose-Headers": "Mcp-Session-Id, MCP-Protocol-Version",
};

const SERVER_INFO_DOC = {
  name: "vip.marsedge/marsedge",
  title: "MarsEdge Perpetual Spread Arbitrage Remote MCP Server",
  version: VERSION,
  protocol: "mcp-streamable-http",
  endpoint: "https://marsedge.vip/mcp",
  authentication:
    "none (zero-key public 1s orderbook, 13-venue funding rate & 30d historical mean tools)",
  documentation: "https://marsedge.vip/SKILL.md",
  llms_txt: "https://marsedge.vip/llms.txt",
  website: "https://marsedge.vip/en/spread/",
  local_stdio_package: "https://marsedge.vip/mcp/marsedge-mcp-server.tgz",
  github: "https://github.com/akgod/marsedge-mcp",
  tools: [
    {
      name: "marsedge_scan_spreads",
      description:
        "Scan live 1-second perpetual futures entry spreads across 15 CEX & Perp DEX venues (Crypto + US Stocks/ETFs like NVDA, TSLA, MSFT, MSTR, COIN, QQQ) ranked against 1h-30d directional historical means with bilateral funding rates and FUNDING_TRAP detection.",
    },
    {
      name: "marsedge_get_pair_history",
      description:
        "Compute weighted 1h-30d spread percentiles (p10-p99), z-score, 1s valid sample coverage, bilateral funding carry snapshot, and excursion reversion velocity for a directional contract pair.",
    },
    {
      name: "marsedge_simulate_net_pnl",
      description:
        "Simulate 4-leg round-trip net profit in USDT after exchange fees, top-of-book depth slippage, service costs, and projected discrete funding settlements across expected_holding_mins.",
    },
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

    if (path === "/health") {
      res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
      res.end(
        JSON.stringify({
          ok: true,
          service: "marsedge-mcp-http",
          version: VERSION,
        })
      );
      return;
    }

    if (path !== "/mcp" && path !== "/api/mcp") {
      res.writeHead(404, { "Content-Type": "application/json; charset=utf-8" });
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

    if (method === "GET") {
      const accept = (req.headers.accept || "").toLowerCase();
      if (
        accept.includes("text/event-stream") &&
        !accept.includes("text/html")
      ) {
        res.writeHead(405, {
          Allow: "POST, DELETE, OPTIONS",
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
        Allow: "GET, POST, DELETE, OPTIONS",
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
