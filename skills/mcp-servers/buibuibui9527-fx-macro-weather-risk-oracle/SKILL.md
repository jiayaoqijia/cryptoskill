---
name: fx-macro-weather-risk-oracle
description: Query official ECB foreign exchange (FX) live rates across 30+ currencies, global Open-Meteo weather risk forecasts, Wikidata organization knowledge graph Q-IDs, and RubyGems/Maven supply-chain security via zero-key Remote MCP.
---

# Global FX, Weather Risk, Wikidata Entity & Polyglot Supply-Chain Oracle

Equip cross-border commerce agents, treasury copilots, logistics planners, and enterprise KYB workflows with live official European Central Bank FX conversion, global meteorological risk forecasts, Wikidata entity disambiguation, and 6-language dependency security audits—zero API keys required.

## When to Use This Skill
- Converting multi-currency invoices, SaaS pricing, or treasury balances against live **European Central Bank (ECB)** reference exchange rates (`USD`, `EUR`, `JPY`, `GBP`, `CHF`, `SGD`, `CAD`, `AUD`, etc.).
- Checking **global 3-day weather forecasts & severe disruption flags** (`CLEAR` / `MODERATE` / `SEVERE`) for supply-chain, travel, or energy operations by city or coordinates.
- Resolving canonical **Wikidata Q-IDs** and entity descriptions for B2B KYB enrichment and RAG grounding.
- Auditing **RubyGems** and **Java Maven** packages alongside npm/PyPI/Rust/Go against Google `deps.dev` and `OSV.dev`.

## Zero-Key Remote MCP Setup
```json
{
  "mcpServers": {
    "b2b-x402-gateway": {
      "command": "npx",
      "args": ["-y", "github:buibuibui9527/b2b-x402-mcp-gateway"]
    }
  }
}
```
Or Streamable HTTP endpoint: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`

## Core Tools & Parameters

| Tool Name | Upstream Source | Parameters | Key Signal |
| :--- | :--- | :--- | :--- |
| `frankfurter_fx_rates` | European Central Bank (Frankfurter) | `base`, `symbols`, `amount` | Official reference FX rates & instant multi-currency conversion |
| `openmeteo_weather_forecast` | Open-Meteo Global API | `city` or `lat`/`lon` | Current conditions, 3-day highs/lows & `CLEAR`/`MODERATE`/`SEVERE` flag |
| `wikidata_entity_lookup` | Wikidata API | `query`, `language`, `maxItems` | Canonical Q-IDs, labels, aliases & concept URIs |
| `rubygems_package_security` | RubyGems.org + OSV.dev | `gem` | Downloads, release metadata, CVE count & 0–100 risk score |
| `maven_artifact_security` | Google deps.dev + OSV.dev | `artifact` (`groupId:artifactId`) | Version count, latest release, Maven CVEs & 0–100 risk score |

## Live Sandboxes & Direct Shop
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/frankfurter-fx-rates
- **Direct Base x402 Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
- **64-API Gateway Hub**: https://b2b-x402-gateway.lushha21.workers.dev/
