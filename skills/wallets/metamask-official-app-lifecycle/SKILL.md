---
name: app-lifecycle
description: >-
  Use when adding, testing, or reviewing MetaMask Mobile app lifecycle code:
  foreground, background, resume, `inactive` interruptions, or migration of
  direct React Native `AppState` usage to `#app/platform/lifecycle`. Not for
  screen focus, network connectivity, domain lifecycle, or the Extension
  service-worker lifecycle.
maturity: stable
base: true
---

# App lifecycle

## When To Use

Use for new MetaMask Mobile app lifecycle behavior and for edits or reviews of
in-scope manual `AppState` callers.

Triggers include:

- Adding or changing app foreground/background behavior, resume side effects,
  background cleanup, or rendering from app lifecycle state.
- Editing or reviewing in-scope `AppState` usage (`react-native` `AppState`,
  `AppState.addEventListener('change', ...)`, or `AppState.currentState`).
- Using, reviewing, or testing `#app/platform/lifecycle` or its test utilities.

Do not use this skill for:

- Untouched legacy `AppState` callers outside the current task, or changes to
  the shared lifecycle capability itself.
- `AppStateEventListener` (`App Opened` / deeplink analytics).
- Domain or business lifecycle flows (Perps, Ramps, orders, deposits) or
  feature-owned `*Lifecycle` state machines.
- Feature decisions about refetching, pausing timers, or locking the app.
- Screen or route focus and blur.
- Network transport, offline detection, or reconnect policy.
- The MetaMask Extension service-worker lifecycle.

## Workflow

1. **Read the capability in the checkout first.** Open
   `app/platform/lifecycle/README.md` and `index.ts` (plus `testUtils.ts` when
   writing tests) as the source of truth for exports and transition semantics;
   open `types.ts` or the implementation only if you need more detail. If
   `app/platform/lifecycle/` is absent in the checkout, keep existing `AppState`
   usage until the capability is available.

2. **Choose the public entry point.** Pick the documented API that matches the
   need: React state rendering, React foreground/background side effects,
   non-React reads/subscriptions, or test lifecycle driving. Import from
   `#app/platform/lifecycle` (never internal files) and `#app/platform/lifecycle/testUtils`
   for tests.

3. **Migrate in-scope manual `AppState` callers as you go.** When editing a
   caller's direct `AppState` usage, migrate that caller to
   `#app/platform/lifecycle` in the same change or PR; when reviewing one,
   request that migration. Do not migrate unrelated `AppState` callers (even in
   the same file) and do not run a standalone sweep.
   - Replace `AppState.currentState` reads with the documented read or state
     hook, and `AppState.addEventListener('change', ...)` with the matching hook
     or subscription.
   - Remove manual previous-state tracking and `inactive` guards only when the
     checkout documents that the chosen entry point already handles them.
   - Preserve the caller's current product behavior. If it intentionally treats
     `inactive` differently from the default contract, preserve that explicitly;
     if you intentionally change behavior to adopt the default contract, state
     that semantic drift in the PR description.
   - Preserve cleanup (hook cleanup or returned unsubscribe), and migrate the
     caller's tests to the test helper.

4. **Do not recreate lifecycle tracking.** In new or migrated code, never import
   `AppState` from `react-native`, and never add a second listener, per-feature
   subscriber counts, manual previous-state refs, or mount/cold-start flags.

5. **Test through the capability's test helper.** Use the `testUtils.ts` driver
   and reset pattern in new or migrated tests instead of mocking `react-native`'s
   `AppState`. Keep existing `AppState` mocks for unmigrated callers (even in
   the same file).

## Troubleshooting

- **Refetch storms on Control Center:** feature treats `inactive` as background/resume
  or tracks raw previous states — use the documented foreground entry point.
- **Double lock prompts or loops:** duplicate subscriptions, raw `AppState`
  listeners, or repeated background handling — use one documented background
  entry point.
- **Socket churn:** reconnect logic reacts to `inactive` or duplicate reports —
  use the documented foreground signal instead of per-feature raw listeners.
- **Timers resuming early:** timers react to raw `AppState` changes or a manual
  cold-start flag — use the documented foreground/background entry points and
  handle mount work without a synthetic launch event.
