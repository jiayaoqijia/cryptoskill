---
name: global-disaster-climate-risk-oracle
description: Monitor live global wildfires, severe storms & volcanoes (NASA EONET v3), real-time USGS earthquakes, NOAA severe weather alerts, and Open-Meteo 3-day forecasts via zero-key Remote MCP.
---

# Global Disaster, Seismic & Climate Risk Oracle

Give supply-chain, insurance, logistics, and travel AI agents live authoritative hazard monitoring across **NASA EONET v3**, **USGS Earthquake Hazards**, **US NOAA Weather Alerts**, and **Open-Meteo Global Forecasts** with zero upstream API keys.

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
- `nasa_eonet_disasters` (`category`, `maxItems`): Active global wildfires, severe storms, volcanic eruptions & sea-ice hazards.
- `usgs_earthquake_seismic` (`minMagnitude`, `maxItems`): Real-time global earthquakes with depth, coordinates, tsunami flag & alert level.
- `openmeteo_weather_forecast` (`city` or `lat`/`lon`): Global current weather, 3-day highs/lows & `CLEAR`/`MODERATE`/`SEVERE` flag.
- `noaa_weather_alerts` (`area`, `maxItems`): Official US National Weather Service warnings & advisories.

## Live Sandboxes & Direct Shop
- **Live 76-API Hub**: https://b2b-x402-gateway.lushha21.workers.dev/
- **Direct Base x402 Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
