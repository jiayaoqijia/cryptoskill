---
name: edge-attribution
description: Separate a trading signal's apparent edge into market direction, asset selection and genuine alpha by comparing each trade with a same-window benchmark, with costs and long/short signs handled correctly. Use when a long-only or short-only result looks strong, when long and short sides disagree, when a "market-neutral" long/short book may still carry market beta, or before calling a signal predictive.
---

# Edge attribution

**Question this answers:** is this profit skill, or just exposure the market paid for?

A long-only strategy in a rising market looks good almost regardless of what it selects. Raw returns cannot tell timing, selection and luck apart. Benchmarks over the same window can.

Use it for event-driven or discretionary-rule strategies with clear entry and exit times. For a continuously held book, use the beta check in section 4. For a full factor decomposition, regress the returns on the factor returns of your asset class (e.g. Fama & French, 1993 for equities, or Liu, Tsyvinski & Wu, 2022 for crypto assets).

## 1. Build benchmarks over the same windows

For every trade, compute the benchmark's raw return over **exactly** the trade's [entry, exit] window, in the same direction:

| Benchmark | What beating it shows |
|---|---|
| Equal-weight basket of the eligible universe | Asset selection beyond market direction |
| The same asset at random or matched times | Timing beyond holding the asset |
| A simple trigger (e.g. "after a 3% market drop") | The rule adds something beyond a known effect |
| Assets matched on trailing return, volatility and liquidity | Selection beyond known characteristics |

Fix the benchmark before looking at results. Choose the universe from what was eligible **at entry**.

## 2. Get signs and costs right

```bash
python3 -I scripts/attribution.py < trades.json
```

For each leg: `net = sign × raw_return − cost`, with sign +1 for long and −1 for short. The cost is always subtracted. A common bug writes the short side as `−(raw − cost)`, which *credits* the cost to shorts. The helper's tests cover this.

`charge_benchmark` must be stated explicitly:
- `true` compares against an alternative you could trade, so it pays the same costs.
- `false` compares against a frictionless reference.

## 3. Read the output

- **mean_excess and t-stats.** `t_iid` assumes independent trades. `t_clustered` groups trades by UTC entry day, because trades entered at the same time share a market move. Trust the clustered number, and note how many clusters there are. With fewer than about 30, it's weak evidence either way.
- **beta_to_benchmark.** Close to 1 with excess near zero means the strategy is mostly the benchmark.
- **hit_rate_vs_benchmark.** The share of trades that beat their benchmark.
- **By side.** Report long and short separately. Unequal trade counts across sides can make one side look better through exposure alone.

## 4. Book-level check: hidden market beta

A dollar-neutral long/short book is **not** beta-neutral when the longs and shorts have different betas: for example, long high-beta assets and short low-beta ones. In a rising market that difference looks like alpha.

```bash
python3 -I scripts/book_beta.py < book.json   # rows of {time, book, market, optional long, short}
```

- **`beta`, `t_beta_nw`:** the OLS beta of the book on the market (an index, or the largest asset in the universe), with Newey-West standard errors. A significant beta means part of the P&L is market exposure.
- **`alpha_annual`, `t_alpha_nw`:** what is left after beta. This is the number to defend.
- **`sharpe_annual_hedged` vs `sharpe_annual_book`:** the Sharpe ratio after removing `beta × market`.
- **`mean_annual_from_beta`:** the part of the annual mean explained by beta times the realised market return.
- **`legs`:** the beta of each leg. Leg betas add up to the book beta, which shows which side carries the exposure.
- **`beta_first_half` vs `beta_second_half`:** an unstable beta means a static hedge will not hold.

## 5. State what would falsify the edge

Before running, write the result that would make you drop the claim, e.g. "if clustered excess t < 2 against the equal-weight basket, the edge is market timing". Check that one first.

## 6. Report

Give per side: the trade count, mean net, mean benchmark, mean excess, clustered t, the number of clusters and beta. For a book, give the beta with its NW t, alpha with its NW t, and the hedged Sharpe ratio. Conclude in one sentence which explanation survives: market direction, timing, selection, or none.

## References

- E. Fama, K. French (1993), "Common Risk Factors in the Returns on Stocks and Bonds", *Journal of Financial Economics* 33(1).
- Y. Liu, A. Tsyvinski, X. Wu (2022), "Common Risk Factors in Cryptocurrency", *Journal of Finance* 77(2): the equivalent factors for crypto assets.
- A. C. Cameron, D. L. Miller (2015), "A Practitioner's Guide to Cluster-Robust Inference", *Journal of Human Resources* 50(2).
- W. Newey, K. West (1987), "A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix", *Econometrica* 55(3).
