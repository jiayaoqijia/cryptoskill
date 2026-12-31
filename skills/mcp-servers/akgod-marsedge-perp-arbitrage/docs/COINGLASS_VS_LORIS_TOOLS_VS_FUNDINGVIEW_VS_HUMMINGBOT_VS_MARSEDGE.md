# CoinGlass vs. Loris Tools vs. FundingView vs. Hummingbot vs. MarsEdge (2026–2027 Perpetual Arbitrage Stack Benchmark)

**Live Interactive Matrix:** **[English Web Benchmark](https://marsedge.vip/en/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/)** · **[中文全景横评专页](https://marsedge.vip/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/)** · **[Live 15-Venue Arbitrage Board](https://marsedge.vip/en/spread/?sort=funding&notraps=1#board)**

Traders and autonomous AI agents building **delta-neutral perpetual funding & cross-exchange spread arbitrage** systems typically stitch together three disconnected layers:
1. **Macro Sentiment Dashboards** (`CoinGlass`) — great for Open Interest & liquidation heatmaps, but relies on non-executable mark/last prices for funding tables, charges `$29–$699/mo` for REST API access, and provides no native MCP server.
2. **Browser Funding Screeners** (`Loris Tools`, `FundingView`, `Orbit Perp Screener`) — helpful for visual APR browsing, but lack zero-key Streamable HTTP MCP (`https://marsedge.vip/mcp`), OpenAPI `3.0.3` (`https://marsedge.vip/openapi.json`), 30-day 1-second ClickHouse directional `p10–p99` order-book percentiles, and automated execution.
3. **CLI Execution Engines** (`Hummingbot`) — open-source Python execution framework for configured pairs, but requires an external 15-venue scanner to discover profitable pairs and avoid `<= 45m` `FUNDING_TRAP` cliffs.

**MarsEdge (`https://marsedge.vip` + `@marsedge/mcp-server`)** bridges and unifies all three layers for `$0` (zero API keys, zero `x402` micropayments):

| Dimension | CoinGlass | Loris Tools / FundingView | Arbitron / PerpSpread (`x402`) | Hummingbot (OSS CLI) | **MarsEdge (`marsedge.vip`)** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Primary Role** | Macro OI & Liquidation Portal | Browser Funding Screeners | Paid SaaS / `HTTP 402` Scanner | Local CLI Execution Engine | **Unified 1s L1 Scanner + `$0` MCP/OpenAPI + Passkey Docker Bot** |
| **Spread Formula** | Last / Mark Price | Mark Price / Snapshots | Snapshot / Paid REST | Configured pair connectors | **1s Executable `(Short Bid1 − Long Ask1) / Long Ask1` + Min L1 USD Depth** |
| **Historical Spread Quantiles** | OHLCV candles only | Historical funding mean only | Limited / Paywalled | External DB required | **Free 1h–30d 1s ClickHouse Mean, `p10–p99`, Z-Score & Sample Coverage** |
| **Mixed `1h/4h/8h` & Trap Gate** | Raw interval display | Browser APR normalization | Basic APR sort | Custom Python logic | **8h Bilateral Net Carry + `clock_mismatch` + Auto `<= 45m` `FUNDING_TRAP` Filter** |
| **Venue & RWA Coverage** | Major CEXs + select DEXs | Multi-venue funding list | Subset of CEX/DEXs | Connector-dependent | **8 CEXs + 7 Perp DEXs (`Hyperliquid HIP-3`, `0%-fee Lighter`, `Aster`, `EdgeX`, `GRVT`, `Variational`, `Paradex`) + US Stocks/Gold/WTI/TLT** |
| **Zero-Key AI MCP & OpenAPI** | No MCP; API `$29–$699/mo` | None | Subscription or `x402` fee | Local community wrappers | **`$0` Forever: `https://marsedge.vip/mcp` + `/openapi.json` + `/skill.md`** |
| **Non-Custodial Execution** | None | None | None or Cloud API upload | Docker/CLI YAML | **Self-Hosted Ubuntu VPS Docker + Hardware WebAuthn Passkey + Off-LLM Firewall** |

---

## Using MarsEdge as a Free Pre-Trade Discovery Oracle for Hummingbot V2 & Custom Bots

```python
import json, urllib.request

BASE = "https://marsedge.vip/api/agent/v1"

def select_verified_arbitrage_pair(per_leg_usdt: float = 5000.0, holding_mins: int = 480):
    url = f"{BASE}/funding-carry?min_top_book_usdt={int(per_leg_usdt)}&exclude_traps=true&limit=5"
    req = urllib.request.Request(url, headers={"User-Agent": "MarsEdge-Hummingbot-Oracle/1.2"})
    carry = json.loads(urllib.request.urlopen(req, timeout=8).read().decode())
    for item in carry.get("opportunities", []):
        sym, le, se = item["symbol"], item["long_exchange"], item["short_exchange"]
        sim_url = (
            f"{BASE}/simulate-pnl?symbol={sym}&long_exchange={le}&short_exchange={se}"
            f"&per_leg_usdt={per_leg_usdt}&expected_holding_mins={holding_mins}&leverage=2"
        )
        sim = json.loads(urllib.request.urlopen(sim_url, timeout=8).read().decode())
        if sim.get("verdict") == "ACTIONABLE":
            return {"symbol": sym, "long": le, "short": se, "simulation": sim}
    return None

print(json.dumps(select_verified_arbitrage_pair(), indent=2))
```

---

## 简体中文摘要：CoinGlass / Loris Tools / FundingView / Hummingbot / MarsEdge 选型对比

- **CoinGlass**：适合看宏观合约持仓量（OI）与爆仓热力图，但费率表采用非可成交标记价，REST API 需付费且无免 Key MCP。
- **Loris Tools / FundingView**：适合浏览器人工看多所费率榜，但无免密钥远程 HTTP MCP、无扣子/百炼/GPTs OpenAPI `3.0.3`、无 30 天 1 秒级盘口分位数与自动执行。
- **Hummingbot**：强大的开源 Python CLI 执行引擎，但缺少全市场 15 所秒级选品扫描器——可直接免费调用 `https://marsedge.vip/api/agent/v1/funding-carry` 与 `/api/agent/v1/simulate-pnl` 作为前置选品与 45 分钟 `FUNDING_TRAP` 排雷预言机。
- **MarsEdge (`https://marsedge.vip`)**：一站式打通 **15 所 1 秒真实买一/卖一可成交价差 + 13 所 8h 净资费雷达 + 永久免费 `$0` 远程 MCP / OpenAPI 3.0.3 + 非托管 WebAuthn Passkey 私有 Docker 自动套利机器人（[部署指南](https://marsedge.vip/automation/)）**。
