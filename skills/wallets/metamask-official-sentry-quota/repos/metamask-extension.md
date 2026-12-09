---
repo: metamask-extension
parent: sentry-quota
---

## File Paths

| Path | Role |
|---|---|
| `shared/lib/trace.ts` | `TraceName` / `TraceOperation` enums = the custom-span registry; `trace({ name, op, data }, cb)` API |
| `shared/lib/wrapper-sampling.ts` | `shouldSampleWrappers(traceId)` — the Tier-2 deterministic sub-sample gate |
| `shared/lib/messenger-tracing.ts` | `wrapMessengerWithTracing` + `isReadOnlyAction` read-only denylist (~90% volume cut before sampling) |
| `app/scripts/lib/createMetaRPCHandler.ts` | `rpc.handler` span — its own root at the trace rate when the UI sends no trace context, a transaction continuing the UI span's trace (kept at 1) when that span is sampled, and no span when it is unsampled, and `shouldSampleWrappers` does not gate it |
| `app/scripts/lib/setupSentry.ts` | global `tracesSampleRate` fallback (`0.005` = 0.5%); `browserTracingIntegration()` options, with `enableLongAnimationFrame: true`; and `shouldCreateSpanForRequest`, which drops `http.client` spans for `sentry.io`, `segment.io`, `chainid.network`, `acl.execution.metamask.io`, extension-local snap, locale and hashed-bundle reads, and backend requests claimed by a running root (`isClaimedRequest`). Any other request under an active span is a span |
| `app/scripts/lib/sentry-traces-sampler.ts` | `tracesSampler`: per-name rates (`DEFAULT_TRANSACTION_SAMPLE_RATES`) and the remote-rate ceiling. It takes precedence over `tracesSampleRate` |

Core controller instrumentation lives in the **`MetaMask/core`** monorepo: per-package `TraceName` in `packages/<pkg>/src/**/{constants/traces,utils/trace}.ts` (e.g. `bridge-controller/src/constants/traces.ts`). Controllers don't import Sentry — they call an injected `trace` callback (`traceAsControllerCallback` in the extension).

## Commands

```bash
EXT=<metamask-extension checkout>
CORE=<core monorepo checkout>

# Span registries (the inventory)
rg -n 'enum TraceName' "$EXT/shared/lib/trace.ts"
rg -n -g '**/{traces,trace}.ts' 'enum TraceName' "$CORE/packages"

# Locate a culprit's emit site
rg -n '<SpanName>|TraceName.<SpanName>' "$EXT" "$CORE/packages"

# All span creation sites — then read each enclosing scope for loop/poller (fan-out)
rg -n 'trace\(' "$EXT/app" "$EXT/shared" "$CORE/packages/<pkg>/src"

# Gate present before the span? (absence = always-on)
rg -n 'shouldSample|tracesSampleRate|hashBucket|Math.random' <call-site-file>

# Kill-switch present?
rg -n 'SENTRY_[A-Z_]*DISABLED' "$EXT" "$CORE/packages/<pkg>/src"

# PR review — added requests, which become automatic http.client spans under an active span
gh pr diff <n> --repo MetaMask/metamask-extension \
  | rg '^\+' | rg 'fetch\(|fetchWithCache|XMLHttpRequest|setInterval|startPolling|setIntervalLength'

# PR review — added instrumentation lines only
gh pr diff <n> --repo MetaMask/metamask-extension \
  | rg '^\+' | rg 'TraceName|trace\(|shouldSampleWrappers|SENTRY_.*DISABLED|op:'
```

## Architectural Notes

- **Gate location differs by repo.** Extension spans go through `trace()` — gate at the call site or in the wrapper. Core controller spans go through the injected callback — gate in the package's trace util or the callback so every consumer (extension, mobile) inherits the cap.
- **`Background RPC:` / `Messenger Call:`** (template-literal names on `TraceRequest.name`) are the wrapper spans from [PR #39891](https://github.com/MetaMask/metamask-extension/pull/39891) (distributed tracing for messenger and background RPC calls). `Messenger Call:` spans keep the Tier-2 `shouldSampleWrappers` gate, `Background RPC:` spans root at the trace rate or continue a sampled UI trace, and the build-time `SENTRY_DISTRIBUTED_TRACING_DISABLED` flag turns both off.
- **Tier-0 fix path is a core PR + a patch on the extension release branch.** Controller instrumentation originates in `MetaMask/core`; the release branch is where the cherry-pick lands. The sev-1 blocker goes on the in-flight release milestone — e.g. [issue #43211](https://github.com/MetaMask/metamask-extension/issues/43211) ("Assets Controller Sentry Instrumentation exceeding quota").
- **Which control the per-name rate is.** `sentry-traces-sampler.ts` resolves a rate in this order: the remote `sentry.transactionSampleRates` map, then `DEFAULT_TRANSACTION_SAMPLE_RATES`, then the parent's decision, then the default — and the remote `sentry.tracesSampleRate`, which doubles as the ceiling, caps every per-name rate and the default but not an inherited parent decision, so a sampled trace stays whole. A per-name entry pins its rate regardless of the parent, so a throttled name cannot ride in on a sampled parent. `AssetsDataSourceTiming` and `AssetsUpdatePipeline` are seeded at `0` and are the worked example.
- **What the remote map does not reach.** `sentry-remote-rates.ts` reads the flag from persisted `RemoteFeatureFlagController` state (merged with `_flags.remoteFeatureFlags.sentry` manifest overrides) **once at Sentry init**, so a published rate takes effect at the next init, not mid-session — and only in a build that ships this module. Adding a *name* inside `transactionSampleRates` is a value change; adding a new top-level rate key needs the LaunchDarkly `variationJsonSchema` updated first, since it is written with `additionalProperties: false`.
- **Which spans the sampler sees.** `trace()` sets `forceTransaction` only when the request sets `allowActiveSpanFallback`, declares no `parentContext`, and a span is active, while a call whose `parentContext` resolves to a local span stays a child span and no `tracesSampler` call is made for it. Those are the spans for which the call-site gate is the only control. On `main` a span declaring no parent grafts onto the active span only with `allowActiveSpanFallback`, and otherwise it starts a new trace when the scope still holds the background pageload's or the UI route's trace id, and elsewhere is a parentless transaction on the scope's trace id, inheriting a continued trace's decision or drawing at its own rate. `shouldSampleWrappers` also reads a remote rate (`sentry.wrapperSampleRate`), so the gate is tunable without a release as well; what it buys over a per-name rate is per-trace coherence and never building the span.
- **Spotting the culprit first:** `sentry-mcp-queries` → Volume Estimation (`span.op` aggregate `count()`) ranks span contributors by span count; this skill takes over once you have the offending span name. A span-count ranking is not a ranking by billed volume: retention differs per name, so no single factor rescales it, and on a plan metered in transactions it can invert.

## Requests Already Recorded as `http.client` Spans

A PR adding a timing span around a request is reviewed against what the request already records. The procedure is in `knowledge/auto-instrumentation.md` and the query that runs it is `sentry-mcp-queries` → Checking Whether an Endpoint Already Has Timings. The extension supplies a measured instance of each answer, one where the spans that exist are enough and one where they are not.

The carousel's Contentful `entries` request and `POST /api/v4/notifications` were both already recorded before [MetaMask/metamask-extension#46240](https://github.com/MetaMask/metamask-extension/pull/46240) (trace notification list time to content) proposed adding custom time-to-content spans that wait on them.

Figures are `environment:production`, project `metamask` (273505), window 2026-08-19 to 2026-09-17, grouped by `transaction`. Counts move with the window, so re-run before citing them.

Reproduce these through the events API with an absolute window, and check `meta.dataScanned` is `full`. A Sentry Explore URL takes a relative `statsPeriod` and would return a different window from the figures here.

### `promotionalBanner`: already under the transaction a new span would measure

```
span.op:http.client span.description:*promotionalBanner*
```

This is the Contentful `entries` request the carousel issues from the UI process ([`fetchCarouselSlidesFromContentful.ts` L132-L136](https://github.com/MetaMask/metamask-extension/blob/7d02d2d041b0d7817c577b2dd893dc7db42060a3/ui/hooks/useCarouselManagement/fetchCarouselSlidesFromContentful.ts#L132-L136)). 26,251,098 spans over 6 transactions. Four of the six are page transactions and hold all but 13,694 of the total.

| transaction | spans | p50 |
|---|---|---|
| `/sidepanel.html` | 21,882,917 | 60.7 ms |
| `/popup.html` | 2,918,216 | 77.2 ms |
| `/home.html` | 1,422,554 | 57.5 ms |
| `/notification.html` | 13,717 | 51.8 ms |

The other two are `UI Startup` at 12,554 and `Bridge Balances Updated` at 1,140.

The request runs in the UI process, so its span is already a child of the page transaction a time-to-content span would be measuring. The per-page duration is readable today, by page, from the table above. A new name over that interval adds a label rather than a measurement, and the reviewer's question to the author is what it measures that the `p50` column does not, such as time after the response in Redux propagation or render.

### `POST /api/v4/notifications`: recorded, but under whichever trace was active

```
span.op:http.client span.description:*notification*
```

The figures below are the rows for `POST https://notification.api.cx.metamask.io/api/v4/notifications`. The filter above is broader than that endpoint and returns more. 1,020,538 spans over 16 transactions.

| transaction | spans |
|---|---|
| `Provider Create Accounts (v2 - batched)` | 197,600 |
| `/service-worker.js` | 192,207 |
| `BackendWebSocketService Connection` | 186,468 |
| `Background RPC: fetchAndUpdateMetamaskNotifications` | 26,113 |

The UI thunk hands the work across the RPC boundary ([`actions.ts` L7170-L7172](https://github.com/MetaMask/metamask-extension/blob/7d02d2d041b0d7817c577b2dd893dc7db42060a3/ui/store/actions.ts#L7170-L7172)), so the request is issued in the background, where it is recorded only if some span happens to be active at that moment (the parent condition, `knowledge/auto-instrumentation.md`). The transaction named for the operation holds 26,113 of the 1,020,538, about 2.6%, and the three largest parents have nothing to do with the notification list.

For what a dedicated span could add beyond these, the other half of the answer is `sentry-spans` → Debounced Background State Update, which records the lag between a background response and the store update.

So the spans exist, and on `main` the RPC runs under its own `Background RPC:` span whenever its trace is kept, so the request is recorded under that operation except when concurrent background work holds the shared scope. Whether that earns a dedicated name here is a separate call from the banner case's. Review the two on their own merits rather than on the count they share.
