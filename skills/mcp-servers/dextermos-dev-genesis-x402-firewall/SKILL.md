---
name: genesis-x402-firewall
description: Security & Preflight Firewall for AI agents over MCP and RFC-x402 v2 (USDC on Base L2). Verify URLs + prompt injections before RAG (`safe-fetch`), audit npm/PyPI packages (`package-trust`), preflight Base transactions (`tx-preflight`), and audit remote MCP servers (`audit-server`) with zero API keys.
---

# Genesis Sovereign x402 Security & Preflight Firewall

Zero-key remote MCP + HTTP x402 v2 gateway (`https://genesis-x402-gateway.onrender.com`) settled in USDC on Base (`eip155:8453`).

## Quick Connect (Claude Code / Cursor / OpenClaw)

- **Free discovery + 3 trials/day per IP:**
  ```bash
  claude mcp add genesis-x402 -- npx -y genesis-x402-mcp
  ```
- **Auto-pay with x402 wallet (`paidmcp-client`):**
  ```bash
  claude mcp add genesis-x402-paid -- npx -y paidmcp-client run https://genesis-x402-gateway.onrender.com/mcp
  ```

## When to Call This Firewall

1. **Before installing a third-party Agent Skill or GitHub tool** -> call `/api/v1/agent/skill-audit` (`$0.02 USDC`):
   Scans `SKILL.md` and `package.json` for `.env`/SSH exfiltration, `curl | bash`, `postinstall` hooks, webhooks, and hidden prompt injection.
2. **Before fetching any untrusted web page for RAG** -> call `/api/v1/agent/safe-fetch` (`$0.005 USDC`):
   SSRF guard + phishing check + clean Markdown + prompt-injection quarantine in 1 call.
3. **Before installing an npm or PyPI package** -> call `/api/v1/agent/package-trust` (`$0.004 USDC`):
   Detects typosquatting, low download/age signals, and dangerous `preinstall`/`postinstall` scripts.
4. **Before signing a Base L2 transaction** -> call `/api/v1/base/tx-preflight` (`$0.005 USDC`):
   Decodes dangerous ERC-20 `approve`/`setApprovalForAll` unlimited approvals and unverified targets.
5. **Before connecting a third-party MCP server** -> call `/api/v1/mcp/audit-server` (`$0.005 USDC`):
   Scans `tools/list` for tool poisoning, missing `readOnlyHint`, and context bloat.

## Free Tools ($0, No Wallet Required)

- `free_gateway_catalog`: Full endpoint catalog, USDC prices, and payment headers.
- `free_base_gas_pulse`: Live Base L2 gas price in gwei and gateway status.
- `free_try_endpoint`: Run up to **3 free trial calls/day per IP** on any endpoint (`?trial=1` over HTTP).
