---
name: imf-bgp-esg-enterprise-radar
description: Query official IMF World Economic Outlook macro forecasts (GDP/CPI/debt through 2029), RIPE NCC BGP prefix & cryptographic RPKI route-hijack validation, and global Open-Meteo AQI/PM2.5 ESG environmental telemetry via zero-key Remote MCP.
---

# IMF Macro, RIPE BGP/RPKI Security & Global ESG Telemetry Radar

Give enterprise analysts, NetSec engineers, and risk-modeling AI agents zero-API-key access to sovereign macroeconomics, internet routing security, and real-time environmental ESG telemetry.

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

## Core Tools
- `imf_macro_forecasts`: Official IMF DataMapper WEO Real GDP growth (`NGDP_RPCH`), CPI inflation (`PCPIPCH`), unemployment (`LUR`), and govt debt (`GGXWDG_NGDP`) forecasts through 2029.
- `ripe_bgp_rpki_security`: Official RIPEstat BGP prefix announcement, origin ASN(s), and cryptographic RPKI ROA validity (`valid`/`invalid`/`unknown`) to detect route hijacks.
- `openmeteo_air_quality_esg`: Live US/EU AQI, PM2.5, PM10, NO2, ozone, UV index, and automated ESG health-risk tier for any lat/lon site.
- `worldbank_macro_indicators` & `domain_whois_rdap`: Sovereign World Bank GDP/CPI history + IANA RDAP phishing-age audits.

## Live Sandboxes & Direct Shop
- **Live 84-API Hub**: https://b2b-x402-gateway.lushha21.workers.dev/
- **7 Turnkey Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
