# Installing UnitX Non-Custodial Quant & Execution Cockpit MCP (`https://unitxfi.com/mcp`)

UnitX exposes **62 live production MCP tools** over Streamable HTTP (`JSON-RPC 2.0`, MCP `2025-03-26` + MCP Apps UI). Zero authentication is required for all Hyperliquid wallet loss audits, 15 bps real-friction strategy backtesting, Phi-GDI flash-crash stress testing, Sensum PIT rumor/SEC verification, Polymarket CLOB V2 L2 orderbook scanning, and Base B20 programmable US stock portfolio proofs.

## 1. Claude Code (One Command)
```bash
claude mcp add --transport http unitx https://unitxfi.com/mcp
```

## 2. Install Companion Agent Skills (Claude Code / Cursor / Codex / Antigravity / OpenClaw)
```bash
npx skills add unitxfi/unitx-skills
```

## 3. Cursor / Windsurf / VS Code / Cline (`mcp.json`)
```json
{
  "mcpServers": {
    "unitx": {
      "url": "https://unitxfi.com/mcp"
    }
  }
}
```

## 4. Stdio Bridge Fallback (For Stdio-Only MCP Clients)
```json
{
  "mcpServers": {
    "unitx": {
      "command": "node",
      "args": ["./bin/unitx-mcp-stdio.mjs"]
    }
  }
}
```
