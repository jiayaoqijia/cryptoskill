---
name: discovery-funnel
description: Diagnose a signal-search or rule-mining pipeline stage by stage, showing where candidates are lost and why, and test whether a discovered rule adds anything over simpler controls such as its parent rule or a single condition. Use when a search finds fewer or different rules than expected, when one side or horizon never survives, before crediting an extra entry condition with an edge, or to test whether one strategy's Sharpe ratio is really higher than another's (Ledoit-Wolf).
---

# Discovery funnel

**Questions this answers:**
1. Where in the pipeline do candidates disappear, and is that the intended filter or an accident?
2. Does the rule that survived beat the simpler rules it was built from?

Use it for any multi-stage search: feature or rule mining, screener pipelines, genetic or grid searches, ML candidate generation. Don't use it to check whether the inputs were knowable (`point-in-time-audit`) or how many trials were run (`selection-bias-check`). Use those alongside it.

## 1. Write the stages down in order

List every gate a candidate passes, in the order the code applies it. A typical sequence:

```
eligible → proposed → scored → de-duplicated → selected → exit chosen → traded (filled)
```

Read the code for the real order, inequalities, units and thresholds. Docs and memory are often out of date. Keep two counts apart throughout:
- **Opportunities:** the times a rule's condition was true.
- **Fills:** trades actually executed.

A rule can have many opportunities and few fills because of capacity, cooldowns or liquidity filters.

## 2. Measure attrition

Record, for each candidate, the last stage it passed and why it stopped. Then run:

```bash
python3 -I scripts/funnel.py < funnel.json
```

The output gives:
- the count at each stage and the conversion from the previous stage;
- the drop reasons per stage. Drops with no logged reason show up as `unrecorded`; treat those as a logging gap to fix.
- a trace for any ids you name in `track`.

Look for:
- **A cliff.** One stage removes almost everything. Check whether the threshold is in the right units and on the right sample.
- **An asymmetry.** Long candidates survive and shorts don't, or one horizon never passes. Check whether a gate is direction- or horizon-specific (a sign convention, a peer-relative filter, a fixed holding period used during scoring).
- **Ordering effects.** A rule that would do well with its best exit can be rejected earlier, at a stage that scores it with a default exit. A good exit cannot bring back an entry that a previous gate already rejected. Fix the gate, not the exit.

Trace at least one known-good example through every gate. If it disappears, you have found the stage to investigate.

## 3. Test the rule against simpler controls

A rule built from several conditions should beat its simpler versions on the **same opportunity set, period, costs and exit**. Typical arms:

| Arm | What it isolates |
|---|---|
| `rule` | the full discovered rule |
| `parent` | the rule without its last added condition |
| `single_condition` | only the anchor or strongest single condition |
| `unconditional` | every eligible opportunity, no filter |

```bash
python3 -I scripts/funnel.py < controls.json
```

For each arm the output gives the count, mean, total, and the difference in mean and total against the baseline, with Welch's t and degrees of freedom.

- **A higher mean on fewer trades can still mean less total profit.** Compare totals, not just means. Then check capacity (`trade-ledger-profile`).
- **Welch's t assumes independent trades.** For overlapping or same-time trades it overstates significance. Use clustered inference (`edge-attribution`) for the final claim.
- **Count each added condition as a trial** in the search family (`selection-bias-check`).

### Paired return series: is B's Sharpe ratio really higher than A's?

When the rule and its parent are both run as books on the **same dates**, compare their Sharpe ratios directly:

```bash
echo '{"sharpe_difference": {"a": [...rule...], "b": [...parent...], "nw_lag": 5}}' | python3 -I scripts/funnel.py
```

The test is the Ledoit & Wolf (2008) delta-method test with a Newey-West covariance. It accounts for the two series being correlated, which a naive comparison ignores, and for fat tails and serial correlation.

- Read `difference`, `z` and `p_value_two_sided`. Sharpe ratios are per period: multiply the difference by √(periods per year) to annualise it. z does not change.
- A large Sharpe gap with p > 0.05 is common on one year of daily data. Don't adopt the extra condition on the gap alone.
- This uses a simple Bartlett kernel. Ledoit & Wolf prefer a prewhitened kernel or a studentized bootstrap in small samples, so treat borderline p-values with care.

## 4. Name the falsifier before running

State what result would mean the added condition is useless, e.g. *"the rule's mean excess over its parent is below 2 bp, or its total is lower"*, and report it whether or not it happens.

## 5. Report

Report:
- the stage table with drop reasons;
- the traces of the named examples;
- the control table;
- one sentence: which stage limits discovery, and whether the extra condition earns its place.

Keep the original pipeline unchanged as a reference when testing a fix, and change one gate at a time.

## References

- B. L. Welch (1947), "The Generalization of 'Student's' Problem when Several Different Population Variances are Involved", *Biometrika* 34(1–2).
- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley (backtesting through a research process, not single runs).
- O. Ledoit, M. Wolf (2008), "Robust Performance Hypothesis Testing with the Sharpe Ratio", *Journal of Empirical Finance* 15(5).
