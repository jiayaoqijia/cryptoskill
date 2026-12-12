---
name: zero-day-cyber-compliance
description: Audit active CISA KEV zero-day exploits, Google OSV.dev open-source supply-chain CVEs, domain SPF/DMARC email security, and SEC 8-K cyber disclosures using live zero-key official APIs.
---

# Zero-Day Cyber Threat & Compliance Auditor Skill

Use this skill whenever the user asks to check active zero-day vulnerabilities (CISA KEV), audit npm/PyPI/Go dependencies via OSV.dev, inspect a domain's SPF/DMARC posture, or build a SecOps compliance briefing.

## Zero-Key Live Endpoints

Base URL: `https://b2b-x402-gateway.lushha21.workers.dev`

### Step 1: Free Live Preview ($0)
- `GET /preview/cisa-kev`
- `GET /preview/osv-vulns?packageName=lodash&ecosystem=npm`
- `GET /preview/domain-security-dns?domain=github.com`
- `GET /preview/report-cyber-compliance`

### Step 2: Full Executive Reports & Feeds
- **4-Source Cyber Threat & Regulatory Compliance Report ($0.250 USDC)**:
  `GET /v1/report-cyber-compliance?packageName=<PKG>&ecosystem=npm`
- **Enterprise Cyber Risk Bundle ($0.045 USDC — CISA KEV + OSV.dev + SEC 8-K)**:
  `GET /v1/bundle-cyber-risk`
- **Domain DNS / SPF / DMARC Audit ($0.010 USDC)**:
  `GET /v1/domain-security-dns?domain=<TARGET_DOMAIN>`

### Payment & MCP Integration
- Remote MCP: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`
- Prepaid API Key (1,000 credits for $5): `GET /v1/pass-pro`
- RapidAPI Credit-Card Plans: https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway
