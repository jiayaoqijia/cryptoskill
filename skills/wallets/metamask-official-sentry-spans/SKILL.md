---
maturity: experimental
name: sentry-spans
description: >-
  Create and update Sentry performance spans: trace names, the `trace()` wrapper, active-span
  inheritance, which `tags` values become measurements instead, and the end condition that
  decides what a duration measures. Use when adding or modifying a Sentry performance span,
  or auditing an existing one for correctness.
---

# Sentry Spans

## When To Use

- Adding or modifying a Sentry performance span
- Auditing an existing span for correctness

---

## Do Not Use When

- Adding or modifying a Segment event (use the `analytics` skill)
- Estimating span or event volume — that's `sentry-mcp-queries` (Volume Estimation)
- Adding local debug logging with no telemetry destination
- Investigating an existing Sentry error report (use `sentry-mcp-queries`)
- Internal feature flag evaluation not surfaced as an analytics event

---

## Creating a Span

1. **Check what already records this interval.** Most spans a browser client sends have no `trace()` site: `pageload`, `navigation`, `http.client` and the Performance API entries all come from `browserTracingIntegration()`. A timing span that waits on a request is usually waiting on one that already carries an `http.client` span with a duration. Query `span.op:http.client` with `span.description` matching each endpoint the interval waits on, grouped by `transaction`. Rows mean the timing exists; the new span then has to measure something those do not, and the PR should say what.
2. **Register a named trace entry** in the repo's trace name enum before writing any span code. Unnamed spans are invisible in Sentry filters.
3. **Use the repo's `trace()` wrapper**, not raw `Sentry.startSpan()`. Wrappers handle cross-process context propagation, parent selection, and consistent tag injection.
4. **Choose the parent explicitly.** In metamask-extension a request with no `parentContext` starts a parentless span. It inherits `Sentry.getActiveSpan()` as a transaction only when the request sets `allowActiveSpanFallback: true` ([`TraceRequest`](https://github.com/MetaMask/metamask-extension/blob/0cabad0f7be967cd92c534e53340fdd733353637/shared/lib/trace.ts#L370-L375)), and the active span is whichever span is active at the call, not necessarily the one that caused the work, so set it only where that span is known to be the right parent. To start a trace of its own, set [`root: true`](https://github.com/MetaMask/metamask-extension/blob/f3d0c3f027876adf5b8b7b8659a030613f3c2186/shared/lib/trace.ts#L392-L402), which ignores the active span, and a resolved `parentContext` still wins. [MetaMask/metamask-extension#45527 (fix misparented spans by always passing explicit `parentSpan`)](https://github.com/MetaMask/metamask-extension/pull/45527) merged on 2026-11-13, so check whether the call sites you are reading pass `parentSpan`. A span started by `trace()` without a callback is active only inside that call, so spans created before its `endTrace()` do not nest under it.

## Updating a Span

- `trace()` takes `tags`, `endTrace()` takes `data`. There is no post-start tag path, so a value that must be a tag has to be known when `trace()` is called
- A `tags` entry is routed by the type of its value. A non-numeric value becomes a tag; a numeric one is skipped and set as a Sentry measurement instead, so it never becomes filterable as a tag. Put a number in `tags` only when a measurement is what you want
- Adding a tag: no governance required
- Renaming a trace name enum entry: grep all callsites; update enum and references atomically
- Changing an `op` value: breaks saved queries and dashboards — coordinate with whoever owns them
- Moving a span's start (`trace()`) or end (`endTrace()`): changes what its duration measures, so a release-over-release delta mixes a performance change with a definition change

## Time To Content

**End the span on the state the UI renders from, not on the request settling.** A loading flag flips when the response arrives; the data reaches the component later. In metamask-extension the background's `sendUpdate` is debounced 200 ms with a 1 s `maxWait`, so a span ending on a loading flag excludes up to 1 s plus render (200 ms after the last state change, capped by `maxWait`). That window is part of what an `http.client` span does not cover, so the span measures time-to-response under a time-to-content name.

**Falsifier, before the span ships:** on a cold load, assert the content is in the store at the moment `endTrace` runs. If it is not, the end condition is wrong. A test that only asserts the span ended cannot see this.

## Cross-Platform Parity

**Parity is a property of the definition, not of the name.** Two platforms sharing a trace name and an `op` produce one queryable series, so a dashboard puts them side by side whatever the code does. They are comparable only if the start point, the end condition and every tag derivation match.

- Read the other platform's implementation before choosing the name, not after.
- A tag derived differently means one value selects different populations: the same `source: cold|warm` tag can mean "loading was true on the render immediately before the end" on one platform and "loading was seen at any point in the span" on the other.
- Where the thing timed differs, no naming makes the numbers comparable: a span around an SDK-targeted banner and a span around a CMS fetch are different measurements under one label.

---

## Common Pitfalls

| Mistake | Correct Approach |
|---------|-----------------|
| Raw `Sentry.startSpan()` instead of the repo's `trace()` wrapper | Use the wrapper — handles cross-process context and parent selection |
| New span with no trace name enum entry | Register enum entry first; unnamed spans are invisible in Sentry filters |
| New timing span for a request that already has an `http.client` span | Query the endpoint first, and say what the new span measures that the automatic one does not |
| Span ends when the fetch settles, under a "time to content" name | End on the state the UI renders from; a debounced store update sits between the response and the render |
| Same trace name as another platform, different end condition or tag derivation | Parity is the definition. Match start, end and every tag, or use a different name |
| A value that must be a tag, passed to `endTrace` | `tags` are start-only via `scope.setTag`; `endTrace` data becomes attributes |
| Effect that owns a span listing dependencies it never reads | List only the dependencies the effect reads, so the compiler memoizes the hook instead of skipping the function |
