# Reuse before you write (Mobile)

Run this on every testing task, at every layer, and on every test PR review,
**including PRs that already ran placement**. It answers one question: _does
this diff add something the repo already has?_

The layer rules stay in their references. This file only covers reuse.

## Where shared code lives (metamask-mobile)

Search here before adding a new one. `rg -l "<name or testID>" <dir>` is enough.

| Need | Look in first |
| --- | --- |
| Screen selector (testID) | `ComponentName.testIds.ts` next to the component. Import the constant, never copy the string. |
| Appium element / single-screen action | `tests/page-objects/<Feature>/` |
| Multi-screen Appium sequence | `tests/flows/*.flow.ts` (e.g. `perps.flow.ts`, `predict.flow.ts`, `accounts.flow.ts`) |
| Appium app state | `tests/framework/fixtures/FixtureBuilder.ts`, feature fixtures in `tests/fixtures/` |
| Appium / Detox shared helpers | `tests/framework/` (`Gestures`, `Assertions`, `Matchers`, `Utilities`), `tests/helpers/<feature>/` |
| E2E API mock | `tests/api-mocking/mock-responses/` (index: `tests/api-mocking/api-mock-catalog.md`), `defineApiMock` in `tests/api-mocking/define-api-mock.ts`, `tests/api-mocking/helpers/mockHelpers.ts` |
| CV state | `tests/component-view/presets/<feature>.ts` and their exported fixtures (group / wallet / account IDs, names) |
| CV mount | `tests/component-view/renderers/<feature>.ts(x)`, `renderScreenWithRoutes` in `tests/component-view/render.tsx` |
| CV HTTP mock | `tests/component-view/api-mocking/<feature>.ts`, `nockHelpers.ts`, `fetchStub.ts` (`stubFetchPath`), `defaults.ts` |
| CV shared assertions | `tests/component-view/helpers/` (e.g. `findTrackedEvent` in `analytics.ts`), `tests/component-view/fixtures/` |
| Integration controller setup | `tests/integration/harnesses/` (see [`integration.md`](integration.md), "Reuse harnesses") |
| Unit module mock | `app/__mocks__/` (e.g. `rive-app-react-native.tsx`), `app/util/test/` (`renderWithProvider.tsx`, `mockNativeStackNavigator.tsx`, ...) |
| App util the test re-implements | The feature's `utils/` and `hooks/` folders (e.g. `withTimeout` in `app/util/notifications/methods/common.ts`) |

## Checklist (author)

- [ ] **No copied blocks.** Setup, mocks, selectors, steps, or logic repeated
      across tests or files are moved into the existing helper, or into a new local
      helper or `it.each` / `itEach` row when no shared helper exists. See _Local
      helper pattern_ in [`component-view/writing-tests.md`](component-view/writing-tests.md)
      and _Parameterized Tests_ in [`unit.md`](unit.md).
- [ ] **No re-implementation.** Nothing in the diff rebuilds an existing page
      object, flow, fixture, preset, renderer, API mock, `__mocks__` module, or app
      util. If the existing one is missing a variant, extend it (add a getter, a
      preset option, a `__set…` mock setter) instead of forking it.
- [ ] **One way to mount a screen.** A new CV file for a screen uses that
      screen's renderer. If two PRs add renderers for one screen, align them before
      either merges.
- [ ] **No copied preset data.** Use the IDs and names the preset or fixture
      exposes (e.g. `fixture.groups.importedAccount.id` / `.metadata.name`), not
      literal copies.
- [ ] **No workarounds from another layer.** Do not port a fix that only
      exists for a different runtime. Example: renaming an account to avoid
      Appium's substring match is unnecessary in RNTL, where `getAllByText` matches
      exactly.
- [ ] **Page-object getters everywhere.** Specs, flows, _and diagnostics
      helpers_ use page-object getters, not `Matchers.getElementByID('raw-id')`. A
      testID change must only need a page-object edit.
- [ ] **Diagnostics are opt-in and not doubled.** Extra probes or logging run
      only behind an env flag, so CI does not pay extra Appium round trips on every
      retry. Do not add per-handler counters for something the shared mock server
      or framework already logs.
- [ ] **Skip trivial repetition.** Two short lines, or a repeat whose helper
      would hide what the test is checking, can stay.

## Moving a test to another layer

When a PR adds coverage at a better layer (usually unit → CV, Appium → CV),
**delete the old assertion in the same PR**, plus any helper that only it
used (e.g. a `buildXState` builder with no other callers). Keeping both means
two tests pin one behavior. First do the assert-parity check in
[`placement/unit-cv-overlap.md`](placement/unit-cv-overlap.md). Keep the old
test only when it asserts something the new one cannot, and say why in the PR.

## Review pass (reviewer)

1. Run the author checklist against the **diff**, not the whole file.
2. Name the existing helper with its path in each suggestion. "Extract a
   helper" without a target is not actionable.
3. Check the suggestion against the PR's purpose before posting. Example: do
   not suggest nock when the PR exists because nock does not intercept global
   `fetch`.
4. Check cross-PR references. A comment, import, or renderer that only exists on
   another open PR's branch dangles if this PR merges first. Say which PR should
   merge first.
5. Do not repeat a point another reviewer or bot already raised.
