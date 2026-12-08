---
repo: metamask-mobile
parent: benchmark-admission
---

# MetaMask Mobile

## The detectors

Four checks raise performance alerts on mobile, and none compares paired builds of two commits:

| Check | What it compares | Where |
|---|---|---|
| Performance E2E quality gates | Each timer, and the scenario total, of one run against a fixed per-platform threshold plus 15% (`THRESHOLD_MARGIN_PERCENT`). A timer over it fails the test, and the failure is not retried | `tests/framework/quality-gates/`, `tests/performance/README.md` |
| Hermes CPU-profile regression | A scenario's total sampled JS work on scheduled `main` runs against the average of up to 6 previous clean scheduled runs (~36 hours). Two consecutive runs over 1.5 times that average (`REGRESSION_RATIO`) open or update a Jira bug for the owning team | `.github/scripts/qa-automation/performance-tests/scheduled-hermes-exceptions.mjs`, `profiling-regression-issues.mjs` |
| Swaps CPU profile report | Each swap scenario's median over the previous UTC week against the previous three weeks, flagged at more than 20% above (`FLAG_ABOVE`), weekly to Slack | `.github/scripts/swaps/cpu-profile-report/`, `.github/workflows/swaps-cpu-profile-report.yml` |
| Swaps performance budgets | Production p90 of Sentry spans over 14 days against a guardrail in ms, daily, with no verdict under 400 samples (`MIN_SAMPLES`). It covers Extension spans too | `.github/scripts/swaps/performance-budgets/`, `.github/workflows/swaps-performance-budgets.yml` |

On a PR run, the app-profiling diff also comments on the PR, highlighting anything more than 15% over the last green `main` baseline (`RELATIVE_WARN_THRESHOLD` in `diff-app-profiling.mjs`). Reassure render tests (`*.perf-test.tsx`, `docs/readme/reassure.md`) compare against a local baseline and do not run in CI.

## Dispatching performance runs

- `run-performance-e2e-manual.yml` is the only workflow that dispatches the performance E2E suite. It runs against the ref it is dispatched from, with `build_variant` (`e2e`, `exp`, `rc`, `dev`) and `performance_tags` to narrow the suite. The same workflow runs the `e2e` build of `main` every 6 hours, Monday to Saturday (`cron: '0 */6 * * 1-6'`).
- On a PR the suite runs only with the `run-performance-tests` label or an area label such as `run-performance-perps-tests`. It never runs on push.
- CI runs Android only, on one Google Pixel 8 Pro (Android 14) on TestMu HyperExecute (`tests/performance/device-matrix.json`, the `testmu-android*` projects in `tests/playwright.testmu.config.ts`). iOS has no CI runs.
- The inputs `testmu_app_url_android_onboarding` and `testmu_app_url_android_imported_wallet` take the uploaded app's `lt://` URL and skip the build. Without them, each dispatch can measure a different build.
- No workflow input injects a delay.

## Exposure: which build a dispatch measures

For the `e2e` variant, a branch whose `git diff origin/main` touches only `tests/`, `docs/`, `.github/` or Markdown reuses the newest `main` APKs at most 2 days old, and otherwise builds fresh (`reuse_main_builds` in `run-performance-e2e-manual.yml`, `max-age-days` in `build-android-upload-to-testmu.yml`). PR runs follow the same rule. So:

- The diff is against `main`'s tip, not the merge base. A branch behind `main` shows `main`'s app changes in that diff, counts as app-affecting, and repacks its own JS.
- A harness-only branch that is current with `main` measures the newest `main` build, not the branch. Two A/A dispatches can measure two different builds unless the build is pinned.
- The candidate step of `build-android-upload-to-testmu.yml` prints the donor build's `source-sha` and `run-id`.

## Timers

- The harness timers (`TimerHelper`, `TimerStore`) take `Date.now()` in the Playwright process, so each interval includes Appium round trips to the cloud device.
- The in-app time-to-content (TTC) timers take start and end from the app, which exposes the duration to Appium as an accessibility label `ttc:<screen_id>:<durationMs>:<generation>`, read by `tests/performance/utils/readScreenTtc.ts` ([expose in-app onboarding TTC to Appium](https://github.com/MetaMask/metamask-mobile/pull/36111), MetaMask/metamask-mobile#36111). Their start is screen mount, not the user action.
- The TTC timers cover onboarding screens only and are left out of scenario totals. They default to a 15,000 ms placeholder threshold on both platforms (`ONBOARDING_APP_TTC_THRESHOLD`, "Generous until TestMu TTC baselines exist"). `onboarding_landing` overrides Android to 1,200 ms in `cold-start-to-onboarding.spec.ts`, against a recorded Pixel 8 Pro maximum of 384 ms, so with the 15% margin that gate fires only once the step slows by about 1 s.

## Records

- Per-device test results (`testmu-he-*-test-results-*`) are kept 7 days and Hermes CPU profiles (`testmu-he-hermes-cpuprofiles-*`) 14 days, set by `retention-days` in `.github/workflows/performance-test-runner.yml`. Aggregated reports are kept 30 days (`run-performance-e2e.yml`).
- The Hermes baseline drops runs outside the median divided or multiplied by 1.5 (`SPIKE_BAND_RATIO`) and needs at least 4 clean runs per scenario (`MIN_BASELINE_RUNS`). Scheduled runs skip Sunday, so 6 previous runs can span about 60 hours on a Monday.
