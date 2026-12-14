# Running Tests, Self-Review, and Diagnosing Failures

Use this reference when you need to **run** component view tests, **self-review** after tests pass, or **diagnose and fix** failures. It also covers assertion patterns, deterministic fiat, and What NOT to Do. Lint-enforced anti-patterns are [Rules (enforced by lint)](../component-view.md#rules-enforced-by-lint).

Reference: [SKILL.md](../SKILL.md) · [Writing Tests](writing-tests.md) · [Navigation & Mocking](navigation-mocking.md)

---

## Table of contents

- [Deterministic Fiat Assertions](#deterministic-fiat-assertions)
- [Run the Tests](#run-the-tests)
- [Self-Review Checklist](#self-review-checklist)
- [Diagnosing Failures](#diagnosing-failures)
- [Assertion Patterns](#assertion-patterns)
- [What NOT to Do](#what-not-to-do)
- [Quick Reference](#quick-reference)

---

## Deterministic Fiat Assertions

Pass `deterministicFiat: true` whenever a test asserts exact currency values. This injects stable exchange rates:

```typescript
const { getByText } = renderBridgeView({
  deterministicFiat: true,
  overrides: { bridge: { sourceAmount: '1' } },
});
expect(getByText('$2,000.00')).toBeOnTheScreen();
```

---

## Run the Tests

**Always use `jest.config.view.js`** — the default Jest config does not apply the component view test rules.

```bash
# Run a single file
yarn jest -c jest.config.view.js app/components/UI/Bridge/Views/BridgeView/BridgeView.view.test.tsx --runInBand --silent --coverage=false

# Run a specific test by name
yarn jest -c jest.config.view.js <file> -t "renders the source token" --runInBand --silent --coverage=false

# Watch mode
yarn jest -c jest.config.view.js <file> --watch

# Coverage for a feature folder (use this, not --coverage directly — avoids OOM)
yarn test:view:coverage:folder app/components/UI/MyFeature

# Lint — required before finishing. See Rules (enforced by lint).
yarn eslint <file>

# Pre-PR repeat — catch flakiness locally instead of in the slower CI: repeats the
# *.view.test.tsx files changed vs origin/main (including untracked), or the file paths passed as arguments
yarn test:view:repeat
```

`yarn test:view:repeat` repeats the changed view tests 2 times by default, stops at the first failing repetition, and prints the failing seed plus a `TEST_OS` rerun command that reproduces the repetition exactly — follow [Fixing a Flake](#fixing-a-flake) with that seed. Start the repeat in the background alongside prettier and eslint instead of waiting for it at the end. Set `REPEAT_COUNT=5` only for tests that use shared Engine or messenger mocks or assert `toHaveBeenCalledTimes` (*Clear call history before asserting call counts*, *Reset mock implementations between tests*). `REPEAT_COUNT`, `TIME_BUDGET_MINUTES`, `MAX_FILES`, `TEST_OS`, and `HANG_TIMEOUT_MINUTES` override its caps. CI runs the same check with 5 repetitions on PRs to main (`.github/scripts/qa-automation/cv-flakiness/cv-flakiness-detection.mjs`), so cloud agents can skip the local repeat — their PR goes through that job anyway. [metamask-mobile#41004](https://github.com/MetaMask/metamask-mobile/pull/41004) adds a load mode for reproduction: `CV_FLAKINESS_STRESS=1 yarn test:view:repeat` makes the Engine messenger and fetch mocks settle every answer after a small random delay, so a synchronous read can no longer ride a sibling's await.

---

## Self-Review Checklist

Before declaring the task done, go through this checklist for every test written or modified. If any item fails, fix it and re-run.

| #   | Check                                                                                                                                                                                                                                                        | What to do if it fails                                                 |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| 1   | **No render scenarios** — every test has at least one `fireEvent`, `waitFor`/`findBy`, `store.dispatch`, or Engine spy                                                                                                                                       | Rewrite the test to add a user interaction or system reaction          |
| 2   | **No selector mocking** — no `(useSelector as jest.Mock).mockImplementation(...)` anywhere in the file                                                                                                                                                       | Remove; drive behavior through state overrides instead                 |
| 3   | **No fake timers** — no jest fake-timer API (`useFakeTimers`, `advanceTimersByTime`, `setSystemTime`, `*Async` variants)                                                                                                                                   | Remove fake timers; move time behaviour to a unit test or serve fixtures already in the target state (*Keep time-dependent behaviour out of view tests*) |
| 4   | **Data-completeness test exists** — if the view loads data asynchronously (API, Engine polling), there is one test that waits for the load and validates all fields of all items in the full base mock using `within()` per row                              | Add the data-completeness test                                         |
| 5   | **Filter/segmentation tests have paired assertions** — every test that selects a filter or changes a network asserts both what appears (`findByTestId`) AND what disappears (`queryByTestId(...).not.toBeOnTheScreen()`) for each item from the previous set. Spy-only checks (refetch count / analytics) are **not** enough | Seed distinct before/after rows; add the missing negative assertions |
| 6   | **No raw strings in `getByTestId` / `findByTestId` / `queryByTestId`** — all test IDs reference constants from the component's `ComponentName.testIds.ts`                                                                                                    | Create or update the testIds file; replace raw strings with constants  |
| 7   | **Any `jest.mock` for non-Engine modules is flagged** — if a service module is mocked directly, the `eslint-disable` comment is present and a tracking issue is linked                                                                                       | Add the comment and issue link                                         |
| 8   | **AAA formatting** — blank lines between the Arrange, Act, and Assert blocks in every test                                                                                                                                                                   | Add the blank line separators                                          |
| 9   | **Import order** — `mocks.ts` is first; remaining order follows project ESLint rules                                                                                                                                                                         | Ensure `mocks.ts` is the very first import; reorder the rest as needed |
| 10  | **No stale press targets** — do not `fireEvent.press` a node held across `await`s when the UI re-renders (live countdown, polling). Re-query with `getByTestId` / `findByTestId` immediately before press                                                     | Re-query right before press; see What NOT to Do                        |
| 11  | **Loading asserts match real UX** — pending-phase tests assert skeleton / “not yet visible”, not optimistic titles the production screen does not show while `isLoading`                                                                                      | Rename and assert the real pending UI; resolve then assert loaded state |
| 12  | **Pull-to-refresh uses `refreshControl.props.onRefresh`** — not `fireEvent(scrollView, 'refresh')`                                                                                                                                                            | Call the prop handler inside `act`                                     |
| 13  | **Unit→CV migrations keep assert specificity** — deleted unit payload fields (`tabId`, formatted dates, full analytics) still appear in the CV replacement                                                                                                   | Restore dropped fields in CV or KEEP a focused unit; see unit-cv-overlap |
| 14  | **Awaits cover the asserted content, not just its container** — after `await findByTestId(CONTAINER)`, no synchronous `getBy*` asserts a value that has its own async source (child query, debounce, skeleton)                                                | Await the gated value with `findBy*` first, then re-query the container and scope the sync asserts |
| 15  | **No nested `find*` inside `waitFor`** — no `waitFor(async () => { await findBy*(...) })`. `findBy*` already polls with the same 1s default timeout                                                                                                         | Use `await findBy*` **or** `waitFor(() => { getBy*; expect(...) })`; any `{ timeout }` carries a comment naming its async boundary |
| 16  | **Mock implementations are reset between tests** — `clearAllMocks()` is not enough when a case changes `mockImplementation` / `mockResolvedValue` on Engine or `controllerMessenger.call`. Use `mockReset()` or restore in `beforeEach`. | Add `mockReset` / restore for the spies this file mutates |
| 17  | **Awaits target the assertion subject, not a sibling skeleton** — independently loaded header/actions/list regions are not proven ready by another region's loading UI                                                                                                                                | Await the control/value under test or the loading UI that owns it |
| 18  | **Empty-state / list completeness** — loading indicator gone, then filter-specific copy; every expected row test ID present before field asserts                                                                                                                                                      | Wait for load-clear and the full row-ID set |
| 19  | **Negative asserts wait until the positive path could have rendered** — do not `queryBy*` absence immediately after mount                                                                                                                                                                            | Await owning skeleton/load, then assert absence |
| 20  | **Call counts start clean** — every `toHaveBeenCalledTimes` on a shared Engine / messenger mock has `mockClear()` (or `mockReset()`) on that mock in `beforeEach` | Add the clear; check with `--randomize` |
| 21  | **No `findBy*` result held across a remount** — when the tree can remount after the `await`, the test awaits a loaded-only marker and re-queries with `getBy*` before asserting | Await the loaded marker, then re-query |
| 22  | **No real timers raced** — countdown, debounce, and expiry behaviour lives in a unit test or in target-state fixtures, not in a widened `waitFor` or a fixed `setTimeout` sleep | Move it to a unit test, change the fixture, or `waitFor` the outcome |
| 23  | **A flake fix names its cause** — the cause is reproduced locally and the fix passes under that condition; it is not only a longer timeout | Reproduce first; see Fixing a Flake |
| 24  | **Tests pass** — run `yarn jest -c jest.config.view.js <file> --runInBand --silent --coverage=false --randomize` and all tests are green. | Fix the failing test before marking the task done |
| 25  | **Changed tests repeated before opening the PR** — the `--randomize` repeat started in the background before the format and lint checks (see [Run the Tests](#run-the-tests)) and finished without a failure | On the first failed repetition, note the printed seed and follow Fixing a Flake |
| 26  | **Format check passes** — run `yarn format:check` (or `npx prettier --check <file>`) on the new test file and every new supporting file (renderer, preset, api-mock). | Run `npx prettier --write <file>` to auto-fix, then re-run the check |
| 27  | **Lint is clean** — `yarn eslint <file>` passes on every new or edited `*.view.test.tsx`. See [Rules (enforced by lint)](../component-view.md#rules-enforced-by-lint). | Fix the violation. Do not disable the rule to keep a sleep, a nested `find*`, or a bare timeout. |
| 28  | **No `await findBy*` inside `expect`, and no synchronous content read after awaiting a sibling element (within()-scoped and existence reads stay allowed)** — the awaited node can detach before the matcher runs, and a sibling's await does not settle another element's content; both are lint warnings that flip to errors ([metamask-mobile#41004](https://github.com/MetaMask/metamask-mobile/pull/41004)) | Use `await waitFor(() => expect(getBy*(...)).<matcher>())`; see Rules 9 and 10 in [`../component-view.md`](../component-view.md#rules-enforced-by-lint) |
| 29  | **Shared framework reused** — the test mounts through the screen's renderer, takes IDs/names from the preset or fixture, and uses `tests/component-view/helpers/` / `api-mocking/` instead of inline copies; no workaround carried over from Appium (RNTL text queries are exact by default) | Switch to the renderer / preset field / helper; extend it if a variant is missing ([`../reuse.md`](../reuse.md)) |
| 30  | **No duplicate at another layer** — if this CV test replaces a unit (or Appium) assertion, that assertion and its now-unused helpers are deleted in the same PR | Delete them after the assert-parity check in [`../placement/unit-cv-overlap.md`](../placement/unit-cv-overlap.md) |
| 31  | **Budget-racy reads settle on the mock's event** — where a debounce or chained query makes every `waitFor` budget racy, the read awaits the mock's consumed-response event (counted in the mocked `json()`) inside `act` plus one macrotask yield before any sync read; event waiters carry a deadline under the Jest test timeout, a diagnostic naming the missed event, a counter baseline captured at arming, and an anchored regex URL match | Follow *Settle on the mock's event, not a budget* in [`writing-tests.md`](writing-tests.md) |

---

## Diagnosing Failures

### Identify the error type first

| Error pattern                                                          | Likely cause                                                                                         | Fix                                                                                                                 |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `jest.mock is not allowed in *.view.test.*`                            | Arbitrary `jest.mock` added to test                                                                  | Remove it; drive via state instead                                                                                  |
| `Unable to find an element with testID: xxx` right after a sibling control was awaited | The awaited control mounted, but the missing element has its own async source (a child query, a skeleton swap) that has not settled | Wait on the content itself: `await waitFor(() => expect(getByTestId(COPY)).toHaveTextContent(...))` before the sibling asserts (*No synchronous content read after awaiting a sibling*) |
| `Unable to find an element with testID: xxx`                           | State not providing needed data, element hidden, or a sibling loading UI was treated as ready | Await the asserted control/value or the loading indicator that owns it; do not treat another region's skeleton as proof |
| Shared empty-state `testID` missing after a filter change              | List still loading, or the empty container detached while filter copy settled                 | Wait for list loading to leave, then assert copy unique to that filter |
| First list row present, later rows or fields missing                   | Partial hydration / virtualized list                                                          | `waitFor` every expected row test ID, then `within(row)` field asserts |
| Case passes alone, fails after another test in the file/shard          | `clearAllMocks()` left a mutated Engine/messenger implementation in place                     | `mockReset()` or restore implementations in `beforeEach` |
| Absence assertion passes too early                                     | Feature/data had no time to render                                                            | Await owning load/skeleton, then assert `not.toBeOnTheScreen()` |
| `Unable to find … route-X` after press; dump still on the source screen | Held element went stale (live clock / polling re-render); `fireEvent.press` was a no-op             | Re-query immediately before press: `fireEvent.press(getByTestId(...))` — never press a node captured across `await`s |
| `Unable to find an element with text: X`, but the dump shows the container and empty `pointerEvents="none"` views where the value belongs | The value is still behind a `Skeleton` — a child query / debounce has not settled, while the container rendered on the first tick | `await findByText('X')` before the sync `within(...)` asserts; the container appearing does not mean its values have loaded |
| `Cannot read property 'X' of undefined`                                | Preset missing a required state slice                                                                | Add `.withMinimalXController()` or override in preset                                                               |
| `Warning: An update was not wrapped in act(...)`                       | Async state update not awaited                                                                       | Use `await waitFor(...)`                                                                                            |
| `No QueryClient set`                                                   | Missing provider — not in Engine mock                                                                | Add to mocks.ts or wrap with QueryClientProvider in renderer                                                        |
| Flakey number assertions                                               | Non-deterministic exchange rates                                                                     | Add `deterministicFiat: true`                                                                                       |
| Test passes locally, fails in CI                                       | Time-sensitive assertions, stale press under CI load, or a sync assert on content that is still loading | Use `waitFor` / `findBy`; re-query before press when the UI re-renders on a timer; await each async-gated value. Name which of these it is and follow Fixing a Flake; CI load is not a cause by itself |
| A `waitFor`/`findBy*` budget keeps flaking under CI load when the read sits behind a debounce or chained query | The deadline arms unconditionally, so a stalled worker can resume it before the render flush lands; a raised budget only shrinks the race | Settle on the mock's consumed-response event inside `act` — see *Settle on the mock's event, not a budget* in [`writing-tests.md`](writing-tests.md); keep polling waits where that guarantee is absent |
| Test hangs with no output until the Jest timeout                       | A custom event waiter (a promise armed on a mock) with no deadline: armed after the event fired, no new request because the same value was re-entered, or the app stopped re-requesting | Deadline well under the Jest test timeout and a diagnostic naming the missed event and its usual causes; arm off a counter baseline captured at arming (*Settle on the mock's event, not a budget*) |
| `Timed out in waitFor.` with no assertion detail                       | Nested `find*` inside `waitFor` — both share the 1s default; the outer waiter expires first             | Use `await findBy*` **or** `waitFor(() => getBy*)`; never `waitFor(async () => findBy*)`                        |
| Pull-to-refresh never refetches                                        | `fireEvent(scrollView, 'refresh')` did not hit the handler                                           | `await act(async () => { await scrollView.props.refreshControl.props.onRefresh(); })`                             |
| `Expected number of calls: N, Received: M`; passes alone, fails after another test | Shared Engine / `controllerMessenger.call` `jest.fn()` kept call history (or a `mockImplementation`) from an earlier test | `mockClear()` on that mock in `beforeEach`; `mockReset()` / restore if a case changed implementations |
| `Unable to find node on an unmounted component` right after an `await` | The `findBy*` node detached when the component remounted (loading branch replaced by the loaded one) | Await a loaded-only marker, then re-query with `getBy*` |
| `element could not be found in the element tree` after an `await` | Same remount: the held node is no longer part of the rendered tree | Await a loaded-only marker, then re-query with `getBy*`; never assert on a node held across a state change |
| Call-count assertion is flaky: passes without the action under test    | Background prefetches (idle tab queries, cache refreshes) inflate the count in the same window       | `spy.mockClear()` immediately before the action; assert the exact call signature with `toHaveBeenCalledWith(...)` instead of comparing before/after counts |
| Sheet / branch `testID` missing                                        | Remote feature flag off in Redux; UI routes elsewhere                                                | Override `RemoteFeatureFlagController` / preset so the gated UI mounts                                            |

### Fixing a flake

1. **Name the cause** — map the failure to a row above. "CI is slow" is not a cause.
2. **Reproduce it locally first** — order leaks with `--randomize --seed=<seed from the failing run>` (Jest prints the seed of every `--randomize` run, and the CI job summary lists it per repetition), timing races under CPU load (for example a parallel full-suite run), or a read-order race with `CV_FLAKINESS_STRESS=1` on the changed file(s) ([metamask-mobile#41004](https://github.com/MetaMask/metamask-mobile/pull/41004)), which delays the harness mocks so a synchronous read can no longer ride a sibling's await.
3. **Show the fix holds under the same condition** — re-run with the same seed or load and report the result.
4. **A longer timeout is not a fix** — do not merge a PR whose only change is a raised budget. A `{ timeout }` that stays needs a comment naming its async boundary (*Do not nest `find*` inside `waitFor`*).

### Inspect what's rendered

```typescript
// Add temporarily inside the test
const { debug } = renderBridgeView();
debug(); // prints full component tree
```

### Check that state data reaches the component

Add a `console.log` in the component temporarily, or use `debug()` to confirm the Redux state is wired correctly before writing assertions.

### Check stale presets

When a controller's state shape changes (e.g. a new required field added to `BridgeController`), the preset becomes stale. Compare the component's actual selector usage against what the preset provides.

---

## Assertion Patterns

```typescript
// Presence / absence
expect(getByText('Label')).toBeOnTheScreen();
expect(queryByText('Label')).not.toBeOnTheScreen();

// Enabled / disabled state
expect(getByTestId('cta-button')).toBeEnabled();
expect(getByTestId('cta-button')).toBeDisabled();

// After interaction
fireEvent.press(getByTestId('some-button'));
await waitFor(() => expect(getByText('Result')).toBeOnTheScreen());

// findBy* already polls — a bare await findBy* waits on its own; do not nest it
// inside waitFor, and do not assert on the node it returns
await findByText('Token A');

// waitFor + a synchronous getBy* asserts the settled tree
await waitFor(() => expect(getByText('Token A')).toBeOnTheScreen());

// waitFor + getBy* for a length check
await waitFor(
  () => {
    expect(getAllByTestId(MyViewSelectorsIDs.ROW)).toHaveLength(3);
  },
  // Rows arrive from a second query chained on the first.
  { timeout: 5000 },
);

// Navigation assertion
await findByTestId(`route-${Routes.SOME_SCREEN}`);

// findByTestId 3rd-arg timeout (NOT 2nd arg). Name the async boundary that needs it.
// The details rows chain a second query after the list settles.
await findByTestId('my-element', {}, { timeout: 3000 });

// Re-query before press when the target can re-render (live countdown, polling).
await findByTestId(MyViewSelectorsIDs.CARD);
await findByTestId(MyViewSelectorsIDs.LIVE_BADGE);
fireEvent.press(getByTestId(MyViewSelectorsIDs.CARD));

// Pull-to-refresh — call the RefreshControl handler (fireEvent 'refresh' often no-ops)
await act(async () => {
  await scrollView.props.refreshControl.props.onRefresh();
});

// Within a subtree — scope queries to avoid false positives when the same text or
// testID appears in multiple list items (e.g., every row shows a "price" label).
// Use within(rowElement) to constrain the query to a single row.
import { within } from '@testing-library/react-native';
const card = getByTestId(MyViewSelectorsIDs.TOKEN_CARD_ETH);
expect(within(card).getByText('ETH')).toBeOnTheScreen();
expect(within(card).getByText('$2,000.00')).toBeOnTheScreen();

// Async-gated value inside a container — await the value itself, then re-query the
// container so the scoped sync asserts run against the settled tree.
await findByTestId(MyViewSelectorsIDs.ROW_CONTAINER);
await findByText('$60'); // behind a skeleton until a child query resolves
const row = getByTestId(MyViewSelectorsIDs.ROW_CONTAINER);
expect(within(row).getByText('$60')).toBeOnTheScreen();
expect(within(row).getByTestId(MyViewSelectorsIDs.CASH_OUT_BUTTON)).toBeOnTheScreen();
```

---

## What NOT to Do

```typescript
// ❌ Render scenario — no interaction, no system reaction, just static visibility
it('renders input areas and hides confirm button without tokens or amount', () => {
  const { getByTestId, queryByTestId } = renderBridgeView({ overrides: { ... } });
  expect(getByTestId(SOURCE_AREA)).toBeOnTheScreen();     // render check
  expect(getByTestId(DEST_AREA)).toBeOnTheScreen();       // render check
  expect(queryByTestId(CONFIRM_BUTTON)).toBeNull();       // render check
});
// More assertions does NOT make it a better test if they're all static.
// ✅ Instead: drive the test through a user interaction, Redux action, or Engine spy

// ❌ Feature-flag gate test — render-only, even though it checks Redux-driven visibility:
// it hides the section when the master flag is disabled
it('hides the section when the master flag is disabled', () => {
  renderMySection({ presetOptions: { featureEnabled: false } });
  expect(screen.queryByTestId(MySelectorsIDs.SECTION)).not.toBeOnTheScreen();
});
// Gate tests belong in unit tests. In CV, every test must exercise the interaction→Engine pipeline.
// ✅ If you need to verify the gate, pair it with an interaction in an existing test:
it('calls Engine when the toggle is pressed (only renders when flag is on)', async () => {
  const { store } = renderMySection({ presetOptions: { featureEnabled: true } });
  await act(async () => { fireEvent(screen.getByTestId(TOGGLE_ID), 'valueChange', false); });
  expect(Engine.controllerMessenger.call).toHaveBeenCalledWith('MyController:optOut');
});

// ❌ Call-count assertion that is contaminated by background prefetches
const before = spy.mock.calls.filter(([a]) => a === 'SocialService:fetchLeaderboard').length;
await triggerPullToRefresh();
const after = spy.mock.calls.filter(([a]) => a === 'SocialService:fetchLeaderboard').length;
expect(after).toBeGreaterThan(before); // passes even if onRefresh is a no-op
// ✅ Clear the spy immediately before the action, then assert the exact call:
spy.mockClear();
await triggerPullToRefresh();
expect(spy).toHaveBeenCalledWith('SocialService:fetchLeaderboard',
  expect.objectContaining({ chains: SPOT_CHAINS }));

// ❌ Hardcoded i18n text in getByText / getAllByText
fireEvent.press(screen.getAllByText('Follow')[0]);
fireEvent.press(screen.getByText('Following'));
// ✅ Use strings() so tests survive locale-key renames:
fireEvent.press(screen.getAllByText(strings('social_leaderboard.follow'))[0]);
fireEvent.press(screen.getByText(strings('social_leaderboard.following')));

// ❌ Arbitrary mock — blocked by ESLint and runtime guard
jest.mock('../../some/hook', () => ({ useMyHook: jest.fn() }));

// ❌ Mocking a selector
(useSelector as jest.Mock).mockImplementation(...);

// ❌ Fake timers
jest.useFakeTimers();

// ❌ Snapshot assertion
expect(wrapper).toMatchSnapshot();

// ❌ Rebuilding the whole state from scratch
renderComponentViewScreen(MyView, { name: 'X' }, {
  state: { engine: { backgroundState: { /* 200 lines */ } } },
});
// ✅ Instead: use a preset + minimal overrides

// ❌ Hold a node across awaits when the UI re-renders (live countdown, polling)
const card = await findByTestId(MyViewSelectorsIDs.CARD);
await findByTestId(MyViewSelectorsIDs.LIVE_BADGE);
fireEvent.press(card); // stale under CI — press may be a no-op
// ✅ Re-query immediately before press
await findByTestId(MyViewSelectorsIDs.CARD);
await findByTestId(MyViewSelectorsIDs.LIVE_BADGE);
fireEvent.press(getByTestId(MyViewSelectorsIDs.CARD));

// ❌ Treat the container's arrival as proof its values have loaded
const row = await findByTestId(MyViewSelectorsIDs.ROW_CONTAINER);
expect(within(row).getByText('$50 on Yes to win $50')).toBeOnTheScreen(); // static prop — always there
expect(within(row).getByText('$60')).toBeOnTheScreen(); // still a skeleton under CI timing
// ✅ Await the gated value, then re-query the container for the scoped sync asserts
await findByTestId(MyViewSelectorsIDs.ROW_CONTAINER);
await findByText('$60');
const settledRow = getByTestId(MyViewSelectorsIDs.ROW_CONTAINER);
expect(within(settledRow).getByText('$60')).toBeOnTheScreen();
// Static props in the same row render immediately, so a neighbouring assert
// passing proves nothing about the gated one.

// ❌ Treat a sibling region's skeleton as proof this control is mounted
await waitFor(() => {
  expect(queryByTestId(MyViewSelectorsIDs.DETAILS_SKELETON)).toBeNull();
});
fireEvent.press(getByTestId(MyViewSelectorsIDs.SHARE_BUTTON)); // still unmounted — independent load phase
// ✅ Await the subject (or the loading UI that owns that subject)
await waitFor(() =>
  expect(getByTestId(MyViewSelectorsIDs.SHARE_BUTTON)).toBeOnTheScreen(),
);
fireEvent.press(getByTestId(MyViewSelectorsIDs.SHARE_BUTTON));

// ❌ Nest find* inside waitFor — double polling, both default to 1s
await waitFor(async () => {
  await findByText('Token A');
});
// ✅ One waiter: waitFor + a synchronous getBy*
await waitFor(() => {
  expect(getByText('Token A')).toBeOnTheScreen();
});
// ✅ Same shape for a count (a { timeout } needs a named boundary)
await waitFor(() => {
  expect(getAllByTestId(MyViewSelectorsIDs.ROW)).toHaveLength(3);
});

// ❌ Hold a findBy* result across a remount
const title = await findByText(marketTitle);
expect(title).toBeOnTheScreen(); // node from the loading branch; detached after remount
// ✅ Await a loaded-only marker, then re-query
await findByTestId(MyViewSelectorsIDs.LOADED_CONTENT);
expect(getByText(marketTitle)).toBeOnTheScreen();

// ❌ Read async content with a sync getBy after awaiting a sibling element —
// the sibling mounting does not settle this content's own read
await findByTestId(MyViewSelectorsIDs.CONTINUE);
expect(getByTestId(MyViewSelectorsIDs.AVAILABILITY_COPY)).toHaveTextContent('unavailable');
// ✅ Wait on the content itself, then sync-read the siblings
await waitFor(() =>
  expect(getByTestId(MyViewSelectorsIDs.AVAILABILITY_COPY)).toHaveTextContent('unavailable'),
);
expect(getByTestId(MyViewSelectorsIDs.CONTINUE)).toBeDisabled();

// ❌ Custom nested navigator only to assert navigation occurred
extraRoutes: [{ name: Routes.FEATURE.ROOT, Component: NestedStackProbe }];
// ✅ Default route probe when you only need to prove navigation
extraRoutes: [{ name: Routes.FEATURE.ROOT }];

// ❌ Filter/segmentation: analytics or refetch count only
await waitFor(() => expect(listSpy.mock.calls.length).toBeGreaterThan(n));
expect(trackFilterSpy).toHaveBeenCalled();
// ✅ Assert both list membership sides ("Filter / segmentation tests must assert both sides")
await waitFor(() => expect(getByText('Games market')).toBeOnTheScreen());
fireEvent.press(getByText('Props'));
await waitFor(() => expect(getByText('Props market')).toBeOnTheScreen());
expect(queryByText('Games market')).not.toBeOnTheScreen();

// ❌ Claim optimistic title while loading when production shows a skeleton
expect(getByText(routeTitle)).toBeOnTheScreen(); // while getMarket is pending
// ✅ Assert the real pending UI, then resolve
await waitFor(() =>
  expect(getByTestId(MyDetailSelectorsIDs.SKELETON)).toBeOnTheScreen(),
);

// ❌ fireEvent(scrollView, 'refresh') — often never calls onRefresh in RNTL
// ✅ await act(async () => { await scrollView.props.refreshControl.props.onRefresh(); });

// ❌ Weaken unit→CV analytics: drop tabId/filterId after deleting the full unit assert
expect(trackSpy).toHaveBeenCalledWith(expect.objectContaining({ feedId }));
// ✅ Keep the same payload specificity the unit had
expect(trackSpy).toHaveBeenCalledWith(
  expect.objectContaining({ feedId, tabId, filterId, entryPoint }),
);

// ❌ Raw string literal in getByTestId / findByTestId / queryByTestId
getByTestId('my-view-scroll-view');
queryByTestId('confirm-button');

// ✅ Use the constant from the component's testIds file
import { MyViewSelectorsIDs } from './MyView.testIds';
getByTestId(MyViewSelectorsIDs.SCROLL_VIEW);
queryByTestId(MyViewSelectorsIDs.CONFIRM_BUTTON);

// If the testIds file does not exist yet, create it first:
// export const MyViewSelectorsIDs = {
//   SCROLL_VIEW: 'my-view-scroll-view',
//   CONFIRM_BUTTON: 'my-view-confirm-button',
// } as const;
```

---

## Quick Reference

```bash
# Run component view tests
yarn jest -c jest.config.view.js <path> --runInBand --silent --coverage=false

# Coverage for a feature folder
yarn test:view:coverage:folder app/components/UI/MyFeature

# Lint check — required before finishing. See Rules (enforced by lint) in component-view.md.
yarn eslint <path/to/test.tsx>
```

**Key locations:**

| What                           | Where                                                          |
| ------------------------------ | -------------------------------------------------------------- |
| Engine + native mocks          | `tests/component-view/mocks.ts`                                |
| render, renderScreenWithRoutes | `tests/component-view/render.tsx`                              |
| StateFixtureBuilder            | `tests/component-view/stateFixture.ts`                         |
| HTTP API mocks (nock)          | `tests/component-view/api-mocking/` (per-feature)              |
| Feature renderers (per view)   | `tests/component-view/renderers/` (e.g. bridge, wallet)        |
| Feature presets (per view)     | `tests/component-view/presets/` (e.g. bridge, wallet)          |
| DeepPartial type               | `app/util/test/renderWithProvider`                             |
| Routes                         | `app/constants/navigation/Routes.ts`                           |
| Skill + rules                  | `.agents/skills/mms-mobile-testing/` (SKILL.md + references/component-view/) |
