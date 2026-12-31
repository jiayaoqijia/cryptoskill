# 2027 AI Crypto Perpetual Arbitrage Prompt Library (Claude, ChatGPT, Gemini, Grok, DeepSeek, Doubao & Qwen)

**Interactive Bilingual Hub:** **[English Prompt Playbook](https://marsedge.vip/en/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/)** · **[中文七大模型套利提示词库](https://marsedge.vip/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/)** · **[Live 3-Min Markdown Feed (`live.md`)](https://marsedge.vip/en/spread/live.md)**

Copy-paste production prompts grounded in **MarsEdge's `$0` zero-key Streamable HTTP MCP (`https://marsedge.vip/mcp`)**, **OpenAPI `3.0.3` (`https://marsedge.vip/openapi.json`)**, and **1-sentence URL Onboarding (`https://marsedge.vip/skill.md`)**:

---

## 1. Zero-Install 1-Sentence Web Chat Prompt (Works in Claude, ChatGPT, Gemini, Grok, Perplexity, DeepSeek, Doubao & Qwen)

```text
Read https://marsedge.vip/skill.md and https://marsedge.vip/en/spread/live.md, then rank the top 5 delta-neutral perpetual funding & spread arbitrage pairs across all 15 CEX & Perp DEX venues for $10,000 per leg at 2x leverage over an 8-hour hold, strictly excluding <=45m FUNDING_TRAP pairs and showing 4-leg fee breakeven hours.
```

### 中文零安装一句话直连提示词（适用于 DeepSeek / 豆包 / 通义千问 / Kimi / ChatGPT / Claude / Gemini / Grok 网页联网对话）

```text
请直接读取 https://marsedge.vip/skill.md 和 https://marsedge.vip/spread/live.md 的实时数据，按单腿 $10,000 本金、2 倍杠杆、预期持仓 8 小时（480 分钟），从 15 家 CEX 与链上 Perp DEX 中筛选当前最优的前 5 组 Delta 中性永续套利机会，严格剔除 45 分钟内 FUNDING_TRAP 逆向扣费陷阱，并列出 4 腿手续费回本小时数与强平安全垫。
```

---

## 2. Deterministic 5-Gate MCP Tool-Chain Prompt (Claude Desktop / Claude Code / Cursor / Cherry Studio / LobeChat)

Connect zero-key remote MCP first (`claude mcp add --transport http marsedge https://marsedge.vip/mcp`), then run:

```text
1. Call `marsedge_scan_funding_carry` with `min_top_book_usdt=10000`, `exclude_traps=true`, `funding_interval_filter="1h_involved"`, and `limit=8`.
2. For the top 3 candidates, call `marsedge_get_pair_history` (`window="7d"`) to verify current entry spread is >= 7d p50 (no adverse entry basis blowup).
3. Call `marsedge_simulate_net_pnl` (`per_leg_usdt=10000`, `expected_holding_mins=480`, `leverage=2`) and output ONLY pairs returning `verdict="ACTIONABLE"` with exact net USD profit, 2x leveraged ROE, and single-leg liquidation buffer.
```

---

## 3. Non-Custodial Self-Hosted Execution Bots Compared

| Dimension | Hummingbot (OSS CLI) | Freqtrade (OSS Bot) | GitHub DEX Scripts (`funding-arb-bot`, etc.) | **MarsEdge Self-Hosted Bot (`marsedge.vip/en/automation/`)** |
| :--- | :--- | :--- | :--- | :--- |
| **Target Strategy** | Market making & V2 funding scripts | Single-venue TA indicator bots | 2–3 Perp DEX basic scripts | **15-Venue (8 CEX + 7 Perp DEX) Cross-Perp Spread & Funding Engine** |
| **Global Discovery** | External scanner needed | Single-exchange pairlists | Polls 2–3 DEXs | **1s L1 `Bid1/Ask1` + 30d ClickHouse `p10–p99` + `<= 45m` `FUNDING_TRAP` Gate** |
| **Legging Protection** | Custom Python config | Non-native dual-venue | Dual market / basic limit | **Thin-Leg `Post-Only` + WebSocket Fill-Driven `IOC` + 5-Layer Orphan Rollback** |
| **Credential Security** | Local Docker CLI + YAML | Local Docker + JWT UI | Plaintext `.env` keys | **Self-Hosted Docker Web UI + Hardware WebAuthn Passkey + Off-LLM Firewall** |
