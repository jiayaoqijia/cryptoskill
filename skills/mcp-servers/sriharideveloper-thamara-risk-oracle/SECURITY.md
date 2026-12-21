# Security Policy

Thamara Risk Oracle treats API security, cryptographic verification integrity, and zero-custody payment handling as critical.

## Supported Versions

| Component | Supported |
|---|---|
| Public MCP endpoint (`https://thamara.onrender.com/mcp`) | Yes (rolling production) |
| REST API (`https://thamara.onrender.com/v1/*`) | Yes (`v1`) |
| `sriharideveloper/thamara-mcp` SDKs, skills & verifiers (`main`) | Yes |

## Scope & Security Guarantees

- **Non-custodial settlement:** Thamara never holds user funds, private keys, or wallet seed phrases. Payments settle strictly via user-signed native ERC-20 USDC `transfer(address,uint256)` transactions.
- **Zero credentials in tool arguments:** MCP and WebMCP tools reject `api_key` arguments at runtime and omit secrets from all input schemas. Authentication flows strictly via HTTP headers (`Authorization: Bearer <key>` or `x-api-key`) or browser client storage so API keys stay out of model context windows and chat logs.
- **Zero-PII & ephemeral price inference:** Submitted price/volume arrays stay in transient server memory during inference and are never logged, persisted, or used for training.
- **Zero weights / zero private source in this repository:** `thamara-mcp` intentionally contains only public manifests, zero-dependency SDKs, agent skills, and reproducible verification scripts. Automated CI fails if binary weight artifacts (`*.pt`, `*.pth`, `*.onnx`, `*.safetensors`, `*.ckpt`) are introduced.
- **Read-only external broker receipts (`broker/`):** `scripts/alpaca_receipts.py` uses strict HTTP `GET`-only calls and strips account numbers, UUIDs, and personal identifiers before committing public snapshots.
- **Cryptographic tamper detection:** Ex-ante forecasts (`oracle/`) and broker equity snapshots (`broker/`) are SHA-256 hash-chained and anchored onto Bitcoin via OpenTimestamps (`*.ots`).

## Reporting a Vulnerability

**Please do not open a public GitHub issue for security vulnerabilities.**

1. Use **GitHub Private Vulnerability Reporting** on this repository:
   `https://github.com/sriharideveloper/thamara-mcp/security/advisories/new`
2. Include:
   - Affected endpoint, script, or commit SHA
   - Minimal reproduction steps or proof of concept
   - Expected vs. actual security impact
   - **Never** include real private keys, seed phrases, or live funded API keys.

### Response Expectations

- **Initial acknowledgment:** within 72 hours (best-effort asynchronous UTC review).
- **Triage & fix target:** critical auth/billing bypasses or injection flaws prioritized immediately; non-critical issues addressed in the next rolling release.
- **Safe harbor:** Good-faith security research against your own test keys/trial accounts without disrupting availability for other users or accessing other users' data is welcomed.

## Out of Scope

- Denial-of-service / volumetric flooding attacks against the hosted free/low-cost Render instance
- Attacks requiring physical compromise of a user's own wallet, device, or IDE
- Social engineering, phishing, or third-party infrastructure outages (RPC nodes, exchanges, Render, GitHub, Turso)
- Market losses, trading drawdowns, or statistical forecast variance (statistical outputs are informational only, not financial advice)
