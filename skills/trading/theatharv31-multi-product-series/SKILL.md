---
name: multi-product-series
description: Structure several products into one tradable series - the ETF trick for baskets, spreads and indices (rebalances, dividends or carry, currency or contract-value conversion, rebalance and bid-ask costs, series volume), PCA weights that place a risk target on chosen principal components, and a rolled futures series with roll gaps and a non-negative price index (López de Prado, 2018, section 2.4). Use when a strategy trades a basket, ETF-like portfolio, spread or futures contracts that expire, before building bars or features on it.
---

# Multi-product series

**Question this answers:** how do you turn several products into one series you can model and trade, without fake jumps or hidden costs?

Raw prices of a basket, a spread or a sequence of futures contracts are not a tradable series. Weights drift between rebalances, currencies and contract sizes differ, dividends and carry are paid, and each futures roll creates a price jump that never happened to anyone holding the position. A model trained on such a series learns from those artefacts.

Use it for baskets, ETF-like portfolios, spreads, indices and futures. For one product, go straight to `single-product-bars`.

## 1. ETF trick: one series for a portfolio

Treat the portfolio as a virtual ETF that starts at $1 (`initial_value`) and reinvests its P&L. For each bar give each asset's open, close and optionally volume, dividend (or carry) and `point_value`, the value of one price point in the series' currency. That covers contract multipliers and foreign currencies. On rebalance bars, give the target `weights`.

- **Holdings** are set on a rebalance bar using the *next* bar's open, where they can actually be traded, and de-levered by Σ\|w\|. The first bar must carry weights; the last cannot.
- **Value:** K_t = K_{t−1} + Σ h·φ·(Δprice + dividend), with Δprice measured from the open on the bar after a rebalance.
- **Costs** stay out of K, as in the book, and are reported separately:
  - `rebalance_cost`: the book's formula, which closes and reopens every position. It fits a roll into a new contract.
  - `rebalance_cost_turnover_only`: charges only units that change. It fits an ordinary rebalance of the same instruments.
  - `unit_trade_cost`: the cost of buying or selling one unit of the series.
- **Volume** of the series is the volume of its least liquid member scaled by holdings: min v_i/\|h_i\|.
- The output `series` (time, price = K, size = volume) can be passed as trades to `single-product-bars`.

## 2. PCA weights: risk on chosen components

Give a covariance matrix (or a return history to estimate one) and a `risk_distribution`, the share of risk to put on each principal component, largest first. The weights are w = W·β with β_n = σ·√(R_n/λ_n), so portfolio volatility equals `risk_target` and component n carries share R_n of the variance. The default, as in the book, puts all risk on the smallest-variance component: a portfolio built to hedge out the main common factors.

- **Point in time.** Estimate the covariance only from data before the period the weights are used in.
- **Small components are fragile.** Most of the eigenvalue spectrum of an empirical correlation matrix is consistent with pure estimation noise (Laloux, Cizeau, Bouchaud & Potters, 1999), so weights that load on the small components rest on poorly estimated quantities and can be large and unstable. Check `weights` for leverage, and re-estimate on a later window before trusting them.
- **Signs of eigenvectors are arbitrary.** Each is oriented so that its largest element is positive.

## 3. Futures roll: one continuous series

Give each bar's contract, open and close. At each roll, the gap is the new contract's first open minus the previous bar's close. Gaps are cumulated and subtracted, either backwards (`match_end: true`: the last price matches the market) or forwards.

- **Use the rolled series for returns, not price levels.** Backward-adjusted prices can turn negative. The helper counts non-positive rolled prices, and builds a `price_index` from returns (rolled change divided by the previous raw close), which stays positive.
- **The gap includes the old contract's move between its last close and the new contract's open.** That move is removed from the series. If you have both contracts' prices at the same moment, the roll can be measured more precisely.

## 4. Run it

```bash
python3 -I scripts/series.py < series.json
```

## 5. Report

For the ETF trick, give the rebalance schedule, final value gross and net, and costs on both bases. For PCA weights, give the eigenvalues, the share of variance explained, the risk distribution, the weights and their gross leverage. For a roll, give the roll dates and gaps, and the total return of the raw against the rolled series.

## References

- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley, ch. 2 (section 2.4: the ETF trick, PCA weights, single future roll).
- M. Avellaneda, J.-H. Lee (2010), "Statistical Arbitrage in the U.S. Equities Market", *Quantitative Finance* 10(7): principal-component portfolios.
- A. Meucci (2009), "Managing Diversification", *Risk*, pp. 74–79: allocating risk across principal components.
- L. Laloux, P. Cizeau, J.-P. Bouchaud, M. Potters (1999), "Noise Dressing of Financial Correlation Matrices", *Physical Review Letters* 83(7).
