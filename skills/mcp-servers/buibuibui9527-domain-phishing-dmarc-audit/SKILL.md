---
name: domain-phishing-dmarc-audit
description: Audit any company or vendor domain's DNS A/MX records, SPF & DMARC email-spoofing protection grade (A-D), and corporate identity via live Cloudflare DoH and GLEIF LEI zero-key APIs.
---

# Domain DNS, Phishing & Email Security (SPF/DMARC) Audit Skill

Use this skill whenever the user asks to inspect a domain's DNS records, check if a company is vulnerable to email spoofing (missing SPF/DMARC), or run vendor security KYB checks.

## Live Zero-Key Endpoints (`https://b2b-x402-gateway.lushha21.workers.dev`)

### 1. Free Live Preview ($0)
- `GET /preview/domain-security-dns?domain=<DOMAIN>`
- `GET /preview/gleif-lei?query=<COMPANY>`

### 2. Full Structured Audits (x402 Base USDC, Prepaid `X-API-Key`, or RapidAPI)
- **Domain DNS & SPF/DMARC Security Audit ($0.010)**: `GET /v1/domain-security-dns?domain=<DOMAIN>`
- **Enterprise Cyber Compliance Report ($0.250 — 4 sources)**: `GET /v1/report-cyber-compliance`
- **360° Company Due Diligence Report ($0.250 — 6 sources)**: `GET /v1/report-company-360?company=<COMPANY>`
- **RapidAPI Credit-Card Plans**: https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway

### 3. Verdict Rules
Report `emailSecurityGrade` (`A`–`D`), exact `spfRecord` & `dmarcPolicy` (`reject` / `quarantine` / `none` / `missing`), and concrete remediation steps if below Grade `A`.
