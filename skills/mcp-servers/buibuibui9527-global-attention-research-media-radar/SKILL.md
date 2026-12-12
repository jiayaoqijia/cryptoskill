---
name: global-attention-research-media-radar
description: Track real-time global cultural attention (Wikipedia top daily pageviews), US FDA FAERS drug safety signals, OpenLibrary books/ISBNs, Polymarket prediction odds, and Hacker News trends via zero-key Remote MCP.
---

# Global Attention, Media, Pharmacovigilance & Citation Research Radar

Combine real-time **Wikipedia Top Daily Pageviews** with **Polymarket Prediction Odds**, **US FDA FAERS Drug Adverse Events**, **OpenLibrary ISBN Metadata**, and **Hacker News Front-Page Velocity**—all zero API keys required.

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
- `wikipedia_trending_topics` (`project`, `maxItems`): Top-viewed Wikipedia articles globally with exact daily view counts.
- `openfda_drug_adverse_events` (`drug`, `maxItems`): US FDA FAERS top reported drug adverse reactions & counts.
- `openlibrary_books_isbn` (`query`, `maxItems`): Internet Archive OpenLibrary titles, authors, publish years & ISBNs.
- `polymarket_markets` & `hackernews_trending_tech`: Live prediction market odds & tech community velocity.

## Live Sandboxes & Direct Shop
- **Live 80-API Hub**: https://b2b-x402-gateway.lushha21.workers.dev/
- **Direct Base x402 Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
