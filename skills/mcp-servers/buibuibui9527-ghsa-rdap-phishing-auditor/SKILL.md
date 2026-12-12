---
name: ghsa-rdap-phishing-auditor
description: Audit domains for phishing-age risk (IANA RDAP registration age, transfer locks, Cloudflare SPF/DMARC grade) and scan live GitHub Reviewed Security Advisories (GHSA/CVE) across npm, PyPI, Rust, Go & Maven via zero-key Remote MCP.
---

# Domain Phishing-Age (RDAP/DMARC) & GitHub GHSA SecOps Auditor

Protect B2B engineering pipelines, vendor onboarding (KYB), and email security in one zero-API-key workflow combining live IANA RDAP domain-age audits, Cloudflare DoH SPF/DMARC spoofing checks, and official GitHub Security Advisories (with automatic OSV.dev fallback).

## When to Use This Skill
- Verifying whether an inbound vendor, SaaS partner, or suspicious email domain is newly registered (`< 30–180 days`), missing EPP transfer locks, or vulnerable to email spoofing (`p=none` / missing DMARC).
- Pulling newly published reviewed GitHub Security Advisories (`GHSA-*` / `CVE-*`) with CVSS scores and first patched versions for `npm`, `pip`, `rust`, `go`, or `maven`.
- Running automated SecOps morning briefings or CI/CD dependency gates with zero upstream API keys.

## Zero-Key Remote MCP Setup (Claude / Cursor / OpenAI Agents)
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

| Tool Name | Upstream Sources | Parameters | Key Signal |
| :--- | :--- | :--- | :--- |
| `domain_whois_rdap` | IANA RDAP + Cloudflare DoH | `domain` (e.g. `openai.com`) | Exact domain age (days), registrar, transfer lock, 0–100 phishing-age score |
| `domain_security_dns` | Cloudflare DoH | `domain` | SPF, DMARC policy (`reject`/`quarantine`/`none`), A–F spoofing grade |
| `github_security_advisories` | GitHub Advisory DB + OSV.dev fallback | `ecosystem`, `severity`, `maxItems` | GHSA/CVE IDs, CVSS, vulnerable range & first patched release |
| `cisa_kev` | US CISA Known Exploited Vulns | `query`, `maxItems` | Actively exploited zero-days & federal remediation due dates |

## Recommended 3-Step SecOps Workflow
1. **Domain Trust Check**: Call `domain_whois_rdap` + `domain_security_dns` on target domains. Escalate any domain with `ageDays < 90`, `phishingAgeRiskScore >= 65`, or missing DMARC.
2. **Supply-Chain Advisory Sweep**: Call `github_security_advisories` for the team's primary ecosystem (`npm` / `pip` / `rust` / `go`) and cross-reference critical hits against `cisa_kev`.
3. **Output Actionable Remediation Table**: Return exact `firstPatchedVersion` upgrades and DNS TXT fixes.

## Live Sandboxes, Direct Shop & Custom Builds
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/domain-whois-rdap
- **Direct Zero-Fee Base x402 Starter Kit ($19 USDC)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
- **RapidAPI Cyber & DMARC Storefront ($0–$99/mo)**: https://rapidapi.com/%E9%AD%AF21/api/cisa-zero-day-kev-osv-cve-domain-dmarc-security-api
- **48h Custom Endpoint Slot ($49 on Contra)**: https://contra.com/s/UUbqrsEY-add-your-public-api-or-data-source-to-mcp-and-api-gateway-48h
