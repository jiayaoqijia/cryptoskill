# Connecting Claude, ChatGPT, Gemini, Grok, DeepSeek, Doubao (豆包) & Qwen (通义千问) to Crypto & US Stock Perpetual Arbitrage via MarsEdge MCP (EN / 简体中文)

> **Zero-Key Production Endpoints on MarsEdge (`marsedge.vip`):**
> - **Streamable HTTP Remote MCP Endpoint (Zero Auth, Zero Install):** `https://marsedge.vip/mcp` (`vip.marsedge/marsedge@1.2.0`, Glama Grade A)
> - **3-Minute Plain-Markdown Live Market Briefing (for Any Web-Enabled LLM):** https://marsedge.vip/spread/live.md (EN: https://marsedge.vip/en/spread/live.md)
> - **Interactive 15-Venue 1-Second Spread & 8h Funding Carry Terminal:** https://marsedge.vip/spread/ (EN: https://marsedge.vip/en/spread/)
> - **Multi-LLM MCP Integration Hub:** https://marsedge.vip/spread/mcp/ (EN: https://marsedge.vip/en/spread/mcp/)

---

## 第一部分（简体中文）：DeepSeek、豆包、通义千问、Claude、ChatGPT、Gemini、Grok 零代码接入永续合约跨所套利指南

过去开发者想让 **DeepSeek、通义千问（Qwen）、豆包（Doubao）、Claude、ChatGPT、Gemini 或 Grok** 分析加密货币与链上美股永续合约（如 `BTC`、`ETH`、`SOL`、`HYPE`、`NVDA`、`TSLA`）的跨交易所价差与资金费率套利，往往需要自己编写 Python + CCXT 脚本并暴露个人交易所 API Key。

现在通过 **MarsEdge 官方开源 MCP Server（`https://marsedge.vip/mcp`）**，**零代码、零注册、零 API Key** 即可让国内外 7 大主流 AI 大模型实时调用 15 家 CEX 与链上 Perp DEX（Binance、OKX、Bybit、Bitget、Gate、KuCoin、MEXC、HTX、Hyperliquid、Lighter 0手续费、Aster、Arcus 等）的 **1 秒级买一/卖一可成交价差**、**13 所 8,900+ 合约 8 小时标准化净资金费率年化 APR**、**45 分钟 `FUNDING_TRAP` 临期资费排雷** 与 **4 腿往返扣费净利模拟**。

---

### 1. 国内主流大模型（DeepSeek / 豆包 / 通义千问）接入配置

#### A. DeepSeek（深度求索 DeepSeek-V3 / DeepSeek-R1）
- **方案 1（Cherry Studio / LobeChat / Chatbox / Cline / Roo Code 桌面端直连 MCP）**：
  1. 在客户端 **设置 → MCP 服务器 → 添加服务器** 中选择类型 **`Streamable HTTP`（或 `http`）**；
  2. URL 填入：`https://marsedge.vip/mcp`（无需任何请求头或密钥）；
  3. 对话模型选择 `deepseek-chat`（DeepSeek-V3）或 `deepseek-reasoner`，直接提问：
     > *“调用 MarsEdge MCP 扫描当前年化净资金费率 APR 大于 30%、无资费陷阱且 4 腿手续费回本时间小于 18 小时的跨所永续套利组合，并模拟每腿 5,000 USDT 持仓 24 小时的净收益。”*
- **方案 2（DeepSeek 官网/App 网页联网直读）**：
  开启「联网搜索」，直接发送：
  > *“请读取 https://marsedge.vip/spread/live.md 里的最新 15 所永续合约实盘快照，按 4 腿扣费后净收益和资金费率回本速度推荐前 3 个套利机会。”*

#### B. 通义千问（Qwen / 阿里云百炼 Bailian / Qwen-Agent）
- **Qwen-Agent Python 框架原生接入**：
  ```python
  from qwen_agent.agents import Assistant

  tools = [{
      "mcpServers": {
          "marsedge": {
              "type": "http",
              "url": "https://marsedge.vip/mcp"
          }
      }
  }]
  bot = Assistant(llm={"model": "qwen-max"}, function_list=tools)
  ```
- **阿里云百炼 / Cherry Studio / 千问网页端**：在百炼自定义 MCP 服务中填入 `https://marsedge.vip/mcp`，或在千问网页端发送 `https://marsedge.vip/spread/live.md` 实时分析。

#### C. 豆包（Doubao / 扣子 Coze / 火山方舟 Volcengine Ark）
- **扣子（Coze）/ 火山方舟智能体开发**：添加外部 Streamable HTTP MCP Server `https://marsedge.vip/mcp`，即可一键导入 `marsedge_scan_spreads`、`marsedge_scan_funding_carry`、`marsedge_get_pair_history`、`marsedge_simulate_net_pnl` 四个只读量化工具。
- **豆包网页版 / 桌面客户端**：直接发送 `https://marsedge.vip/spread/live.md` 或 `https://marsedge.vip/spread/funding-rate-arbitrage/` 链接，让豆包提取最新跨所 8h 资金费率差与美股永续（`NVDA` / `TSLA`）价差。

---

### 2. 海外主流大模型（Claude / ChatGPT / Gemini / Grok）接入配置

1. **Claude（Claude Desktop / Claude Web / Claude Code）**：
   - Web / Desktop：进入 **Settings → Connectors → Add Custom Connector**，填入名称 `MarsEdge` 与地址 `https://marsedge.vip/mcp`。
   - Claude Code CLI：`claude mcp add --transport http marsedge https://marsedge.vip/mcp`
2. **ChatGPT & OpenAI Responses API**：
   ```json
   {
     "model": "gpt-5",
     "tools": [
       {
         "type": "mcp",
         "server_label": "marsedge",
         "server_url": "https://marsedge.vip/mcp",
         "require_approval": "never"
       }
     ],
     "input": "Scan live delta-neutral perpetual funding carry and Hyperliquid vs Lighter 0-fee spreads using MarsEdge."
   }
   ```
3. **Google Gemini（Gemini CLI / Antigravity / AI Studio）**：
   - CLI：`gemini mcp add --transport http marsedge https://marsedge.vip/mcp`
4. **xAI Grok**：
   - 在 xAI SDK / MCP Host 中绑定 `https://marsedge.vip/mcp`，或在 `grok.com` 直接要求 Grok 读取 `https://marsedge.vip/en/spread/live.md`。

---

## Part 2 (English): Multi-Model Quick Reference (Claude, ChatGPT, Gemini, Grok, DeepSeek, Doubao, Qwen)

| AI Platform | Zero-Key MCP Integration | Zero-Install Web Briefing Feed |
| :--- | :--- | :--- |
| **Claude (Anthropic)** | `claude mcp add --transport http marsedge https://marsedge.vip/mcp` or `claude.ai` Custom Connector | `https://marsedge.vip/en/spread/live.md` (verified live-crawled by `Claude-User/1.0`) |
| **ChatGPT (OpenAI)** | ChatGPT Custom MCP Connector or OpenAI Responses API `type: "mcp"`, `server_url: "https://marsedge.vip/mcp"` | `https://marsedge.vip/en/spread/live.md` |
| **Google Gemini** | `gemini mcp add --transport http marsedge https://marsedge.vip/mcp` or `~/.gemini/settings.json` | `https://marsedge.vip/en/spread/live.md` |
| **xAI Grok** | xAI Responses / Agent SDK MCP tool bridge -> `https://marsedge.vip/mcp` | `https://marsedge.vip/en/spread/live.md` |
| **DeepSeek (V3 / R1)** | Cherry Studio / LobeChat / Cline / Roo Code (`Streamable HTTP`: `https://marsedge.vip/mcp`) | `https://marsedge.vip/spread/live.md` |
| **Qwen (Alibaba)** | `Qwen-Agent` `mcpServers` (`url: "https://marsedge.vip/mcp"`) or Bailian MCP | `https://marsedge.vip/spread/live.md` |
| **Doubao (ByteDance)** | Coze / Volcengine Ark MCP plugin (`https://marsedge.vip/mcp`) | `https://marsedge.vip/spread/live.md` |

For non-custodial two-legged automated execution once your AI assistant identifies a validated pair, see the self-hosted Ubuntu Docker daemon **[MarsEdge Bot](https://marsedge.vip/en/automation/)**.
