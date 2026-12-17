# Appium E2E (justified Mobile device journeys)

**If and only if** the layer gate in installed `knowledge/testing-layers.md`
justifies E2E, implement new device coverage in **Appium**. Appium is the
_framework_ for justified E2E — not the default _layer_ for every journey.

Multi-screen / navigation journeys are **CV-first** when routes and state/API
can be driven in the CV framework. Controller seams belong in integration.

Live source of truth in the mobile repo (read these when details change):

- `tests/docs/appium-smoke-testing.md`
- `docs/testing/e2e-testing.md` (Appium org, cross-framework POM)
- `tests/docs/UNIFIED_E2E_ARCHITECTURE.md`
- Nearby examples under `tests/smoke-appium/<feature>/`

Bugbot in `metamask-mobile` reviews with a condensed copy of these rules in
`tests/.cursor/BUGBOT.md`. When you change a rule here, update that copy too.

## Before writing

0. **Layer gate** — Confirm CV and integration cannot cover this scenario with
   equivalent confidence. Document: why CV is insufficient, why integration is
   insufficient, and the required device/native boundary. If you cannot fill
   those three, stop and open installed `knowledge/testing-layers.md` or
   [`placement.md`](placement.md) instead of writing Appium.
1. Inspect existing Appium specs in the same feature folder. A scenario there
   that fails the layer gate migrates in this same change per
   [`placement/e2e-to-lower-layer.md`](placement/e2e-to-lower-layer.md). Do not
   add Appium coverage for behavior an in-scope spec already covers at the
   wrong layer.
2. Reuse page objects, flows, fixtures, API mocks, and tags already used there.
   Search `tests/page-objects/`, `tests/flows/`, and
   `tests/api-mocking/mock-responses/` before adding a selector, step sequence,
   or mock ([`reuse.md`](reuse.md)).
3. Prefer shared `Gestures` / `Assertions` / `Matchers` — avoid
   raw `device.*` calls and never import `AppiumMatchers`, `AppiumGestures`,
   `AppiumAssertions`, or `AppiumWebMatchers`.
4. POM methods must **not** use `try/catch`.
5. When a tap, list, toggle, or alert flakes, apply
   [Stabilize interactions](#stabilize-interactions) in the shared page object
   or flow.

## Layout

|          | Appium smoke                                                  |
| -------- | ------------------------------------------------------------- |
| Specs    | `tests/smoke-appium/<feature>/*.spec.ts`                      |
| Runner   | Playwright (`tests/playwright.smoke-appium.config.ts`)        |
| Commands | `yarn appium-smoke:ios` / `yarn appium-smoke:android`         |
| Build    | **main-e2e release** with `HAS_TEST_OVERRIDES=true`           |
| Tags     | Same `tests/tags.js` helpers; filter with Playwright `--grep` |

Place new coverage under `tests/smoke-appium/`.

## Spec template

```typescript
import { test as appiumTest } from "../../framework/fixtures/playwright/index.js";
import { SmokeAccounts } from "../../tags.js";
import { withFixtures } from "../../framework/fixtures/FixtureHelper"; // or feature helper
import FixtureBuilder from "../../framework/fixtures/FixtureBuilder";
import { loginToAppPlaywright } from "../../flows/wallet.flow";
import { Assertions } from "../../framework";
import SomePage from "../../page-objects/...";

appiumTest.describe(SmokeAccounts("My feature"), () => {
  appiumTest(
    "does the thing",
    async ({ driver: _driver, currentDeviceDetails }) => {
      await withFixtures(
        {
          fixture: new FixtureBuilder().build(),
          restartDevice: true,
          currentDeviceDetails,
        },
        async () => {
          await loginToAppPlaywright({ scenarioType: "e2e" });
          await SomePage.tapSomething();
          await Assertions.expectElementToBeVisible(SomePage.result, {
            description: "result should be visible",
          });
        },
      );
    },
  );
});
```

Required Appium patterns:

- `import { test as appiumTest }` from Playwright fixture index
- `{ driver: _driver, currentDeviceDetails }` fixture args
- Pass `currentDeviceDetails` into `withFixtures`
- `loginToAppPlaywright(...)` for login
- No raw `device.*` APIs

Always check nearby specs for the exact imports used in that feature (some use
identity/`withIdentityFixtures` helpers).

## Platform differences in page objects

`Gestures`, `Assertions`, and common `Matchers` methods work on both platforms.
Prefer them.

When selectors or flows must differ by platform, use the least branching that
works:

| Need                               | API                                                                                           |
| ---------------------------------- | --------------------------------------------------------------------------------------------- |
| Same selector on both platforms    | The same `Matchers` call, or a plain `resolve({ testID })` / `{ text }` / `{ label }`         |
| Only the testID differs            | `resolve({ testID, iosAppiumTestID })` or `resolve({ androidAppiumTestID, iosAppiumTestID })` |
| iOS needs an XPath                 | `resolve({ androidAppiumTestID, iosAppiumXPath })`                                            |
| Different selector type            | A different `Matchers` method per platform                                                    |
| Structurally different action flow | `PlatformDetector` branching inside the page object                                           |

Only branch when the flow genuinely differs. See
`docs/testing/e2e-testing.md` and `tests/docs/UNIFIED_E2E_ARCHITECTURE.md`.

## Golden rules (Appium + shared framework)

1. Always use fixtures (`withFixtures` / feature fixture helpers) — no ad-hoc app state.
2. Always use Page Object Model — no raw selectors in specs.
3. Import framework utilities from the shared framework entrypoints used by
   neighboring specs — not one-off deep imports unless examples do.
4. Add `elemDescription` to every `Gestures.*` call and `description` to every
   `Assertions.*` call.
5. Never use `TestHelpers.delay()` / arbitrary `setTimeout` waits.
6. Use `FixtureBuilder` (or the feature’s fixture helper) for state — do not
   build prerequisites through UI when fixtures can set them.
7. Selectors live in `*.testIds.ts` (co-located) or shared selector modules.
8. Tag correctly via `tests/tags.js` and match existing feature tags.
9. Descriptive test names — no `should` prefix.
10. Spec helpers that perform UI steps belong in a **page object** (one page) or
    a **flow** (`tests/flows/*.flow.ts`) when spanning pages —
    never inline multi-step helpers in the spec.
11. Fix lint/tsc before running.
12. No `try/catch` in POM methods.

## Stabilize interactions

When the same failure hits more than one spec, change the shared page object or
flow (golden rule 10). Apply the matching pattern there. Feature timeouts and
selectors stay in the mobile repo; this section records only the reusable
mechanism.

1. **Prove the screen from a stable child.** A parent screen wrapper can exist
   while Appium reports it not visible. Wait on a visible child that
   neighboring specs already treat as ready, such as the wallet header.
   Example: `waitForWalletHomePlaywright`.
2. **Re-query after sync, then require the control to be interactive.** Wait
   for account sync or navigation to finish, then tap a freshly queried node
   with `waitForInteractive: true`. A reference taken before that wait is
   stale. Example: `waitForAccountSyncToComplete`, then
   `Gestures.waitAndTap(..., { waitForInteractive: true })`.
3. **Retry inside the shared open helper.** When the first tap no-ops while
   chrome is still settling, the flow probes, re-taps, and loops until its
   deadline. Example: `ensureAccountListOpenPlaywright`. Leave that loop in
   the flow.
4. **Scroll to prove a virtualized row.** Wait until list loading is gone.
   FlatList does not mount off-screen rows, so a bare existence check can fail
   after the data is ready. Scroll to the row with a bounded `maxScrolls`, and
   retry short passes while later rows are still merging. Example:
   `NotificationMenuView.waitForListReady`, then `waitForNotificationItem`.
5. **Read the native control value before leaving the screen.** After a Switch
   tap, poll the toggle through `Assertions` before navigating away. A tap
   that returns does not prove the value changed. Example:
   `SnapSettingsView.setEnabled`.
6. **Wait for the action's postcondition.** A confirm or dapp tap is complete
   when the destination control exists, or when the sheet control is gone.
   Retry the shared tap until that postcondition. Example:
   `FooterActions.waitForConfirmButtonGone` after the confirm tap.
7. **Assert a short-lived alert once.** Match the alert copy with one regex
   visibility query. Separate substring checks race the alert off screen.
   Example: `TestSnaps.expectDisabledSnapAlert`.

Session death, WebView/CDP, WDA, or emulator bootstrap failures belong in the
shared framework or CI helper used by the suite.

## Build and run

**Source of truth:** `tests/docs/appium-smoke-testing.md` (download, prep,
Android ABI/arm64, troubleshooting). Do not copy recipes into the skill.

Local run rules:

1. **main-e2e release** only (`HAS_TEST_OVERRIDES=true`) — not debug /
   Expo Connect-to-Metro builds.
2. Prefer **iOS** on Mac. Set `IOS_APP_PATH` (and `IOS_SIMULATOR_UDID` after
   `prepare-ios-appium-runner.mjs`) so `.e2e.env` `PREBUILT_*` debug paths lose.
3. Prefer CI artifacts via `gh run download`; warn before a local native build.
4. Run a targeted `--grep` / spec path. Do not claim green without output.

```bash
IOS_APP_PATH=build/ci-main-e2e/MetaMask.app \
IOS_SIMULATOR_UDID="$IOS_SIMULATOR_UDID" \
yarn appium-smoke:ios --grep SmokeAccounts \
  tests/smoke-appium/accounts/<spec>.spec.ts
```

## Review checklist

- [ ] Spec under `tests/smoke-appium/`
- [ ] Uses `appiumTest` + `currentDeviceDetails` + `loginToAppPlaywright`
- [ ] POM / flows only — no step helpers in the spec
- [ ] No raw `Matchers.getElementByID('…')` in specs, flows, or diagnostics helpers when a page-object getter exists
- [ ] A step sequence repeated in 2+ specs (or matching an existing flow's tail) is one flow step
- [ ] Diagnostics / probes run only behind an env flag and do not duplicate shared mock-server logging
- [ ] Shared API mocks extended in `tests/api-mocking/mock-responses/`, not re-declared per spec
- [ ] No `TestHelpers.delay()` / no raw `device.*` APIs
- [ ] Descriptions on gestures and assertions
- [ ] Flaky taps, lists, toggles, and alerts are fixed in the shared POM or flow
- [ ] Screen readiness uses a stable child when the parent wrapper is unreliable
- [ ] Presses re-query after sync or navigation and wait until interactive
- [ ] Virtualized rows are scrolled into view before they are asserted
- [ ] Toggles and sheet actions assert native value or the postcondition
- [ ] Short-lived alerts use one combined visibility assertion
- [ ] Correct smoke/regression tag
- [ ] Lint + tsc clean
- [ ] Ran locally against main-e2e (or documented why not) with real output
