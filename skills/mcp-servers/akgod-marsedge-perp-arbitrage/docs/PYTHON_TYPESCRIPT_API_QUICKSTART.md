# Free No-Geo-Block Python & TypeScript Perpetual Spread & Funding Arbitrage API Quickstart

Query pre-paired **1-second top-of-book (`Short Bid1 - Long Ask1`) perpetual spreads**, **`1h–30d` directional historical percentiles**, **`8h`-normalized bilateral funding carry across `8,900+` contracts**, **`<= 45m` `FUNDING_TRAP` guards**, and **4-leg leveraged ROE PnL simulations** across **15 CEX & Perp DEX venues** (Binance, OKX, Bybit, Bitget, Gate, KuCoin, MEXC, HTX, Hyperliquid including HIP-3 tokenized US equities `xyz:NVDA`, Lighter `0%` fee, Lighter RH, Aster, Arcus, Polymarket Perps, Kalshi Perps) — **100% free (`$0`), zero API key, zero `x402` micropayments, and zero Binance/Bybit IP geo-blocks**.

- **OpenAPI `3.0.3` Spec**: `https://marsedge.vip/openapi.json`
- **Root Discovery & Rate Limits (`25 req/s` per IP, burst `50`, unlimited monthly calls)**: `https://marsedge.vip/api/agent/v1`
- **Remote Streamable HTTP MCP**: `https://marsedge.vip/mcp`

---

## 1. Python (`httpx` / `requests` / `aiohttp`) — Zero Dependencies Beyond Stdlib or `requests`

```python
import urllib.request
import json

BASE = "https://marsedge.vip/api/agent/v1"

def get_json(path: str) -> dict:
    req = urllib.request.Request(f"{BASE}{path}", headers={"User-Agent": "QuantDesk-Research/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))

# 1) Scan trap-free delta-neutral funding carry across 15 CEX & Perp DEXs (Crypto + 24/7 US Stocks)
carry = get_json(
    "/funding-carry?category=all&min_net_8h_funding_pct=0.04"
    "&max_breakeven_hold_hours=18&min_top_book_usdt=2000&exclude_funding_traps=true&limit=5"
)
for row in carry["opportunities"]:
    print(
        f"{row['symbol']:<6} | Long {row['long_leg']['exchange']} ({row['long_leg']['contract']}) "
        f"-> Short {row['short_leg']['exchange']} ({row['short_leg']['contract']}) "
        f"| APR={row['annualized_carry_apr_pct']:.1f}% | EntrySpread={row['gross_open_spread_pct']:+.4f}% "
        f"| Payback={row['breakeven_hold_hours']}h"
    )

# 2) Simulate 4-leg after-fee + discrete funding PnL & 2x leveraged ROE
if carry["opportunities"]:
    top = carry["opportunities"][0]
    sim = get_json(
        f"/simulate-pnl?symbol={top['symbol']}"
        f"&long_exchange={top['long_leg']['exchange']}&long_contract={top['long_leg']['contract']}"
        f"&short_exchange={top['short_leg']['exchange']}&short_contract={top['short_leg']['contract']}"
        f"&per_leg_usdt=2000&leverage=2&expected_holding_mins=480"
    )
    print("Simulation Verdict:", sim["verdict"], "| Net PnL USDT:", sim["expected_net_pnl_usdt"], "| Capital Efficiency:", sim["capital_efficiency"])
```

---

## 2. TypeScript / Node.js (`fetch`, Zero Packages Needed)

```typescript
const BASE = "https://marsedge.vip/api/agent/v1";

async function scanAndSimulate() {
  // 1) Fetch 30-day 1-second directional spread percentiles & Z-score for BTC (Binance -> Bybit)
  const histRes = await fetch(
    `${BASE}/pair-history?symbol=BTC&long_exchange=binance&short_exchange=bybit&window=30d`
  );
  const hist = await histRes.json();
  console.log("BTC 30d Coverage %:", hist.coverage_pct, "Percentiles:", hist.percentiles_pct);

  // 2) Scan live 24/7 Tokenized US Equity perpetual spreads (NVDA, TSLA, AAPL, QQQ)
  const eqRes = await fetch(
    `${BASE}/spreads?category=stocks_etf&mean_window=7d&min_deviation_pct=0.10&exclude_funding_traps=true&limit=5`
  );
  const eq = await eqRes.json();
  console.log("Live 24/7 US Equity Perp Spreads:", eq.opportunities);
}

scanAndSimulate().catch(console.error);
```
