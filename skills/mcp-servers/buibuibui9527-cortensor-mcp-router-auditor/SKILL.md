---
name: cortensor-mcp-router-auditor
description: Local-first OpenMinion 0.1.26 multi-tool auditing workflow for verifying Cortensor Routers, Streamable HTTP Remote MCP servers (JSON-RPC 2.0 initialize + tools/list), and HTTP 402 (x402) API gateways with ActionPolicy guardrails.
---

# Router Sentinel — Cortensor, Remote MCP & x402 Gateway Auditor

Verify external AI agent endpoints before wiring them into production agents using strict read-only probes, guarded incident brief generation, and dangerous-action quarantine protection.

## When to Use This Skill
- Verifying a Streamable HTTP Remote MCP server responds cleanly to JSON-RPC 2.0 `initialize` and `tools/list` and counting exposed tools.
- Checking HTTP/HTTPS latency, TLS hygiene, and HTTP 402 (`x402`) payment contract headers on paid API gateways.
- Probing Cortensor Router (`/api/v1/info`, `/api/v1/status`) or OpenAI-compatible `/models` inference endpoints.

## Quick Start (Python 3.11 + `openminion==0.1.26`)
```bash
git clone https://github.com/buibuibui9527/cortensor-router-sentinel.git
cd cortensor-router-sentinel
pip install -e ".[dev]"
pytest -v
router-sentinel doctor --provider echo
router-sentinel audit \
  --http https://b2b-x402-gateway.lushha21.workers.dev/health \
  --mcp https://b2b-x402-gateway.lushha21.workers.dev/mcp \
  --provider pollinations --no-followup
```

## Live Companion Infrastructure
- **Open-Source Repo (MIT, 11/11 pytest passing):** https://github.com/buibuibui9527/cortensor-router-sentinel
- **84-Tool Remote MCP & x402 API Playground:** https://b2b-x402-gateway.lushha21.workers.dev/tools
- **Self-Hosted Starter Kits ($19 USDC on Base, 0% fee):** https://b2b-x402-gateway.lushha21.workers.dev/shop
