---
name: benchmark-admission
description: >-
  Decide whether a benchmark series (one metric of one flow on one browser) is
  trustworthy enough to raise regression alerts or block, and record the
  verdict: check the instrument measures the app, commit the rule before the
  runs, run A/A comparisons and recall at an injected size, classify the series
  as gateable, not gateable or not admittable on this setup. Also covers
  recalibrating a detector's floors or statistic. Use when adding a series to
  the post-merge performance detector, re-admitting a series after a timer or
  runner change, changing detection floors, or asked whether a benchmark
  metric is "gateable". Not for profiling one slowdown or for a one-off
  before/after comparison.
maturity: experimental
---

# Benchmark Admission

This skill checks that a benchmark series' output is signal before its alerts are trusted: the instrument times the app, unchanged code does not ping, and a regression of known size does. It records a verdict a reviewer can reproduce. The criteria follow the Benchmark Admission Gate ADR ([`MetaMask/decisions#314`](https://github.com/MetaMask/decisions/pull/314)).

Why each step exists, in statistical and engineering terms: installed `knowledge/benchmark-detection-tradeoffs.md`. What failed before, and will look reasonable again: installed `knowledge/benchmark-admission-failures.md`. Read the failures file before step 3.

## When To Use

- Adding a series (a new preset, flow step, browser or CPU throttle setting) to post-merge detection
- Re-admitting a series after its timer, harness, runner or build changed
- Changing a detector's floors, statistic or confirmation rule
- Answering "is this metric gateable?"

## Do Not Use When

- Profiling a single reported slowdown: use `extension-profiling`, `selector-antipattern-scan` or `effect-antipattern-scan`
- Comparing two branches once, with no alert to follow: a paired comparison is enough
- Writing a new benchmark flow, or reading one comparison's statistics: use `benchmark-design`, and get the flow recording values before admitting it

## Workflow

### 1. Name the series and the change under test

Write down the series (metric × flow × browser × throttle) and, for a re-admission, the commit that holds the change the batch exists to measure. Check that the build the runs measure and the harness they run both contain that commit:

```bash
git merge-base --is-ancestor <change-sha> <ref-the-runs-use> && echo exposed
```

A detector that measures CI builds of `main` while running its harness from a branch needs this check on both. If the change is build-side and not on `main`, build both sides from source and state that scope on every result.

### 2. Check the instrument measures the app

- The timer's clock runs in the browser (or the app, on mobile), not in the test driver, and start and end come from the same clock
- Start and end are points named before any run: a user action and a rendered screen
- Every fixed wait in the interval (mock delay, debounce, harness sleep) is listed with its source and subtracted from the median before δ_block is taken
- For a blocking-time metric, the observation window opens at the trigger, not after it returns
- The metric's resolution (smallest change it can report) is at most a quarter of δ_block

### 3. Smoke one run and run the known-answer check

Dispatch one run with a delay of known size placed inside the timed interval. Pass when every series is measured (no "not installed", "could not measure" or missing-timer lines) and the pooled shift lands within about 0.9 to 1.2 times the injected size. A delay outside the interval, on a request the step does not wait on, or on a response rendered in steps will not move the metric. Fix the lever before counting anything.

### 4. Commit the rule and the batch before the runs

Record, in the PR or the admission record, before the first counted run:

| Parameter | Default |
|---|---|
| Decision rule and its code commit | The detector's scoring code at a named commit |
| Runner budget | Job-minutes the series may use per commit, and for the admission batch |
| Floor or δ_block, in ms | δ_block = 10% of the A/A median less fixed waits, never under 33 ms. A detector floor is about 2 to 3 standard deviations of one batch's mean shift, from a calibration set of that series' own A/A runs |
| Validation A/A runs | At least 60 on distinct commits, separate from the calibration set: 0 pings in 60 bounds the false positive rate under 5% at 95% |
| Recall runs and sizes | 7 runs per size: 7 of 7 gives a one-sided 95% lower bound of 65.2%. The admission gate ADR's bar is 2 × δ_block, which on Chrome `load` is 192.74 ms against the detector's 13.5 ms floor, 14 times it. That size says nothing about the band between, which is what recall-first detection buys. Which size certifies a detector series is undecided, so run a second size near the floor and report both |
| Exclusion rule | A run that measured nothing is excluded from the counts and replaced on a different commit, and counted toward missingness. A miss is never excluded, but a batch whose shift shows the lever did not land is undecided (step 6) |

A series that misses recall may be admitted at a larger δ_block, committed before the new recall runs. Its A/A results carry over, since a larger δ_block can only remove pings.

A floor set and validated on the same runs is in-sample. The validation runs come after the floor is committed.

### 5. Run the A/A batch

Run head and base as the same code on distinct commits, after the rule's commit. Report pings over measured runs with the one-sided 95% upper bound (0 of n gives about 3/n). Report how many first-batch flags the confirmation batch removed, since that is what holds the rate down.

From the same runs, check the series' noise (the admission gate ADR's stage 3): missingness under 1% and not predicted by runner, position or time, since after merge an unmeasured commit is an unseen regression, and one peak in the values (a dip test).

### 6. Run recall at the committed size

Inject the committed delay into the head only, A/A otherwise, so the injection is the only difference. Count every measured run. Report detected over measured, the lower bound, and the pooled shift against the injected size: a shift outside step 3's 0.9 to 1.2 times band means the lever did not land where step 3 showed. That batch is undecided, not a miss: fix the lever as step 3 does (the delay's placement or size, so the measured shift matches the committed injected size), then rerun the batch and never score the first one. A series whose lever lands in no rerun is NOT ADMITTABLE HERE. A miss with the shift inside the band counts.

Recall here is for a constant added delay. A regression that changes variance or the tail is not covered by this check, so say so in the record.

A series one detection short of the recall bar at 7 runs (6 of 7, lower bound 47.9% against the required 65%) keeps that bar and gets more evidence instead of a lower verdict: 28 fresh recall runs at the same size, scored on their own and never pooled with the first 7, passing at 23 of 28 (lower bound 66.1%, the smallest count that clears 65%, where 22 of 28 gives 62.0%). A pooled count would be chosen after seeing the near miss, so only a fresh batch holds the 95% bound. This is not the recall-until-it-passes failure in `knowledge/benchmark-admission-failures.md`: it is one batch whose size and pass count are fixed before its first run. A series at 5 of 7 or fewer (lower bound 34.1% at 5) gets the rerun below before it is classed NOT GATEABLE at that size. On the extension's source-built critical-user-flow pairs (10 pairs per outcome), `bridgeUserActions.bridge_load_page` (24 of 28), `assetDetails.assetClickToPriceChart` (23 of 28) and `assetDetails.longTaskTotalDuration` (28 of 28) passed and `bridgeUserActions.bridge_search_token` (21 of 28) did not, in 56 runs ([Actions run 47122750541](https://github.com/MetaMask/metamask-extension/actions/runs/47122750541) to [Actions run 47137982722](https://github.com/MetaMask/metamask-extension/actions/runs/47137982722)).

Recall rises with the number of pairs (paired base and head jobs) per outcome, so a series that misses the bar is rerun once with more pairs before it is classed NOT GATEABLE on recall. Commit the pair count before the rerun, score that batch on its own as with the fresh batch above, and name the pair count in the verdict's scope. The rule's false positive bound holds at any pair count, but the A/A and no-op runs are repeated at the new pair count, since the series is admitted on the shape it ships with.

A wall-clock injected delay is a valid recall test under CPU throttling, with recall judged in the throttled run's own units. A throttled series takes its δ_block from its own throttled A/A runs (Recalibrating, item 4), recall is detecting an injected shift of 2 × that δ_block, and a busy-wait on [`performance.now()`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/test/e2e/benchmarks/utils/ab-pilot-builds.ts#L22-L29) adds that many wall-clock milliseconds to the throttled step, so no CPU-work hold is needed. Whether throttling enlarges a real CPU regression is a question about what the throttled run is for, not an admission criterion. On the extension, a 147 ms `inject_head_ms` delay under 2× CPU throttle made the detector flag Chrome `uiStartup` and `load` in 7 of 7 runs on both startup presets ([Actions run 46405689461](https://github.com/MetaMask/metamask-extension/actions/runs/46405689461) to [Actions run 46587837577](https://github.com/MetaMask/metamask-extension/actions/runs/46587837577), from [extension#48156 (ci(benchmarks): Run the Chrome benchmark presets daily on a 2× throttled CPU)](https://github.com/MetaMask/metamask-extension/pull/48156)). 147 ms was the unthrottled power-user size, not 2 × a throttled δ_block, so this shows the delay is detected under throttle and not that a throttled series meets the bar.

### 7. Classify and record

| This skill's verdict | What it means | The admission gate ADR's verdict |
|---|---|---|
| GATEABLE | The timer measures the app, and A/A noise, A/A pings and recall all pass | GATE |
| NOT GATEABLE | A criterion was measured and failed | REPORT-ONLY or REJECT, by which check failed |
| NOT ADMITTABLE HERE | Recall cannot be shown on this setup: no lever lands in the interval | REPORT-ONLY until a lever exists |

A detector series that passes is allowed to alert. It does not block a merge, and a pass under the detector's floor rule is not a pass under the admission gate ADR's blocking rule.

Each verdict names its scope: runner, pair count, build source (CI build or source-built), throttle setting, harness commit. The record holds the run ids, the scoring commit, and the per-job artifacts downloaded before CI retention deletes them, so every figure can be recomputed. The goal is to identify which series are gateable, not to make every series gateable.

Admission can be lost. A series whose false pings on A/A canary runs climb past its budget, or whose alerts stop matching real regressions when replayed against history (the admission gate ADR's stage 5), goes back to step 2.

## Recalibrating a detector

Changing a floor, the statistic or the confirmation rule invalidates the old calibration.

1. Re-score the stored A/A and recall runs with the new code at a named commit
2. Agreement with the old rule on those runs is not validation when the two rules coincide on the calibration runner. Add a case where they must differ (for example, a runner twice as slow) and confirm the new rule decides it correctly
3. Set each series' floor from its own A/A runs, in measured ms. A floor from fewer than about 60 runs is provisional, and its record says so
4. A throttled series takes floors from throttled A/A runs, never a scaled unthrottled floor
5. Never a percentage floor on short steps, alone or inside `max(...)`

## Troubleshooting

**Every run errors before measuring.** The harness is likely older than the builds it measures and misses a mock for a newer endpoint. Merge the default branch into the harness branch and rerun the smoke.

**A/A passes but recall is 0 of n.** Check where the injection lands before reading it as a recall failure. A startup busy-wait does not move a click-to-screen step.

**Recall passes with a shift twice the injected size.** The injection landed twice, or the metric sums several steps that each received it. Count only the series the run targets.

**Calibration summary is green.** Check it read a nonzero number of canaries.
