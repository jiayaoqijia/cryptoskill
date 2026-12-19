---
name: keel-overfit-check
description: "Probe whether a backtest result holds outside the window it was fitted on: re-run the strategy on disjoint windows and regimes, optionally perturb the sensitive parameters, compare the runs once, and report what held and what moved against the person's own bar, with no grade. Use when the user asks \"is this real?\", \"is this overfit?\", \"out-of-sample\", \"walk-forward\", or asks for a robustness check; the check is most informative on an unusually strong in-sample result (Sharpe above 3.0, return above 500%). Not a substitute for the first backtest (backtest-and-analyze)."
license: "MIT"
compatibility: "Needs Keel's MCP server (https://mcp.usekeel.io/mcp, sign-in in the browser) or the keel-trade CLI (pipx install keel-trade)."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io/agents"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Step 1 — Confirm the baseline

The `strategy_id`, the baseline `run_id` (or run one on the default window),
and its window. State the baseline Sharpe / return / max DD before probing.

## Step 2 — The out-of-sample windows

The probe takes several runs — one backtest of the plan's backtest allowance
each, plus wall-clock time. Before starting, say how many runs it needs and
which windows. Windows the user named are used as given. Otherwise the
default split is relative to the baseline window:

- W1 in-sample — its first half;
- W2 out-of-sample — its second half;
- W3 held-out tail — the most recent 3 months;
- W4 / W5 regimes — one high-vol stretch, one low-vol / chop stretch.

Every window must cover the strategy's warm-up. For each window:
`keel_backtest_run(strategy_id=<id>, start_date=<start>, end_date=<end>)`; if still active,
`keel_backtest_watch(backtest_id=<run_id>)`. When all are terminal,
`keel_backtest_compare` once with every window's id — the table is the
comparison view.

## Step 3 — Parameter perturbation (depth: four more runs per parameter)

Pick the 1–2 parameters that matter (a lookback, a threshold, a leverage
cap — not a seed). Perturb ±20% and ±50% — four runs per parameter, stated
before starting — and compare once. A Sharpe that collapses under ±20% points
to a fitted parameter rather than an edge.

## Step 4 — Read stability

- Sharpe spread across windows: max − min, and how many windows are
  negative. A real edge tends to degrade smoothly; a wide spread with a
  negative window is the shape a fit to one period leaves.
- Sign of returns: how many disjoint windows lost money.
- Parameter sensitivity: the Sharpe at ±20% and ±50% beside the base.

## Step 5 — The read

Keel measures and the person sets the bar: each number is read against the
bar they stated (for example "a Sharpe above 1 in every window"), and without
one the numbers stand alone. No grade is given. One sentence names what held
and what moved (for example "Sharpe 1.4 to 2.1 across four windows, none
negative; ±20% on the lookback keeps it above 1.2"), then the windows and
perturbations behind it.

# Decision points

- Disjoint is not cherry-picked: never place the OOS window on a known good
  period.
- An average across windows hides a −3.0 window; read every row.
- A stable read is necessary, not sufficient — it describes historical
  windows only.
- A fragile result is answered with robustness, not with less exposure: a
  trend filter, sizing, or a regime gate, rather than removing exposure to
  dodge one bad window — that is curve-fitting.

# Output shape

1. The read: what held and what moved, in one sentence.
2. The comparison `view` (all windows) — explained, not repeated, where the
   host draws it.
3. The perturbation comparison, if run.
4. Two bullets of interpretation.
5. What the numbers leave open: more out-of-sample windows, an iteration on
   the parameter that moved, or a different idea; the choice is the person's.

# When NOT to use

- First-pass backtest → `backtest-and-analyze`; a strategy one run shows is
  broken gains nothing from five more.
- Authoring or editing → the creation or fork skills.

# Test prompts

1. "Is this 3.5 Sharpe real, or am I overfitting?"
2. "Run an out-of-sample check on str_K9p2Lz."
3. "Walk-forward this strategy across the last year."

# References

Reference topics this workflow cites (keel_help topics):

- Step 2 — `platform_operations` — the backtest window rule: warm-up and the data floor for each probe window
- Step 3 — `trading_domain` — complexity ladder (>25 free parameters is overfitting), which parameters are the sensitive ones
- Step 4 — `reasoning_principles` — each transform once; signal diversity over parameter variants when reading a fragile result
