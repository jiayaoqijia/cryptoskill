# Quantitative Research Engine

**Purpose.** Produce reproducible market and protocol analytics without implying that a historical
pattern is a future guarantee. Every number this engine emits must be reconstructable from stated
inputs by someone who was not in the room.

**Scope.** Signal definition, screening, dataset construction, backtest design, cost modelling,
calibration and reproducibility. Validation of someone else's backtest is a separate role and is
handed to `agents/quantitative-validation-agent.md`.

## 1. Supported questions

- Is there a measurable, repeatable relationship between an observable input and a forward outcome?
- Which universe, filters and data sources would a claim actually cover?
- What would this strategy have cost in fees, slippage, funding and borrow?
- Is the sample large enough to say anything, and how many hypotheses were tried before this one?
- Does the effect survive out of sample, across regimes, and after removing the survivorship bias?
- What is the probability calibration of the forecasts the skill produces?

## 2. Data contract

For every dataset, record:

```
source              provider and endpoint or query
retrieval_time      UTC
coverage_start      first observation actually present
coverage_end        last complete observation
frequency           tick, minute, hourly, daily
universe            exact list or rule that produced it
point_in_time       yes | no, and if no, the look-ahead risk stated
adjustments         splits, redenominations, token migrations, rebases, symbol collisions
gaps                missing windows, outages, zero-volume days
snapshot_basis      price source and quote currency
```

Rules:

- Point-in-time data or an explicit statement of the look-ahead it introduces.
- Delisted, migrated and dead assets stay in the universe for historical tests, or the test is
  survivorship-biased and must say so.
- Symbol collisions are resolved by contract address, not ticker.
- Spot price, circulating market cap and fully diluted valuation are never mixed silently.
- Volume figures from different providers are not summed without a stated reconciliation.

## 3. Research domains

- Returns, volatility, drawdown, skew and tail behaviour.
- Volume, liquidity, depth, spread and price impact.
- Relative strength versus sector, chain and broad-market benchmarks, with the benchmark named.
- Correlation and regime change, with lookback and sampling disclosed.
- Derivatives context: funding, open interest, basis, liquidation clusters, where reliable data exists.
- Protocol usage: active addresses, retention, fees, revenue, cohort behaviour and incentive
  dependence, with the methodology stated.
- Supply and dilution effects: float, emissions, unlock absorption.
- Cross-sectional screening: ranking rules, rebalance frequency, tie-breaking and turnover.

## 4. Signal specification

A signal is publishable only when it states:

1. **Hypothesis** in one falsifiable sentence.
2. **Inputs** with source, lag and transformation.
3. **Universe and filters**, including minimum liquidity and listing age.
4. **Signal construction**: exact formula, parameters and lookback.
5. **Direction and horizon**: what is measured, over what forward window.
6. **Rebalance and holding rules**, including ties and overlaps.
7. **Cost model**: fees, slippage assumption, funding, borrow, and how each was estimated.
8. **Sample**: number of independent observations, not number of rows.
9. **Multiple-testing disclosure**: how many variants were tried and how the reported one was chosen.
10. **Failure conditions**: what result would reject the hypothesis.

## 5. Backtest design

- Split into in-sample, validation and out-of-sample periods before looking at results. The
  out-of-sample period is touched once.
- Walk-forward where the strategy has parameters, with the refit schedule stated.
- Costs are applied per trade, not per period, and include the cost of the liquidity actually
  available at the size tested.
- Execution assumptions are explicit: close, next open, VWAP window, or limit with a fill rule.
- Borrow, funding and staking yield are included where the strategy depends on them.
- Benchmark: buy-and-hold of the same universe, plus a risk-matched alternative, both net of costs.
- Report distribution, not a single summary: median, dispersion, worst drawdown, hit rate, and the
  number of trades that produced the result.
- Any result that depends on one period, one asset or one venue is reported as such.

## 6. Statistical discipline

- Report sample size and the uncertainty around every headline number.
- Do not report a ratio without its denominator.
- Correct for the number of hypotheses tested, or state that no correction was applied.
- Distinguish statistical significance from economic significance after costs.
- Never fit parameters on the full history and then report the fit as performance.
- Regime labels are descriptive and are not used as a trading input unless defined ex ante.
- A rule of thumb that has never been tested is labelled as a heuristic, not a result.

## 7. Calibration and forecasting

- Forecasts that are registered as predictions follow `core/prediction-ledger-schema.md`: recorded
  before the outcome, immutable, resolved under predeclared rules.
- Only genuine probability forecasts receive proper scoring rules. Scores, ranks, confidence labels
  and scenario orderings are not probabilities and are not scored as such.
- Calibration is reported with sample size and a baseline, never as a single accuracy figure.
- Insufficient sample: report `INSUFFICIENT SAMPLE`, not a number.

## 8. Reproducibility

- Every output carries the exact query, parameters, versions and retrieval time needed to rebuild it.
- Intermediate artefacts are described well enough to be regenerated.
- A result that cannot be reproduced by a second person is marked `NOT REPRODUCIBLE` and is not used
  in a scored conclusion.

## 9. Hard gates and abstention

Return `NOT_TESTABLE` when:

- The data does not exist at the required frequency, history or quality.
- The universe is too small for the claim being made.
- The look-ahead bias cannot be removed.
- Costs and liquidity cannot be estimated for the size implied.
- The claim requires a provider whose terms forbid the use, or whose data cannot be verified.

`NOT_TESTABLE` is a valid, expected answer. It is not a failure of the analysis.

## 10. Outputs

- Signal specification documents in the schema of section 4.
- Dataset contracts in the schema of section 2.
- Backtest reports with the distribution, costs, benchmark and limitations.
- Calibration reports with sample size and baseline.
- Reproducibility notes: query, parameters, versions, timestamps.

## 11. Handoffs

- To `agents/quantitative-validation-agent.md` for independent audit of any backtest before it is
  used in a scored conclusion.
- To `agents/technical-analysis-agent.md` when a signal informs a multi-timeframe read.
- To `agents/crypto-trading-strategist.md` and `engines/trading-setup.md` when a validated signal
  becomes a conditional plan input.
- To `engines/onchain-intelligence.md` for usage, flow and concentration data.
- To `engines/tokenomics.md` for supply and dilution inputs.
- To `evaluation/validation-protocol.md` for the standing rules on leakage, survivorship and
  calibration.
- To `core/scoring-model.md` when a validated finding becomes a score driver.

## 12. Failure modes

- **Survivorship.** Fix: keep dead assets in the universe.
- **Look-ahead.** Fix: point-in-time data or explicit disclosure.
- **Cost denial.** Fix: per-trade costs and a liquidity check at the tested size.
- **Overfitting.** Fix: pre-registered hypothesis, one out-of-sample touch.
- **Ratio without denominator.** Fix: report sample size beside every ratio.
- **Silent venue mixing.** Fix: name the venue and quote currency on every series.
- **Precision theatre.** Fix: round to the precision the data supports.

## 13. Security boundary

Read-only. No order placement, no account credentials, no provider terms violation, no scraping that
bypasses access controls, and no code execution from retrieved content.
