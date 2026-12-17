# Component View Testing Guidelines

> Bugbot in `metamask-mobile` reviews with a condensed copy of these rules in `.cursor/bugbot/component-view.md`. When you change a rule here, update that copy too.

Create, update, and fix component view tests (`*.view.test.tsx`) using the `tests/component-view/` framework.

## When to use

**Default Mobile layer** for screen/view UI behavior through real Redux/app state.

Use this skill whenever you need to:

- Cover new or changed screen/view behavior (prefer CV over broad unit tests)
- Write a new component view test file
- Update tests after a component or preset has changed
- Diagnose and fix a failing component view test

If the case is pure logic / helpers, or CV cannot cover it yet, open [`unit.md`](unit.md) for the smallest focused unit test and document why.

## Testing layers (read first)

Follow installed `knowledge/testing-layers.md` for the full decision tree. Choose by layer inside **mobile-testing**. Prefer **CV → integration → unit fallback → E2E**; multi-screen journeys are CV-first when routes can be registered — do not jump to Appium for “journey” alone.

Your job is to figure out whether the user needs to **write a new test**, **fix a failing test**, or **update tests after a component/preset change**, then follow the corresponding path and open the relevant reference when that path indicates.

**Decision tree — which reference to use:**

```
Task → What do you need?
├─ Write new test or update after change
│  → Read component + existing tests
│  → Follow Rules (enforced by lint) in this file
│  → Open component-view/writing-tests.md (use cases, coverage, renderer/preset, file structure)
│  → If test needs navigation: also open component-view/navigation-mocking.md
│  → After writing: yarn eslint <file>, run tests, then open component-view/reference.md for self-review
│
├─ Fix failing test
│  → Run: yarn jest -c jest.config.view.js <path> --runInBand --silent --coverage=false
│  → Identify error type → Open component-view/reference.md (Diagnosing Failures)
│     including sibling-skeleton, empty-state load, list hydration, mockReset,
│     call-count leaks, remounts, and Fixing a Flake
│
└─ Run tests or self-review after tests pass
   → Open component-view/reference.md (Run the Tests, Self-Review Checklist)
```

Do not read the full reference files until the decision tree or workflow sends you there.


## What Are Component View Tests?

Component view tests are **integration-level** tests that test views through real Redux state — no mocked hooks or selectors. They live alongside the component as `ComponentName.view.test.tsx` and use a dedicated framework in `tests/component-view/`.

Key constraint: **only Engine and allowed native modules may be mocked** (enforced at runtime by `app/util/test/testSetupView.js` and by the `**/*.view.test.*` `no-restricted-syntax` override kept from `.eslintrc.js` and re-applied in `eslint.config.mjs`). The full lint list is *Rules (enforced by lint)*.


## The Framework at a Glance

```
tests/component-view/
├── mocks.ts              ← Engine + native mocks (import this first, always)
├── render.tsx            ← renderComponentViewScreen, renderScreenWithRoutes
├── stateFixture.ts       ← StateFixtureBuilder (createStateFixture)
├── platform.ts           ← describeForPlatforms, itForPlatforms (run per iOS/Android)
├── api-mocking/          ← HTTP API mocks (nock) — extensible, one file per feature
├── presets/              ← initialState<Feature>() builders — one file per feature area
└── renderers/            ← render<Feature>View() functions — one file per feature area
```


## Workflow (summary)

- **Write new test**: Read component and existing tests → list use cases and map to test patterns → check coverage and deduplicate → use or create renderer/preset → write test (use `renderScreenWithRoutes` if asserting navigation). Every test must have at least one of: `fireEvent`, `waitFor`/`findBy`, `store.dispatch`/`act`, or Engine spy (no render-only scenarios). Follow *Rules (enforced by lint)*. Run `yarn eslint <file>`, run tests, then run the self-review checklist in `component-view/reference.md`.
- **Fix failing test**: Run with `jest.config.view.js` → identify error type from the table in `component-view/reference.md` (Diagnosing Failures) → apply the fix (remove disallowed mock, add state override, add preset, wrap in `waitFor`, add `deterministicFiat`, etc.) → re-run.
- **Update after change**: Same as write — review existing tests, extend preset/renderer if needed, update tests, run and self-review.

For full detail (use cases, coverage, presets, route probes, self-review checklist, failure table), use the reference files when the decision tree sends you there.


## Run the tests

Always use `jest.config.view.js` — the default Jest config does not apply component view test rules.

All run commands — single file, run-by-name, watch mode, coverage, lint, and the pre-PR repeat of changed tests with `--randomize` — are in [`component-view/reference.md`](component-view/reference.md) (Run the Tests).


## Rules (enforced by lint)

ESLint on `*.view.test.tsx` in metamask-mobile rejects this list. The rules live in the `component-view` plugin (`scripts/eslint/component-view-plugin.js`), wired up in `eslint.config.mjs` for `**/*.view.test.{js,ts,tsx,jsx}` and `tests/component-view/**` — the nested `find*` and fixed-sleep selectors run there as `component-view/no-restricted-syntax`, next to `no-bare-query-timeout` and `no-clear-all-mocks-without-reset`. Arbitrary `jest.mock` and the fake-timer API are already errors ([metamask-mobile#38995](https://github.com/MetaMask/metamask-mobile/pull/38995)). The rest of this list is enforced by [metamask-mobile#39373](https://github.com/MetaMask/metamask-mobile/pull/39373). Rules 9 and 10 are added by [metamask-mobile#41004](https://github.com/MetaMask/metamask-mobile/pull/41004) as **warnings** on `*.view.test.*` until the existing violation counts burn down, then they flip to errors. [skills#217](https://github.com/MetaMask/skills/pull/217) is merged: the Golden Rules below and [`component-view/reference.md`](component-view/reference.md) keep the diagnosis and the failure signatures. Write the good form here, and cite those rules by name.

Run lint on every new or edited CV test before finishing. A green Jest run does not cover these.

```bash
yarn eslint <path/to/Component.view.test.tsx>
```

**1. No arbitrary `jest.mock`** — a view test drives behaviour through Redux. Another mock hides that wiring. Engine and `react-native-device-info` are already mocked in `tests/component-view/mocks.ts` (*Only mock Engine and allowed native modules*).

```typescript
// ❌
jest.mock('../../hooks/useQuote', () => ({ useQuote: jest.fn() }));

// ✅ override the preset — no jest.mock in the test file
renderMyView({ overrides: { bridge: { sourceAmount: '1' } } });
```

**2. No fake timers** — `useFakeTimers`, `advanceTimersByTime`, `runAllTimers`, `setSystemTime`, and the `*Async` variants stall real queries and flake in CI. Keep countdowns, debounces, and expiry in a unit test, or serve a fixture already in the target state (*Keep time-dependent behaviour out of view tests*). `Date.now` is real here; do not freeze it. `jest.spyOn(Date, 'now')` is allowed when timers stay real.

```typescript
// ❌
jest.useFakeTimers();
jest.advanceTimersByTime(1000);

// ✅ no timer API — fixture already ended, or cover the countdown in a unit test
await waitFor(() =>
  expect(getByTestId(MyViewSelectorsIDs.ENDED_BADGE)).toBeOnTheScreen(),
);
```

**3. No `find*` inside `waitFor`** — `findBy*` already polls (`waitFor` + `getBy`, default 1000 ms). Nesting shares that budget, so CI fails with a bare `Timed out in waitFor.` (*Do not nest `find*` inside `waitFor`*).

```typescript
// ❌ double polling — the outer waitFor and the inner findBy* share the default
// timeout; the outer one wins in CI with a bare `Timed out in waitFor.`
await waitFor(async () => {
  await findByText('Token A');
});

// ✅ one waiter — waitFor + a synchronous getBy*
await waitFor(() => {
  expect(getByText('Token A')).toBeOnTheScreen();
});

// ✅ same shape for a count
await waitFor(() => {
  expect(getAllByTestId(MyViewSelectorsIDs.ROW)).toHaveLength(3);
});
```

**4. Await the subject, not a skeleton or sibling** — header, list, and actions load on their own. A sibling skeleton leaving the screen does not mean the control under test is mounted (*Do not wait on a sibling loading proxy*).

```typescript
// ❌
await waitFor(() => {
  expect(queryByTestId(MyViewSelectorsIDs.DETAILS_SKELETON)).toBeNull();
});
fireEvent.press(getByTestId(MyViewSelectorsIDs.SHARE_BUTTON));

// ✅ await the subject itself, then press a fresh query
await waitFor(() =>
  expect(getByTestId(MyViewSelectorsIDs.SHARE_BUTTON)).toBeOnTheScreen(),
);
fireEvent.press(getByTestId(MyViewSelectorsIDs.SHARE_BUTTON));
```

**5. Re-query after a remount, then press** — a `findBy*` node detaches when the loading tree swaps for the loaded one. Pressing the held node is a no-op (`Unable to find node on an unmounted component`) (*A `findBy*` result is valid only until the next state change*).

```typescript
// ❌
const card = await findByTestId(MyViewSelectorsIDs.CARD);
fireEvent.press(card);

// ✅ await a marker that only the loaded tree renders, then query again
await findByTestId(MyViewSelectorsIDs.LOADED_CONTENT);
fireEvent.press(getByTestId(MyViewSelectorsIDs.CARD));
```

**6. No `clearAllMocks` without `mockReset`** — `jest.clearAllMocks()` drops call history and keeps the last `mockImplementation` / `mockResolvedValue`. The next test flakes with `Expected number of calls: N, Received: M`. Use `mockReset()` (or restore) in `beforeEach` when a case changes an implementation; use `mockClear()` only to zero a call count (*Reset mock implementations between tests*).

```typescript
// ❌
beforeEach(() => {
  jest.clearAllMocks();
});

// ✅
beforeEach(() => {
  quoteSpy.mockReset();
});
```

**7. No fixed sleeps** — `setTimeout` of N ms races the clock the same way a widened `waitFor` does. Await the observable outcome. A zero-delay flush (`setTimeout(r, 0)`) before asserting that something did not happen is still allowed.

```typescript
// ❌
await new Promise((resolve) => setTimeout(resolve, 50));
expect(getByText('Quote refreshed')).toBeOnTheScreen();

// ✅
await waitFor(() => expect(getByText('Quote refreshed')).toBeOnTheScreen());
```

**8. No bare timeout bumps** — do not add a per-test `{ timeout }`. The default async wait is 5s ([metamask-mobile#40136](https://github.com/MetaMask/metamask-mobile/pull/40136)). A longer wait needs a comment that names the async boundary (a debounce, a chained query). A raised budget alone is not a fix (*Fix a flake at its cause*).

```typescript
// ❌ raised budget, no named boundary
await waitFor(() => expect(getByText('Ready')).toBeOnTheScreen(), {
  timeout: 10000,
});

// ✅
// Quote-preview debounce runs longer than the 5s default.
await waitFor(() => expect(getByText('Preview')).toBeOnTheScreen(), {
  timeout: 10000,
});
```

**9. No `await findBy*` inside `expect`** — the awaited node resolves before the next render commits and can detach or go stale before the matcher runs, the same way a node held across a remount does (*A `findBy*` result is valid only until the next state change*). This broke TokenDetailsV1 in CI ([metamask-mobile#40942](https://github.com/MetaMask/metamask-mobile/pull/40942)). Await a marker that only the loaded tree renders and re-query with `getBy*`, or use `await waitFor(() => expect(getBy*(...)).<matcher>())` for the assertion. Lint rule `component-view/no-expect-await-find` ([metamask-mobile#41004](https://github.com/MetaMask/metamask-mobile/pull/41004)). This rule is intentionally stricter than React Native Testing Library's upstream guidance, which recommends `findBy*` over `waitFor` + `getBy*`: a `findBy*` node can go stale after a remount (a loading branch swapping for the loaded one, a skeleton sharing the loaded view's testID, a `key` change), so the matcher may run on a detached node, while `waitFor(() => expect(getBy*(...)))` re-queries on each retry ([upstream guidance](https://oss.callstack.com/react-native-testing-library/docs/guides/common-mistakes)).

```typescript
// ❌ an `await findBy*(...)` handed straight to expect — the shape
// component-view/no-expect-await-find flags; the node can detach before the
// matcher runs

// ✅
await waitFor(() => expect(getByText('Token A')).toBeOnTheScreen());
```

**10. No synchronous content read after awaiting a sibling** — a sibling control appearing does not prove another element's content has loaded: the copy can have its own async source (a child query, a debounce, a skeleton swap) and settle after the read. This broke PredictPortfolioScreen in CI ([metamask-mobile#40970](https://github.com/MetaMask/metamask-mobile/pull/40970)). Wait on the content itself before the sibling assertions; `within()`-scoped reads and existence assertions stay allowed. Lint rule `component-view/no-sync-read-after-await` ([metamask-mobile#41004](https://github.com/MetaMask/metamask-mobile/pull/41004)).

```typescript
// ❌ Continue is mounted, but the availability copy has its own async source
await findByTestId(MyViewSelectorsIDs.CONTINUE);
expect(getByTestId(MyViewSelectorsIDs.COPY)).toHaveTextContent('unavailable');

// ✅ wait on the content itself, then assert the siblings
await waitFor(() =>
  expect(getByTestId(MyViewSelectorsIDs.COPY)).toHaveTextContent('unavailable'),
);
expect(getByTestId(MyViewSelectorsIDs.CONTINUE)).toBeDisabled();
```


## Golden Rules (Enforced)

Diagnosis for *Rules (enforced by lint)*. Cite these by name, not by number.

1. **Only mock Engine and allowed native modules** — no arbitrary `jest.mock()` in `*.view.test.*` files. Allowed:
   - `../../app/core/Engine`
   - `../../app/core/Engine/Engine`
   - `react-native-device-info`
   - (these are already handled by `tests/component-view/mocks.ts`)

2. **Drive all behavior through Redux state** — no mocking of hooks or selectors. Provide data via state overrides.

3. **Reuse presets and renderers** — never rebuild the full state manually from scratch.

4. **No fake timers** — never use `jest.useFakeTimers()`, `jest.advanceTimersByTime()`, `jest.useRealTimers()`, or the rest of the fake-timer API (ESLint rejects it). For time-dependent UI, see *Keep time-dependent behaviour out of view tests*. A real `setTimeout` sleep is the same race — see *No fixed sleeps* under *Rules (enforced by lint)*.

5. **Test behavior, not snapshots** — use `toBeOnTheScreen()`, `not.toBeOnTheScreen()`, interaction assertions.

6. **Follow AAA** — Arrange → Act → Assert, blank lines between each section. One test = one user journey or business outcome; multiple chained actions in a single test are fine.

7. **No render scenarios** — every test must have at least one of: `fireEvent`, `waitFor`/`findBy`, `store.dispatch`/`act`, or an Engine spy. Static visibility checks are not tests. See [`component-view/writing-tests.md`](component-view/writing-tests.md) for examples.

8. **Use constants and i18n helpers, never raw strings** — every `getByTestId` / `findByTestId` / `queryByTestId` must reference a constant from `ComponentName.testIds.ts`. Every `getByText` / `findByText` / `getAllByText` that targets a localised label must use `strings('key')` from `locales/i18n`, not a hardcoded string literal. Dynamic testIds (e.g. `trader-row-${trader.id}`) must be derived from fixture data, not embedded as `'trader-row-trader-1'`. Create the testIds file if it does not exist.

9. **Every view with async data needs one data-completeness test** — wait for the load and validate all significant fields of all items in the base mock using `within()` per row. One per independent async data flow.

10. **Filter / segmentation tests must assert both sides** — after selecting a filter, assert both what appears (positive `findByTestId`) and what disappears (negative `queryByTestId(...).not.toBeOnTheScreen()`). Spy-only checks (refetch count / analytics) are not enough — seed distinct before/after rows.

11. **Match loading asserts to real UX** — pending-phase tests assert skeleton / not-yet-visible content, not optimistic titles the production screen does not show while loading.

12. **Pull-to-refresh via `refreshControl.props.onRefresh`** — prefer the prop handler inside `act`; `fireEvent(scrollView, 'refresh')` often never hits the handler.

13. **Await the content, not just its container** — a container arriving on screen says nothing about values inside it that have their own async source (a child query, a debounce, a skeleton). Await the gated value with `findBy*`, then re-query the container and scope the remaining synchronous assertions with `within()`.

14. **Do not nest `find*` inside `waitFor`** — `findBy*` already *is* `waitFor` + `getBy` (default timeout 1000 ms). Nesting them shares that budget, so CI can fail with a bare `Timed out in waitFor.` and no assertion detail. Use `await findBy*` **or** `waitFor(() => { getBy*; expect(...) })`. Pass `{ timeout }` only with a comment that names the async boundary needing it (a debounce, a chained query); a raised budget alone is not a fix. Never `waitFor(async () => { await findBy*(...) })`.

15. **Reset mock implementations between tests** — `jest.clearAllMocks()` clears call history but keeps the last `mockResolvedValue` / `mockImplementation`. If a case changes an Engine or `controllerMessenger.call` implementation, `mockReset()` (or restore/recreate) in `beforeEach`. Otherwise later cases in the same file or shard can flake.

16. **Do not wait on a sibling loading proxy** — header, list, and action rows can load independently. Await the control or value under test, or the loading UI that *owns* it. A details skeleton clearing is not proof that a share button or buy CTA is mounted.

17. **Empty-state and list completeness** — wait until list loading is gone, then assert copy unique to the selected filter (shared empty `testID`s can detach). For lists, wait until every expected row test ID is present before asserting per-row fields. The first row is not hydration complete.

18. **Negative assertions after the positive path could have rendered** — wait for the owning load phase or skeleton to finish, then assert absence. Immediate `queryBy*` after render is a false green.

19. **Clear call history before asserting call counts** — `toHaveBeenCalledTimes` on a shared Engine or `controllerMessenger.call` mock also counts calls made by earlier tests. Call `mockClear()` on that mock in `beforeEach` (`mockReset()` when a test changes implementations, see *Reset mock implementations between tests*). Signature: `Expected number of calls: N, Received: M`; passes alone, fails after another test. When background work (prefetches, cache refreshes) calls the same mock during the test, also `mockClear()` immediately before the action and assert the exact call with `toHaveBeenCalledWith(...)`.

20. **A `findBy*` result is valid only until the next state change** — if the component can remount between the `await` and the assertion (a query resolving, a loading branch swapping for the loaded one), the held node detaches. Await a marker that only the loaded tree renders, then re-query with `getBy*`. Signatures: `Unable to find node on an unmounted component` or `element could not be found in the element tree` right after an `await`.
    - This also applies to a node passed straight into an assertion: an `await findBy*(...)` handed directly to `expect` resolves the node before the next render commits, so the matcher can run on a detached node. Prefer `await waitFor(() => expect(getBy*(...)).toBeOnTheScreen())` (*No `await findBy*` inside `expect`*).
    - The same holds for a synchronous `getBy*` content read made right after awaiting a sibling element: the sibling appearing does not prove that this content's own read settled. Wait on the content itself before the sibling assertions (*No synchronous content read after awaiting a sibling*).

21. **Keep time-dependent behaviour out of view tests** — *No fake timers* applies here. Test countdowns, debounces, and expiry in a unit test, where fake timers are allowed, or serve fixtures already in the target state (an expired quote, an ended game). Never widen a budget to cover a timer.

22. **Fix a flake at its cause** — name the cause, reproduce it locally first, and show the fix passes under the same condition. A PR whose only change is a longer timeout is not a fix. See [`component-view/reference.md`](component-view/reference.md) (Fixing a Flake) for the reproduction commands.

23. **Settle a budget-racy chain on the mock's event** — when a debounce or a chained query makes every `waitFor` budget racy (a stalled worker can push the render past the deadline), await an event from the fetch/nock mock instead of a budget. The served signal counts where the app consumes the body (inside the mocked `json()`), not where the stub returns the `Response`; one macrotask yield inside `act` then renders the state change and its passive effects, which is what justifies the sync reads that follow. Without that guarantee keep `findBy*`/`waitFor` — never swap a polling wait for a sync `getBy*`/`expect` unless the settle guarantee covers the render (*Await the content, not just its container*). Event waiters fail fast: a deadline well under the Jest test timeout and a message naming the missed event and its usual causes, armed off counter baselines captured at arming (a single-slot resolver silently drops an earlier waiter), with the mocked URL matched by an anchored regex (`/\/orders\/preview(?:$|[/?#])/u`), not `endsWith` ([metamask-mobile#41079](https://github.com/MetaMask/metamask-mobile/pull/41079)). See [`component-view/writing-tests.md`](component-view/writing-tests.md) (Settle on the mock's event, not a budget) for the shape.

Before declaring the task done, work through the Self-Review Checklist in [`component-view/reference.md`](component-view/reference.md) — tests pass, the pre-PR repeat of changed tests with `--randomize`, format check, lint clean.

## Reference files (when to use)

Documentation is split by **action**. Open only the reference that matches what you are doing.

| Action                                          | File                                                                   | When to open it                                                                                                                                |
| ----------------------------------------------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| **Writing or updating view tests**              | [`component-view/writing-tests.md`](component-view/writing-tests.md)           | New test file, new or updated preset/renderer. Read before writing, use cases and coverage, file structure, renderers, presets, route params.  |
| **Testing navigation**                          | [`component-view/navigation-mocking.md`](component-view/navigation-mocking.md) | Route probes, single nav push, multi-screen renderer, cross-screen journey, external/API mocking.                                              |
| **Running tests, self-review, fixing failures** | [`component-view/reference.md`](component-view/reference.md)                   | Run the Tests, Self-Review Checklist, Diagnosing Failures, assertion patterns, Deterministic Fiat Assertions, What NOT to Do, Quick Reference. |

**Where self-review and What NOT to Do live:** Both are in `component-view/reference.md`. Self-review is the checklist you run after tests pass. What NOT to Do is the antipatterns section in the same file. Keeping them there means when you run tests or fix failures you have run commands, the checklist, the failure table, and the antipatterns in one place — open that reference for any run/fix/review task.
