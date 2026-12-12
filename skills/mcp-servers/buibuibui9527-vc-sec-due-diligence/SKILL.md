---
name: vc-sec-due-diligence
description: Run zero-key B2B company due diligence combining SEC Form D startup fundraising, SEC 8-K disclosures, GLEIF LEI corporate identities, GitHub breakout traction, npm adoption, and HN hiring signals.
---

# VC & SEC Corporate Due Diligence Skill

Use this skill whenever the user asks to research a startup, inspect recent SEC Form D fundraising filings, verify a company's legal entity (GLEIF LEI), or produce a B2B due-diligence briefing.

## Zero-Key Live Endpoints

Base URL: `https://b2b-x402-gateway.lushha21.workers.dev`

### Step 1: Free Live Preview ($0)
- `GET /preview/sec-form-d`
- `GET /preview/gleif-lei?query=<COMPANY>`
- `GET /preview/bundle-vc-deal-flow`
- `GET /preview/report-company-360?company=<COMPANY>`

### Step 2: Full Multi-Source Intelligence
- **360° Company Due Diligence Report ($0.250 USDC — 6 official sources in 1 call)**:
  `GET /v1/report-company-360?company=<COMPANY>&itemsPerSource=5`
- **VC Deal Flow Bundle ($0.050 USDC — SEC Form D + GitHub Breakout + HN Hiring)**:
  `GET /v1/bundle-vc-deal-flow?daysBack=14`
- **Flagship 8-Source Enterprise Daily Snapshot ($1.000 USDC)**:
  `GET /v1/snapshot-enterprise-daily`
- **Domain DNS & Email Security Check ($0.010 USDC)**:
  `GET /v1/domain-security-dns?domain=<COMPANY_DOMAIN>`

### Payment & MCP Integration
- Remote MCP: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`
- 1-Line Stdio MCP: `npx -y github:buibuibui9527/b2b-x402-mcp-gateway`
- RapidAPI Credit-Card Plans: https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway
