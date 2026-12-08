---
repo: metamask-extension
parent: benchmark-admission
---

# MetaMask Extension

## The detector

The main-commit performance detector runs after each `Main` workflow on `main`: `.github/workflows/main-detector.yml`, scoring in `.github/scripts/main-detector/`, and its README there, which documents floors, the ping rule and triage. Where the README and `score.mts` disagree, the code decides: `classify` decides a job's score on the shift in ms, not on a ratio of means. It compares each commit's build with its nearest earlier first-parent build in paired jobs and posts to Slack. It never blocks a merge.

The presets it scores are fixed in `main-detector-measure.yml`; read that file for the current set.

## Dispatching admission runs

```bash
# A/A: head and base are one build, so any ping is a false positive
gh workflow run main-detector.yml --repo MetaMask/metamask-extension \
  -f head_sha=<40-char main sha> -f mode=aa -f post_slack=false

# Recall: the same, with a busy-wait added to the head build only
gh workflow run main-detector.yml --repo MetaMask/metamask-extension \
  -f head_sha=<40-char main sha> -f mode=aa -f inject_head_ms=<2 x δ_block> -f post_slack=false
```

- `inject_head_ms` busy-waits once at the top of the last script `home.html` loads. It moves `uiStartup` and `load` by the injected amount on Chrome (pooled 1.03 to 1.06 times, at 193 ms) and does not reach any click-to-screen step. A step series needs a delay inside its own interval.
- The concurrency group is keyed by `head_sha`: runs on distinct commits run in parallel, runs on one commit queue. Dispatch in waves of 5 to 15, since the cost is shared org concurrency on hosted runners.
- A head without a CI build stops at plan with "no-build". Replace it on another commit.
- Cost per run: about 83 job-minutes for one batch, about 167 with the confirmation batch. 60 A/A plus 7 recall runs is roughly 90 to 100 runner-hours.

## Harness and build come from different places

- The detector measures `Main`'s CI build of each commit and runs the harness from the workflow's branch. Dispatching from a copy branch behind `main` fails on newer builds whose network calls the old harness does not mock: the console error fails each session and the job ends "Retry limit reached". Merge `main` into the copy first.
- A change that needs a build-side edit cannot be measured from a copy branch. In-page step timers need `MutationObserver` added to the test build's LavaMoat scuttling exceptions (`development/webpack/utils/plugins/LavamoatPlugin/index.ts`), which `main` may lack. Where it does, those timers can only be measured on pairs built from source with that line applied.

## Timers

- Step series admitted from in-page timers use the bare step id (`bridge_load_page`). The `<step>Legacy` keys are the harness timers and include WebDriver round trips.
- The breakdown metrics (`loadScripts`, `setupStore`, `firstReactRender`, `longTaskTotalDuration`) have no floor and never ping.
- Firefox hides work in early scripts: a 40 ms injection moved Firefox `uiStartup` by 2 ms in one run, and fully at 193 ms. Admit Firefox series on their own runs.

## Records

- Per-job artifacts are kept 7 days by `retention-days: 7` in `main-detector-measure.yml`, a workflow setting rather than a GitHub limit. They are named for the preset that produced them (`detector-b1-*` and `detector-b2-*` on the startup presets, `throttled-b1-*` and `throttled-power-user-b1-*` on the throttled ones), so a sweep for one prefix misses the rest. `detector-result` is kept 30 days. Download raw artifacts into the admission record before they expire.
- Score with the scoring code at a named commit, and re-score stored runs when that code changes.

## Measured reference points

| Series and setup | A/A | Recall | Source |
|---|---|---|---|
| Standard home startup, unthrottled | 0 of 100, upper bound 2.95%, in-sample (the floors were set from these runs) | All four series pinged in every usable run at 193 ms (2 × δ_block on Chrome `load`). Chrome `load` 7 of 7, lower bound 65.2% | A/A: [Actions run 44809611737](https://github.com/MetaMask/metamask-extension/actions/runs/44809611737) onward. Recall: [Actions run 45390915533](https://github.com/MetaMask/metamask-extension/actions/runs/45390915533) to [Actions run 45390952603](https://github.com/MetaMask/metamask-extension/actions/runs/45390952603) and [Actions run 45395532027](https://github.com/MetaMask/metamask-extension/actions/runs/45395532027) |
| No-op pairs, unthrottled | 0 of 30 separately built pairs whose builds hold identical files | not applicable | `mode=noop` runs, on a later tree and a later scorer than the row above, so the two are not one basis |
| Power-user home startup, unthrottled | 0 of 68 | 7 of 7 at 147 ms, shift 131 to 154 ms | Recall: [Actions run 45955787686](https://github.com/MetaMask/metamask-extension/actions/runs/45955787686) to [Actions run 45955833599](https://github.com/MetaMask/metamask-extension/actions/runs/45955833599) |
| Both startup presets, 2× CPU throttle | 0 of 7 | 7 of 7 at 147 ms, shift 120 to 159 ms | [extension#48156 (ci(benchmarks): Run the Chrome benchmark presets daily on a 2× throttled CPU)](https://github.com/MetaMask/metamask-extension/pull/48156). Recall: [Actions run 46405689461](https://github.com/MetaMask/metamask-extension/actions/runs/46405689461) to [Actions run 46587837577](https://github.com/MetaMask/metamask-extension/actions/runs/46587837577) |
