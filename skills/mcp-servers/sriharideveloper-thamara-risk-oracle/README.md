<div align="center">

# Thamara Risk Oracle — Financial Risk API, MCP Server & AI Agent Skill

<img src="./assets/thamara-social-card.png" alt="Thamara Risk Oracle — Calibrated tail risk, zero black-box bluff: 0.02128 Brier Score vs Drex Max v2 0.02350, 6 of 7 asset classes beat GARCH, $0.005/call native USDC with 25 free trial calls" width="100%" />

**Calibrated probabilistic market risk, return quantiles (`p01`–`p99`), worst-5% CVaR tail bounds, drawdown crash probabilities, and cash-gated Mean-CVaR portfolio sizing — built for AI coding agents, trading bots, and onchain vaults.**

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-sriharideveloper-thamara-mcp-efff2096/badge.svg)](https://www.tensorblock.co/mcp/servers/github-sriharideveloper-thamara-mcp-efff2096)
[![Glama Score](https://glama.ai/mcp/connectors/io.github.sriharideveloper/thamara-mcp/badges/score.svg)](https://glama.ai/mcp/connectors/io.github.sriharideveloper/thamara-mcp)
[![MCPTry](https://mcptry.com/badge/io.github.sriharideveloper/thamara-mcp)](https://mcptry.com/servers/io.github.sriharideveloper/thamara-mcp)
[![CI](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/ci.yml)
[![Play 1 — Hourly Oracle](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/oracle-ledger.yml/badge.svg)](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/oracle-ledger.yml)
[![Play 3 — Weekly Benchmarks](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/verify-benchmarks.yml/badge.svg)](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/verify-benchmarks.yml)
[![Play 5 — Broker Receipts](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/alpaca-receipts.yml/badge.svg)](https://github.com/sriharideveloper/thamara-mcp/actions/workflows/alpaca-receipts.yml)

[Live API & Demo](https://thamara.onrender.com) · [Docs](https://thamara.onrender.com/docs) · [Interactive Observatory](https://thamara.onrender.com/#world-bench) · [Live Proof Ledger](https://thamara.onrender.com/#live-proof) · [Brand Kit](./assets/README.md) · [Security](./SECURITY.md)

</div>

---

## Quick Navigation

- [Why Thamara (Benchmarks & Charts)](#13-model-frozen-world-benchmark)
- [How It Works (Architecture)](#architecture-how-agents--vaults-use-thamara)
- [1-Command Agent Install (MCP & Skills)](#1-command-agent-install)
- [Available MCP Tools (Header-Only Auth)](#available-mcp-tools-9)
- [Machine & Bot Discovery Endpoints](#machine--autonomous-agent-discovery)
- [SDKs, Orion × `skfolio` & Independent Evaluators](#drop-in-sdks-integrations--evaluator-adapters)
- [Live Verification Ledgers (OpenTimestamps)](#live-external-verification-ledgers-zero-weights--zero-private-code)
- [Scope, Security & Legal Notice](#scope-security--legal-notice)

---

## At a Glance

| Property | Live Production Value |
|---|---|
| **Live Model** | `thamara-v18-s30m` (`v18b R1`, 32.8M ONNX float32, monotonic `RiskRefiner` `2% ≥ 5% ≥ 10%`) |
| **MCP Endpoint** | `https://thamara.onrender.com/mcp` (`streamable-http` · `9` tools · Grade `A` TDQS on Glama · `95/100` MCPTry) |
| **Official Registry** | `io.github.sriharideveloper/thamara-mcp` · Indexed on [TensorBlock](https://www.tensorblock.co/mcp/servers/github-sriharideveloper-thamara-mcp-efff2096) |
| **Free Trial** | `25` calls (no signup, no credit card) via `mint_trial_key` or `POST /v1/billing/trial` |
| **Paid Metering** | `$0.005/call` (`200 calls / 1 USDC`, min `$1.00`) · Native Circle USDC on Base, Arbitrum, Polygon, Optimism & Ethereum |
| **Auth & Privacy** | Header-only (`Authorization: Bearer` / `x-api-key`) · zero credentials in tool args · in-RAM transient inference (zero logging) |
| **Independent Proof** | Hourly Bitcoin OpenTimestamps oracle · weekly walk-forward audit · daily read-only Alpaca broker receipts |

---

## 13-Model Frozen World Benchmark

All 13 models were evaluated on the identical out-of-sample crash question (*"will this coin drop ≥2% within 64 minutes?"*, SHA-256 `1623b2fa…08f3`, 10 Binance pairs, Oct 2026, `N = 1,000`, base rate `2.30%`):

<img src="./assets/thamara-world-leaderboard.png" alt="13-Model Frozen World Benchmark leaderboard comparing Thamara v18b R1 (Brier 0.02128, +5.30% skill, Log Loss 0.0959) against XGBoost, GARCH(1,1) Student-t, LightGBM, Amazon Chronos-2, EWMA, Chronos-Bolt, Drex Max v2 (0.02350), and Drex Finance v1 (0.02593)" width="100%" />

| Model | Family | Brier ↓ | Skill% ↑ | Log Loss ↓ | AUC ↑ | ECE ↓ | Mean% |
|---|---|---:|---:|---:|---:|---:|---:|
| **`Thamara v18b R1`** *(LIVE API)* | Financial World Model | **`0.02128`** | **`+5.30%`** | **`0.0959`** | `0.7573` | `0.0069` | **`2.50%`** |
| `Thamara v14` *(prior live)* | Financial World Model | `0.02126` | `+5.40%` | `0.0969` | `0.7622` | `0.0051` | `2.21%` |
| `Thamara v18b R2` | Financial World Model | `0.02128` | `+5.28%` | **`0.0957`** | `0.7595` | `0.0050` | `2.50%` |
| `Thamara v10` | Financial World Model | `0.02142` | `+4.70%` | `0.0974` | `0.7594` | `0.0042` | `2.00%` |
| `XGBoost` *(in-domain Sep '26)* | GBDT | `0.02181` | `+2.96%` | `0.1028` | **`0.7703`** | `0.0128` | `1.15%` |
| `GARCH(1,1) Student-t MC` | Econometrics | `0.02203` | `+1.96%` | `0.1114` | `0.7308` | `0.0110` | `1.29%` |
| `LightGBM` *(in-domain Sep '26)* | GBDT | `0.02226` | `+0.95%` | `0.1165` | `0.7554` | `0.0162` | `0.73%` |
| `GARCH(1,1) Normal` | Econometrics | `0.02226` | `+0.92%` | `0.1186` | `0.7426` | `0.0160` | `1.11%` |
| `Amazon Chronos-2` (`q05/q95` bound) | Open TSFM | `0.02231` | `+0.70%` | `0.1574` | `0.6973` | `0.0179` | `1.74%` |
| `RiskMetrics EWMA` (`λ=0.94`) | Classical Vol | `0.02266` | `-0.84%` | `0.1494` | `0.7461` | `0.0170` | `1.16%` |
| `Chronos-Bolt-Base` (`q10/q90` bound) | Open TSFM | `0.02290` | `-1.93%` | `0.1764` | `0.6860` | `0.0198` | `0.70%` |
| `Drex Max v2` (`2026-12-11`) | Finance LLM | `0.02350` | `-4.57%` | `0.1181` | `0.7616` | `0.0426` | `6.42%` |
| `Drex Max Finance` (`v1`) | Finance LLM | `0.02593` | `-15.38%` | `0.1345` | `0.7669` | `0.0621` | `8.51%` |

### Why Calibration Beats Raw Ranking (AUC) for Risk Sizing

<img src="./assets/thamara-calibration-map.png" alt="Scatter plot of Expected Calibration Error (ECE) vs ROC-AUC across 13 models showing Thamara clustered in the low-error high-ranking ideal risk-sizing zone while Drex LLMs emit 159-310 false alerts" width="100%" />

### Multi-Asset Generalization (`v18b R1` vs `GARCH(1,1)`)

<img src="./assets/thamara-multi-asset-garch.png" alt="Horizontal bar chart of Thamara v18b R1 CRPS difference vs GARCH(1,1) across 7 asset classes: beats GARCH on 6 of 7 including rate1d (-8.21%), vol1d (-8.14%), spot1m (-5.12%), perp1m (-3.71%), fx1d (-3.52%), and cmd1d (-0.53%); honest gap on eq1d (+2.71%)" width="100%" />

> **Honest scope:** Thamara predicts calibrated distribution shape and crash odds — **not** directional buy/sell alpha (and does not parse PDFs/news like multimodal LLMs). Use it strictly as a deterministic **pre-trade sizing, stop-distance, and crash circuit-breaker layer**.

---

## Architecture: How Agents & Vaults Use Thamara

<img src="./assets/thamara-architecture-flow.png" alt="Thamara autonomous agent and vault architecture diagram: Caller -> MCP/REST/WebMCP with header-only auth -> ONNX v18b R1 engine -> Quantiles, CVaR95, cash-gated Mean-CVaR weights and SHA-256 forecast_hash, backed by 5-chain USDC HTTP 402 billing and Bitcoin OpenTimestamps proofs" width="100%" />

---

## 1-Command Agent Install

| Client | Command / Config |
|---|---|
| **Claude Code** | `claude mcp add --transport http thamara-risk https://thamara.onrender.com/mcp` |
| **OpenAI Codex CLI** | `codex mcp add thamara-risk --url https://thamara.onrender.com/mcp` |
| **Antigravity (`SKILL.md`)** | `curl -fsSL --create-dirs -o .gemini/skills/thamara/SKILL.md https://thamara.onrender.com/skills/thamara/SKILL.md` |
| **Cursor / Windsurf / Cline** | `curl -fsSL --create-dirs -o .cursor/mcp.json https://thamara.onrender.com/skills/thamara/mcp.json` |

Copy-pasteable manifests also live right in this repo: [`mcp.json`](./mcp.json) · [`SKILL.md`](./SKILL.md) · [`server.json`](./server.json).

### 30-Second REST Quickstart

```bash
# 1. Mint a free 25-call key (zero signup, zero card)
KEY=$(curl -s -X POST https://thamara.onrender.com/v1/billing/trial | python -c "import sys,json; print(json.load(sys.stdin)['api_key'])")

# 2. Forecast calibrated volatility, quantiles, CVaR95, and crash probabilities
curl -s -X POST https://thamara.onrender.com/v1/risk/forecast \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"symbol":"BTC/USD","kind":"spot1h","closes":[46100,46220,46080,46310,46400,46290,46510,46420,46600,46550,46720,46610,46800,46710,46900,46840,46760,46920,47010,46950,47100,47040,47180,47090,47220,47160,47290,47210,47340,47280]}'
```

---

## Available MCP Tools (9)

> **Header-only auth (zero credentials in tool arguments):** Configure `x-api-key: ${THAMARA_API_KEY}` or `Authorization: Bearer ${THAMARA_API_KEY}` once in your MCP client config (`mcp.json` `headers`). MCP and WebMCP tools reject `api_key` arguments at runtime so secrets never enter model context windows or chat logs.

| # | Tool | Auth Header? | Credit Cost | Purpose |
|---:|---|---|---:|---|
| 1 | `mint_trial_key` | No | Free | Issue a `25`-credit trial API key (`1` per network / 24h) |
| 2 | `get_pricing_and_wallet` | No | Free | Live call pricing, subscription plans & 5-chain USDC payout address |
| 3 | `build_usdc_payment_tx` | No | Free | Unsigned ERC-20 `transfer` calldata + EIP-681 URI for bot settlement |
| 4 | `claim_usdc_payment` | Optional | Free | Verify on-chain USDC `tx_hash` & top up header key (or issue new paid key) |
| 5 | `check_usage` | Yes | Free | Read remaining credits, tier, `requests_used` & `usdc_paid` |
| 6 | `roll_api_key` | Yes | Free | Rotate API key secret with optional grace overlap (`0`–`3600s`) |
| 7 | `manage_subscription` | Yes | Free | Check (`has_subscription` / `status`), pause, resume, or cancel `thm_sub_` plans |
| 8 | `forecast_risk` | Yes | `1` credit | `p01`–`p99` quantiles, `ewma_vol`, `cvar_95`, crash odds & `forecast_hash` |
| 9 | `optimize_portfolio` | Yes | `1` credit | Drawdown-throttled Mean-CVaR weights & `cash_weight` across `2`–`64` assets |

---

## Machine & Autonomous Agent Discovery

| Standard / Manifest | URL | Format |
|---|---|---|
| **Markdown for Agents** | `https://thamara.onrender.com/` *(with `Accept: text/markdown`)* | `text/markdown` (`Vary: Accept`) |
| **LLM Summary (`llms.txt`)** | [`/llms.txt`](https://thamara.onrender.com/llms.txt) · [`/llms-full.txt`](https://thamara.onrender.com/llms-full.txt) | Markdown |
| **OpenAPI 3.1 Schema** | [`/openapi.json`](https://thamara.onrender.com/openapi.json) | `128` typed ops w/ `operationId` |
| **ARD v1.0 Catalog** | [`/.well-known/ai-catalog.json`](https://thamara.onrender.com/.well-known/ai-catalog.json) | JSON (CORS `*`) |
| **Poppy 1.0 Manifest** | [`/.well-known/poppy.json`](https://thamara.onrender.com/.well-known/poppy.json) | JSON (RFC 8414 bound) |
| **Auth.md v0.6.0 & OAuth** | [`/auth.md`](https://thamara.onrender.com/auth.md) · [`oauth-protected-resource`](https://thamara.onrender.com/.well-known/oauth-protected-resource) · [`oauth-authorization-server`](https://thamara.onrender.com/.well-known/oauth-authorization-server) | Markdown / RFC 9728 / RFC 8414 |
| **Agent Search** | [`/.well-known/search?q=usdc+pricing`](https://thamara.onrender.com/.well-known/search?q=usdc+pricing) | Markdown (`Accept-Query: q`) |
| **x402 v2 Payment Header** | Returned on `HTTP 402` from `/v1/risk/*` | Base64 `PAYMENT-REQUIRED` + `x-payment-info` |
| **Live Proof JSON** | [`/v1/public/proof`](https://thamara.onrender.com/v1/public/proof) | JSON mirror of Play 1/3/5 |

---

## Drop-In SDKs, Integrations & Evaluator Adapters

Zero external packages beyond Python 3.9+ or Node 18+ stdlib:

```bash
python examples/bot_guardrail.py   # Python trading bot crash gate + Mean-CVaR sizer
node examples/bot_guardrail.mjs    # Node 18+ equivalent
```

- **Zero-Dep SDKs:** [`sdk/thamara.py`](./sdk/thamara.py) · [`sdk/thamara.mjs`](./sdk/thamara.mjs)
- **Institutional Vault & `skfolio` Sandbox Kit:** [`integrations/orion-skfolio/`](./integrations/orion-skfolio/README.md) — `fit`/`predict`/`transform` adapter, salted HMAC-SHA256 privacy-preserving attestations, fail-closed crash circuit-breakers, and walk-forward `skfolio` / `scipy` Min-CVaR LP benchmark.
- **API-Only Independent Evaluator Adapters:** [`submissions/evaluators/`](./submissions/evaluators/README.md) — zero-weights wrappers for `SalesforceAIResearch/gift-eval` and `autogluon/fev` (`fev-bench`).
- **Shareable Editorial Brand Assets (2× Retina PNG):** [`assets/README.md`](./assets/README.md).

---

## Live External Verification Ledgers (Zero Weights / Zero Private Code)

1. **[Ex-Ante Risk Oracle Ledger (`oracle/`)](./oracle/README.md):** Hourly GitHub Action commits hash-chained forecasts *before* future market bars exist, anchors immutable batches onto Bitcoin via OpenTimestamps (`ots`), and scores matured `1h / 4h / 16h / 64h` outcomes vs causal EWMA (`λ=0.94`).
2. **[Weekly Walk-Forward Verification (`benchmarks/`)](./benchmarks/README.md):** Reproducible live-API suite (`python scripts/verify_live_benchmarks.py`) auditing quantile/threshold monotonicity, SHA-256 `forecast_hash`, HTTP latency, CRPS, MACE, coverage, and Drawdown Brier.
3. **[Read-Only Broker Receipts (`broker/`)](./broker/README.md):** Daily strictly `GET`-only Alpaca paper broker NAV, open weights, closed fill receipts, and OpenTimestamps snapshots (zero PII).

---

## Scope, Security & Legal Notice

- **Security & disclosures:** [`SECURITY.md`](./SECURITY.md) — non-custodial USDC settlement, zero-PII transient inference, zero credentials in tool arguments, and CI blocking any weight artifacts (`*.pt`, `*.onnx`, `*.safetensors`).
- **Community:** [`CONTRIBUTING.md`](./CONTRIBUTING.md) · [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md) · [`SUPPORT.md`](./SUPPORT.md).
- **Legal:** Statistical tail-risk estimates and portfolio weights for informational/software integration use only — **not** investment, trading, brokerage, tax, or legal advice; zero custody of funds. MIT licensed for SDKs, skills, and manifests in this repository.
