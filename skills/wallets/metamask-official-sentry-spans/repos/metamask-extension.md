---
repo: metamask-extension
parent: sentry-spans
---

## Key Files

| Content | Path |
|---------|------|
| Sentry trace wrapper | `shared/lib/trace.ts` |
| Trace name enum | `shared/lib/trace.ts` → `TraceName` |
| Traces buffered until the user opts in to analytics (AnalyticsController `optedIn`) | `app/scripts/services/sentry/sentry-tracing-service.ts` → `SentryTracingService.bufferedTrace()` |
| Sentry setup + sample rate | `app/scripts/lib/setupSentry.ts` → `getTracesSampleRate()` |
| Sentry `user.id` (set to the AnalyticsController `analyticsId`) | `app/scripts/lib/sentry-metametrics.ts` → `metaMetricsIntegration()` |

## Cross-Process Context (UI → Background)

The extension has two Sentry hubs, one in the UI process and one in the background service worker. A trace starting in UI and continuing in background needs its context carried over the RPC boundary. When a UI span is active at the call, `submitRequestToBackground` appends a `_trace` argument holding that span's W3C `traceparent` and, for a messenger call, the action name ([`background-connection.ts`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/ui/store/background-connection.ts#L83-L117)). `createMetaRPCHandler` strips the argument with `extractTraceMetadata` and takes one of three paths ([`createMetaRPCHandler.ts`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/app/scripts/lib/createMetaRPCHandler.ts#L46-L96)):

| UI context at the call | Background handler |
|---|---|
| `traceparent` with the sampled flag set | runs under an `rpc.handler` child span of the UI span |
| `traceparent` with the sampled flag clear | runs through `continueTraceContext`, which carries the unsampled decision, with no span |
| no `traceparent` | roots its own `rpc.handler` trace, or records no wrapper span when `SENTRY_DISTRIBUTED_TRACING_DISABLED` is set |

The child joins whichever UI span was active at the call, which is not necessarily the span that caused it. A call made with no active UI span lands in a separate background trace, and [`withoutTraceContext`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L901-L913) runs a callback with no active span to get that on purpose.

The sampled flag travels in the `traceparent`, so `tracesSampler` keeps the background span at rate 1 for a sampled parent and 0 for an unsampled one, unless a per-name override applies first ([`getTransactionSampleRate`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/app/scripts/lib/sentry-traces-sampler.ts#L115-L145)).

The UI and background timestamps do not share a clock. In 17 of 96 measured traces they disagreed by up to 67 minutes, so a duration computed across the boundary is not reliable.

## Span Tags, Data and Measurements

`trace()` routes `tags` by the type of each value, and the field name does not show the split. Non-numeric values reach `scope.setTag` in [`initScope`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L1374-L1382). Numeric values never become tags: [`initSpan`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L1391-L1399) passes them to `sentrySetMeasurement(key, value, 'none')` so they can be queried numerically, which also means a numeric tag will not match a tag filter.

`trace()` takes `data` as well, and it becomes the span's `attributes` at creation in [`startSpan`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L1278-L1285).

`endTrace()` takes its own `data` and applies it with `span.setAttribute` immediately before ending the span, at [trace.ts L835-L840](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L835-L840).

`scope.setTag` is called in one place in the file and `initScope` runs only from `startSpan`, so no path adds a tag after start. A value that must be a tag has to be known when `trace()` is called.

## `endTrace()` No-Ops

The pending trace is keyed `<name>:<id>`, with `id` defaulting to `'default'` ([trace.ts L222](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L222), [L1352-L1361](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L1352-L1361)). [`endTrace`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L824-L833) looks that key up in `tracesByKey`, and on a miss it logs `No pending trace found` and returns without ending anything. A mismatched `id` between `trace()` and `endTrace()` produces no span and no error, so nothing reaches Sentry and the case is indistinguishable there from a span that was never started.

[`startTrace`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L1064-L1102) logs a key-collision warning and sets `trace.key_collision` on the new span when the key is already in `tracesByKey`, then writes `tracesByKey` regardless, so a second `trace()` under the same name and `id` still overwrites the first entry. The first span becomes unreachable by `endTrace` and never ends. Concurrent traces sharing a name need distinct `id` values.

The `data` block in `endTrace` is additionally guarded on `pendingTrace.span`, which is `null` when `globalThis.sentry` is absent ([trace.ts L1449-L1460](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L1449-L1460)). That is the Sentry-not-loaded case, not the sampled-out case.

## Spans Lost to Refused `keepalive` Fetches

A span that was sampled, ended and sent can still never reach Sentry, because Chrome refused the `fetch` carrying it. Like an `endTrace()` no-op, the span is then indistinguishable in Sentry from one that was never started.

Chrome fails a `fetch` with `keepalive: true` when its body plus the bodies of the fetch group's still-in-flight `keepalive` requests exceeds 64 KiB ([Fetch spec](https://github.com/whatwg/fetch/blob/d6b1dec85d149401525a3b0f16fe1022a8733218/fetch.bs#L6191-L6212), [Chrome 137 check](https://chromium.googlesource.com/chromium/src/+/e0ac9d12dff5f2d33c935958b06bf1ded7f1c08c/third_party/blink/renderer/platform/loader/fetch/resource_fetcher.cc#2670)). A request stays counted until its body finishes: Chrome subtracts its bytes in [`HandleLoaderFinish`](https://chromium.googlesource.com/chromium/src/+/e0ac9d12dff5f2d33c935958b06bf1ded7f1c08c/third_party/blink/renderer/platform/loader/fetch/resource_fetcher.cc#2493) and [`HandleLoaderError`](https://chromium.googlesource.com/chromium/src/+/e0ac9d12dff5f2d33c935958b06bf1ded7f1c08c/third_party/blink/renderer/platform/loader/fetch/resource_fetcher.cc#2567).

`@sentry/browser` 10.53.0 sets `keepalive` while its own pending count is at most 60,000 bytes and under 15 requests, and subtracts a request's bytes in the `finally` after `await nativeFetch(...)`, which settles at the response headers ([`fetch.ts`](https://github.com/getsentry/sentry-javascript/blob/05489b83e7920fc4ce47a530054c5558c1704a45/packages/browser/src/transports/fetch.ts#L40-L61)). It stops counting before Chrome does, so under volume it sets `keepalive` on a request Chrome refuses. The refused `fetch` rejects with `TypeError: Failed to fetch`, and the transport [records a `network_error` dropped-event outcome and rethrows](https://github.com/getsentry/sentry-javascript/blob/05489b83e7920fc4ce47a530054c5558c1704a45/packages/core/src/transports/base.ts#L98-L102) with no retry, so the spans in that envelope are gone.

Span streaming (`traceLifecycle: 'stream'`) sends many small envelopes, so almost every request qualifies for `keepalive`: 514 of 541 requests in the measured runs, against 145 of 752 on `main`. In the service worker, 12 runs with `keepalive` on lost 21 request-named spans, all on refused fetches, and 6 runs with it forced off lost none ([evidence record](https://majorlift-artifacts-share.s3.us-west-1.amazonaws.com/public/metamask/pr-48082/ev48082-20261203/README.md), Chrome 137.0.7151.119, `@sentry/*` 10.53.0).

On `main` the extension's [`makeTransport`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/app/scripts/lib/sentry-make-transport.ts#L10-L22) passes the SDK options through with no `keepalive` override, so the service worker takes the SDK default: the SDK spreads `options.fetchOptions` after its own `keepalive` value, so an override would win ([`fetch.ts` L40-L41](https://github.com/getsentry/sentry-javascript/blob/05489b83e7920fc4ce47a530054c5558c1704a45/packages/browser/src/transports/fetch.ts#L40-L41)). The measurements above are at `@sentry/*` 10.53.0, and `main` pins `@sentry/browser` 10.38.0 ([`package.json`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/package.json#L532-L534)), whose guard has the same 60,000-byte and 15-request thresholds ([`fetch.ts` L40-L41](https://github.com/getsentry/sentry-javascript/blob/ed7956a01f3f6962d3e76ebf91dc3683027e71d8/packages/browser/src/transports/fetch.ts#L40-L41)). [MetaMask/metamask-extension#48082 (Bump `@sentry/*` from 10.38.0 to 10.53.0)](https://github.com/MetaMask/metamask-extension/pull/48082) was open when checked and carries a service-worker `keepalive: false` in `makeTransport`. Not measured: how many requests the service worker loses without `keepalive` when Chrome stops it mid-request, and whether a page reaches the quota.

## Debounced Background State Update

`sendUpdate` is a debounced wrapper, `MILLISECOND * 200` with `{ maxWait: SECOND }`, assigned in the controller constructor at [metamask-controller.js L456-L460](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/app/scripts/metamask-controller.js#L456-L460). The underlying [`privateSendUpdate`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/app/scripts/metamask-controller.js#L4872-L4874) is what emits `update` with `this.getState()`.

A UI loading flag flips when the RPC response arrives, but the data reaches the Redux store only on that debounced update. A span ending on a loading flag therefore excludes up to 1 s plus render (200 ms after the last state change, capped by `maxWait`), and measures time to response under a time to content name.

## Sentry Sample Rate

```bash
grep -n "tracesSampleRate" app/scripts/lib/setupSentry.ts
# The fallback rate. tracesSampler (app/scripts/lib/sentry-traces-sampler.ts) takes precedence over it
```

## Sentry Traces Explorer Query (Volume Estimation)

```
Environment: production | Time range: 30 days | Mode: aggregate
Query: span.op:http.client span.description:*{endpoint}*
Group by: span.description, transaction
Sort: -count(span.duration)
```

The sample population is users whose AnalyticsController state has `optedIn` set: the Sentry integration drops every event unless `consentDecisionMade && optedIn`, and Segment gates differently, since [`canSubmitAnalytics`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/app/scripts/controllers/analytics/analytics.ts#L178-L191) also requires basic functionality and a non-empty `analyticsId`. Attribution across the two pipelines therefore holds at install granularity, not per session.
