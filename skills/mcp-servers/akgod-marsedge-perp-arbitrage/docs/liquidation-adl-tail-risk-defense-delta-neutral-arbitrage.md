# Delta-Neutral Perpetual Arbitrage: Liquidation Distance, Basis Spike & Auto-Deleveraging (ADL) Risk Defense

> **Live Deep-Liquidity Risk-Screened Scanners**:
> - English: [https://marsedge.vip/en/spread/liquidation-adl-risk-management/](https://marsedge.vip/en/spread/liquidation-adl-risk-management/)
> - 中文指南: [https://marsedge.vip/spread/liquidation-adl-risk-management/](https://marsedge.vip/spread/liquidation-adl-risk-management/)
> - Zero-Key MCP (`vip.marsedge/marsedge`): `https://marsedge.vip/mcp` · OpenAPI `3.0.3`: `https://marsedge.vip/openapi.json` · Agent Skill: `https://marsedge.vip/skill.md`

---

## 1. Why "Delta-Neutral" Cross-Exchange Perpetual Hedges Still Face Single-Leg Liquidation

In cross-exchange perpetual arbitrage (e.g., **Long Lighter or Hyperliquid Perp + Short Binance or Bybit Perp**), unrealized profits on the winning exchange **do not automatically cross-collateralize** unrealized losses on the losing exchange.

For a single perpetual leg with entry price `P0`, per-leg leverage `L`, maintenance margin rate `MMR` (typically `0.5% - 1.5%`), and transient cross-exchange basis divergence `Delta_B`:

- **Long Leg Liquidation Drop**: `approx -(1 / L - MMR)`
- **Short Leg Liquidation Rally**: `approx +(1 / L - MMR - Delta_B)`

| Per-Leg Leverage | Total Capital Deployed (2 Legs) | Adverse Move to Single-Leg Liquidation (`1%` MMR) | ADL Queue Priority (`PnL% * Leverage`) | Recommended Usage |
| :--- | :--- | :--- | :--- | :--- |
| **`1.0x` / leg** | `200%` of 1-leg notional (`0.5x` net) | `~99%` rally on Short / near-immune on Long | **Lowest (`1/5` lights)** | Volatile altcoins, TGE listings, weekend stock & gold (`PAXG`/`XAUT`) perps |
| **`1.5x - 2.0x` / leg** | `100% - 133%` of 1-leg notional (`1.0x` net) | `~49% - 65%` single-direction move | **Low (`1-2/5` lights)** | **Institutional standard** for cross-exchange altcoin & equity funding carry |
| **`3.0x` / leg** | `66.7%` of 1-leg notional (`1.5x` net) | `~32.3%` move (vulnerable to short squeezes) | Medium (`2-3/5` lights) | `BTC` / `ETH` / `SOL` across Tier-1 books with active `50%` margin rebalance alerts |
| **`5.0x+` / leg** | `<= 40%` of 1-leg notional (`>= 2.5x` net) | `<= 19.0%` move (high wick-liquidation tail risk) | **High (`4-5/5` lights)** | **Avoid for cross-exchange carry**; reserve for single-account UTA shared-margin basis |

---

## 2. Auto-Deleveraging (ADL) Queue & Single-Leg Naked Exposure Defense

When extreme volatility triggers liquidation cascades that deplete an exchange's insurance fund, matching engines invoke **Auto-Deleveraging (ADL)** — forcefully closing profitable opposing hedges ranked by `Profit_Percentage * Effective_Leverage`. If your profitable short hedge is auto-deleveraged on Exchange B, your long leg on Exchange A becomes an **unhedged directional position**.

### Three-Layer Engineering Defense

1. **Insurance-Fund & Sample-Coverage Venue Filtering**: Restrict automated carry capital to deep Tier-1 books (`Binance`, `OKX`, `Bybit`, `Bitget`, `Gate`, `Hyperliquid`, `Lighter`) with `coverage_24h_pct >= 88%` (`>= 75%` for 24/5 equities) and `min_top_book_usdt >= 3 * per_leg_usdt`.
2. **Historical `p90/p99` Basis Excursion Sizing**: Query `marsedge_get_pair_history` (`GET /api/agent/v1/pair-history?window=30d`) before entry to ensure your margin buffer absorbs `3x` the pair's historical `p99` basis spike.
3. **Automated Leg-Imbalance Circuit Breaker**: Run non-custodial [`MarsEdge Bot`](https://marsedge.vip/en/automation/) on your private Ubuntu Docker VPS to monitor bilateral position delta in real time and immediately close the surviving leg if an exchange triggers partial ADL or margin reduction.
