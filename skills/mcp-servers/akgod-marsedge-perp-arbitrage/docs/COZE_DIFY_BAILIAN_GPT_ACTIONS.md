# 10-Second Zero-Key OpenAPI `3.0.3` Setup: ChatGPT Custom GPT Actions, Dify, Coze (Doubao / 扣子), Alibaba Cloud Bailian (Qwen / 阿里云百炼) & FastGPT

Import **`https://marsedge.vip/openapi.json`** directly by URL (`Authentication = None`) to equip any OpenAPI-capable AI agent with 1-second perpetual futures spreads, 1h–30d directional baselines, `1h / 4h / 8h` normalized funding-rate carry APR, `<=45m FUNDING_TRAP` warnings, and 4-leg net PnL + leveraged margin ROE simulations across **15 CEX & Perp DEX venues** (Crypto + 24/7 tokenized US stocks & ETFs: `NVDA`, `TSLA`, `AAPL`, `MSFT`, `MSTR`, `COIN`, `QQQ`).

- **Live English Tutorial**: https://marsedge.vip/en/spread/coze-dify-bailian-gpt-actions-arbitrage/
- **中文图文配置指南**: https://marsedge.vip/spread/coze-dify-bailian-gpt-actions-arbitrage/
- **OpenAPI `3.0.3` Schema URL**: `https://marsedge.vip/openapi.json`

## Why Direct `fapi.binance.com` Schemas Fail in Cloud Agent Builders

1. **Cloud Geo-Blocks & Timeouts**: OpenAI Custom GPT Actions run on US cloud egress IPs where `fapi.binance.com` and `api.bybit.com` return `HTTP 451 / 403`. Coze CN (扣子国内版) and Alibaba Bailian (阿里云百炼) run on Mainland China cloud nodes where direct CEX endpoints time out. `https://marsedge.vip/api/agent/v1/*` responds `HTTP 200` globally over Cloudflare HTTPS edge.
2. **Response Size Overflows**: Calling `/fapi/v1/premiumIndex` without a symbol dumps a ~350 KB JSON array that breaks GPT Actions' `100 KB` response limit. MarsEdge returns pre-ranked, compact payloads (`limit=10`, typically `4–12 KB`).
3. **Dynamic `1h / 4h / 8h` Funding Normalization & `FUNDING_TRAP` Defense**: Naive `funding_rate * 3 * 365` formulas understate dynamically switched `1h` altcoins by `8x` and miss imminent early debits (`<=45m`).
4. **Zero-Key Read-Only Security**: No exchange trading API keys are ever uploaded to third-party LLM clouds.

## Platform Quick-Import Matrix

| Platform | Navigation Path | Schema URL | Authentication |
| :--- | :--- | :--- | :--- |
| **ChatGPT Custom GPTs** | `Configure -> Actions -> Create new action -> Import from URL` | `https://marsedge.vip/openapi.json` | `None` |
| **Dify (Cloud & Docker)** | `Tools -> Custom -> Create Custom Tool -> Import via URL` | `https://marsedge.vip/openapi.json` | `None` |
| **Coze / 扣子 (Doubao / 豆包)** | `Workspace -> Plugins -> Create Plugin -> Import via URL` | `https://marsedge.vip/openapi.json` | `No Auth (免鉴权)` |
| **Alibaba Bailian / 阿里云百炼 (Qwen)** | `Plugins -> Custom OpenAPI Plugin -> Import OpenAPI 3.0` | `https://marsedge.vip/openapi.json` | `None` |
| **FastGPT / LobeChat / Tencent Yuanqi** | `Plugin / HTTP Toolset -> OpenAPI Schema URL` | `https://marsedge.vip/openapi.json` | `None` |
