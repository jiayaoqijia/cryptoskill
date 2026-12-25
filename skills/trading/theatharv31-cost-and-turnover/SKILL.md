---
name: cost-and-turnover
description: Measure a portfolio's turnover, the breakeven trading cost at which its mean return reaches zero, its net Sharpe ratio across a grid of cost assumptions, and how much a no-trade buffer saves. Use before trusting any backtest reported before costs, when choosing a rebalance rule, or when asked whether a strategy survives realistic fees and slippage.
---

# Cost and turnover

**Question this answers:** how much trading does the strategy need, and at what cost per trade does its edge disappear?

A daily cross-sectional book can trade its whole gross exposure every day. At that speed a few basis points per trade decide everything, so a "before costs" Sharpe ratio says little. The single number a reviewer asks for first is the **breakeven cost**: the cost per unit traded at which the mean net return is zero.

Use it on a sequence of target weights and per-period asset returns. Don't use it for single trades (use `trade-ledger-profile`), or for market impact that grows with size. The cost here is linear in traded notional, so it is an upper bound on what the strategy can afford.

## 1. Fix the conventions first (and write them down)

- **Weights** are fractions of equity held over each period (negative = short). **Returns** are each asset's simple return over that same period. Include financing in the returns: borrow fees on shorts, futures roll and carry, or funding on perpetuals (`perp-pnl-ledger` gives funding separately).
- **Cost** is in basis points of traded notional, one way: fee plus half-spread plus slippage. Use the fee tier you would actually have, taker if the strategy crosses the spread.
- **Turnover basis.** The helper requires you to choose:
  - `drifted`: before rebalancing, weights have moved with the period's returns. This is what a real book must trade, and the default to prefer.
  - `previous_target`: ignores drift. It understates turnover, but matches some backtesters, so use it only for reconciling against one.
- **Initial trade.** `count_initial_trade` (default true) counts building the first book from flat. Over short samples this matters.

## 2. Run it

```bash
python3 -I scripts/costs.py < book.json
```

For each buffer width it reports:
- the gross annual mean and Sharpe ratio;
- `traded_per_period_mean` and `turnover_annual` (fractions of equity);
- `breakeven_cost_bps`;
- a `cost_grid` with the net annual mean, net Sharpe and the share of gross return eaten by costs at each cost level.

## 3. Read it

- **Breakeven against your real cost.** Compare `breakeven_cost_bps` with your all-in one-way cost. A breakeven within about 2× of the real cost leaves no room for impact, worse fills or a weaker edge out of sample.
- **Cost share of gross.** Practitioners often budget costs at no more than about a third of gross return. Above that, the strategy is mainly a bet on execution.
- **Buffers.** A no-trade band (`buffers`) skips small rebalances and trades only to the edge of the band. It usually cuts turnover a lot and raises the net Sharpe at realistic costs. Pick the band on development data and treat it as one more tried variant (`selection-bias-check`).
- **Gross changes with the buffer.** The held book differs from the target, so the gross return changes too. On a short sample that difference is mostly noise. Judge buffers on net results and turnover, not on gross.
- **Linear costs are optimistic.** Impact grows with size. If the strategy needs to scale, check capacity separately.

## 4. Report

State the cost assumption and fee tier, the turnover basis, the annual turnover, the breakeven cost, and the net Sharpe at your realistic cost, e.g. "Turnover 411× per year; breakeven 7.7 bp; net Sharpe at 10 bp −0.36. With a 5% buffer: breakeven 11.5 bp, net Sharpe at 10 bp 0.19."

## References

- R. Novy-Marx, M. Velikov (2016), "A Taxonomy of Anomalies and Their Trading Costs", *Review of Financial Studies* 29(1).
- R. Grinold, R. Kahn (2000), *Active Portfolio Management*, 2nd ed., McGraw-Hill: transaction costs and turnover.
- R. Carver (2015), *Systematic Trading*, Harriman House: cost budgets and trading speed.
- L. Harris (2003), *Trading and Exchanges*, Oxford University Press: components of trading cost.
