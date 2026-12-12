---
name: dev-trend-hn-stackoverflow-radar
description: Track real-time developer pain points, Hacker News front-page / Show HN launches, StackOverflow hot engineering discussions, Hugging Face trending models, and GitHub breakout repos via zero-key Remote MCP.
---

# Developer Trend Radar (Hacker News, StackOverflow, GitHub & Hugging Face)

Give product managers, DevRel teams, indie SaaS founders, and AI coding agents a real-time developer ecosystem pulse—combining Hacker News front-page velocity, StackOverflow tag trends, GitHub breakout repositories, and Hugging Face trending models with zero upstream API keys.

## When to Use This Skill
- Scanning daily **Hacker News Front Page & Show HN** launches to spot emerging developer tools, AI startups, and high-velocity technical discussions.
- Monitoring live **StackOverflow / developer Q&A** signals by technology tag (`typescript`, `python`, `rust`, `cloudflare`) to discover recurring engineering pain points.
- Pairing social momentum with **GitHub Breakout Repos** and **Hugging Face AI Radar** to validate market timing before building features or content.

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
| `hackernews_trending_tech` | Algolia HN API | `mode` (`front_page`/`show_hn`/`ask_hn`/`search`), `query`, `maxItems` | Points, comment velocity, external URLs, Show HN launches |
| `stackexchange_dev_intel` | StackOverflow + DEV.to fallback | `tagged`, `sort`, `maxItems` | Hot engineering questions & developer pain points by tag |
| `github_breakout` | GitHub Public API | `query`, `maxItems` | Fast-rising open-source repos, stars, languages |
| `huggingface_ai_radar` | Hugging Face Hub | `mode` (`both`/`models`/`papers`), `query`, `maxItems` | Trending open-weight models & curated daily AI papers |

## Live Sandboxes, Direct Shop & Custom Builds
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/hackernews-trending-tech
- **Direct Base x402 Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
- **48h Custom Endpoint Slot ($49 on Contra)**: https://contra.com/s/UUbqrsEY-add-your-public-api-or-data-source-to-mcp-and-api-gateway-48h
