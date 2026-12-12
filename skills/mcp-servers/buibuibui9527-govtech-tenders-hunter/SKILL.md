---
name: govtech-tenders-hunter
description: Monitor live European Union (EU TED), World Bank procurement contracts, and US Federal Register regulatory notices via zero-key official APIs and Remote MCP. Built for GovTech sales teams, bid writers, and compliance AI agents.
---

# GovTech Tenders & Public Procurement Hunter

Discover high-value government contracts, international development procurements, and regulatory RFPs without paying for enterprise tender aggregators or managing fragile scrapers.

## When to Use This Skill
- Prospecting new EU public sector tenders filtered by CPV sector code (software, AI, cybersecurity, healthcare, infrastructure).
- Tracking World Bank funded procurement contracts and grant projects across developing and emerging markets.
- Monitoring US Federal Register rules, agency notices, and procurement policy updates affecting enterprise bids.
- Building automated weekly GovTech opportunity digests for B2B sales or consulting teams.

## Zero-Key Remote MCP Setup (Claude / Cursor / OpenAI Agents)
Add the live 53-tool official MCP gateway (no API key required for preview / MCP discovery):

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

Or call the remote Streamable HTTP endpoint directly: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`

## Core Tools & Parameters

| Tool Name | Source | Key Parameters | Typical Use Case |
| :--- | :--- | :--- | :--- |
| `eu_ted_tenders` | Official EU TED Search API | `query` (keyword or CPV code, e.g. `72000000` IT services), `daysBack` (`1–30`), `maxItems` (`1–25`) | Pull fresh European Union government RFPs with publication dates and notice links |
| `worldbank_projects` | World Bank Projects API | `query` (sector/country), `maxItems` (`1–25`) | Identify multi-million dollar international procurement & digital transformation contracts |
| `federal_register` | US Federal Register API | `query`, `daysBack`, `maxItems` | Track US federal agency notices, compliance deadlines, and funding announcements |
| `gleif_lei` | Global Legal Entity Identifier | `query` (buyer or prime contractor name) | Verify counterparty legal entity registration & jurisdiction before bidding |

## Recommended 3-Step Agent Workflow
1. **Scan Fresh Opportunities**: Call `eu_ted_tenders` with target CPV or keywords (`"cloud"`, `"cybersecurity"`, `"AI"`, `"72200000"`) and `daysBack=7`.
2. **Cross-Check Global & US Pipelines**: Call `worldbank_projects` and `federal_register` for matching sector terms to surface non-EU multilateral bids.
3. **Verify Prime Counterparties**: Run `gleif_lei` on shortlisted contracting authorities or partner primes, and output a prioritized Markdown bid table with notice URLs, scope notes, and explicit source timestamps (noting USASpending.gov is intentionally excluded due to upstream TLS restrictions).

## Free Browser Sandbox & Production Access
- **Live Zero-Signup Preview**: https://b2b-x402-gateway.lushha21.workers.dev/tools/eu-ted-tenders
- **Pay-Per-Call Base USDC (x402 v2 / PayAPI 32+ Listings)**: https://payapi.market/provider/lushha21
- **Credit-Card Monthly Plans (RapidAPI)**: https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway
- **Need a Custom Automated Tender Pipeline or Starter Kit?**: https://contra.com/21_e0hjgh0a
