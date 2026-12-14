# UI parity: proving the upgrade changed nothing the user can see or do

The bar is that the upgraded app **looks the same, behaves the same, and has no new UI/UX bugs**. A test only proves that if it records the original app's behaviour first and then compares against it. This file explains how to build that suite with the template in `assets/ui-parity/` (Playwright for Node, pinned to 1.65.1), how to make it deterministic, and how to triage failures.

## Contents
1. What the suite checks
2. Adapting the template
3. Determinism: making two runs comparable
4. Selectors that survive a PrimeFaces upgrade
5. Capturing baselines from the original app
6. Running after each hop
7. Triage: what to do with a failure
8. Checklist of journeys by component

## 1. What the suite checks

Each check catches a different kind of regression, so the suite uses all of them:

| Check | Catches | Playwright mechanism |
|---|---|---|
| Full-page screenshot per view | Layout, theme, spacing, icon and font changes | `expect(page).toHaveScreenshot()` |
| Screenshot after each interaction state | Broken dialogs, overlays, dropdown panels, table states | `toHaveScreenshot()` inside journeys |
| ARIA snapshot per view | Structural and behavioural changes that pixels hide: missing buttons, renamed labels, changed roles | `expect(locator).toMatchAriaSnapshot()` |
| Keyboard focus order per form | Tab-order regressions (a UX bug that screenshots miss) | Ids of focused elements stored as a text snapshot |
| Health: console errors, page errors, failed requests | JavaScript breakage, missing resources (themes, icons, fonts), 404 widget scripts | Listeners compared against a recorded baseline list |
| Behaviour assertions in journeys | Data no longer saved, wrong row counts, validation no longer firing | Ordinary `expect` |

## 2. Adapting the template

Copy `assets/ui-parity/` to `<project-root>/ui-parity/`, then:

1. **Fill `pages.json` with one entry per view.**
   - Find views with `find src/main/webapp -name '*.xhtml' -not -path '*/WEB-INF/*'`. Skip templates and fragments: files that only contain `ui:composition` with no `template` and are used through `ui:include`.
   - Map each file to a URL through the Faces servlet mapping that `inventory.py` reports. `*.xhtml` keeps the name. `*.jsf` and `*.faces` swap the extension. `/faces/*` adds a prefix.
   - Views that need request parameters or state get `"query"` or a `"setup"` journey instead.
2. **Authentication.**
   - If views need a login, implement `tests/auth.setup.ts`. It must read credentials from `PARITY_USER` / `PARITY_PASSWORD` environment variables and never hard-code them.
   - Its storage state is reused by the other projects.
   - Keep the config's top-level `trace: 'off'` and turn tracing on only inside the test projects, even when you rewrite or rename the setup project or the app has no login yet. A setup trace records the typed password and the session cookie, and a login is often added to the suite later.
3. **Journeys.** Write `tests/journeys.spec.ts` from the checklist in section 8, covering every component type the inventory found.
   - Prioritise in this order: screens the business depends on first, then components with `[UI]` breaking changes in the phase's range, then everything else.
   - Each journey ends in an `expect` about behaviour and takes screenshots at the visually interesting states.
4. **Masks.** Mask content that legitimately differs between runs: clocks, "last login", generated numbers, random images. Never mask something just because it differs between *versions*; that hides the regression you are looking for.
5. **Data.** Both runs must see the same data. Use a fixed seed database, a container snapshot, or the app's test profile. When data can't be frozen, mask or exclude those regions, and list them in the report as unverified areas.
6. **Check it loads.** Run `npm ci && npm run typecheck && PARITY_BASE_URL=http://localhost/ npx playwright test --list`. That proves the suite compiles and Playwright finds every test. It does not prove the selectors match the app, so don't call the suite "verified" until a baseline capture against the original app has passed. Delete `node_modules` afterwards if it isn't gitignored in the user's repo.

## 3. Determinism: making two runs comparable

A screenshot comparison is only meaningful if the *same* rendering engine draws both images. The template enforces this, and you should keep it that way:

- **The same browser build and fonts for baseline and every later run.** `run-in-container.sh` runs the suite in `mcr.microsoft.com/playwright:v1.65.1-noble`. Don't capture baselines on a laptop and compare them in CI; font hinting alone will fail every page.
- **Fixed browser settings.** Viewport 1366×900, `deviceScaleFactor` 1, locale `en-US`, timezone `UTC`, and `colorScheme` `light`. These are in `playwright.config.ts`.
- **Animations off in both places.** CSS animations are off through `animations: 'disabled'`. PrimeFaces animates overlays and dialogs with jQuery, so `stabilize()` also sets `jQuery.fx.off = true`.
- **Wait until PrimeFaces is idle, not a fixed time.** `waitForPrimeFacesIdle()` polls three conditions: `jQuery.active === 0`, an empty `PrimeFaces.ajax.Queue` where one exists, and `document.readyState`. These exist in every version from PrimeFaces 3 to 16, so the same helper works before and after. PrimeFaces 17 drops jQuery UI but keeps jQuery; re-check this before phase 5.
- **Hide the text caret** (`caret: 'hide'`, the default) so focused inputs don't blink differently.
- **Strict thresholds.** The template uses `maxDiffPixels: 0` with the default per-pixel colour `threshold` of 0.2. Inside the pinned container, identical markup renders identically.
  - If a page is flaky between two runs of the **same** build, find the cause first (an animation, lazy-loaded images, a web font loading late).
  - Loosen the threshold only for that one screenshot, with a comment explaining why.

## 4. Selectors that survive a PrimeFaces upgrade

PrimeFaces changes its generated markup between majors. Version 17 renames every `ui-*` class to `p-*`, and widget DOM structures change in 10, 11 and 16. A test pinned to those details fails because the test is fragile, not because the app regressed. Prefer these selectors, in this order:

1. **Explicit JSF ids:** `page.locator('[id="orderForm:customerTable"]')`. Use the attribute form, because `:` in a CSS `#id` selector needs escaping.
2. **Roles and accessible names:** `getByRole('button', { name: 'Save' })`.
3. **Visible text and labels:** `getByText`, `getByLabel`.

**Avoid:**
- generated ids such as `j_idt42` (they change when the page changes);
- `.ui-*` and `.p-*` classes;
- `nth-child` chains.

Opening a PrimeFaces overlay sometimes needs a widget-specific element, such as a dropdown trigger or a date picker's input. Click the component through its JSF id plus a role or text where possible. Where it isn't possible, isolate the widget-specific selector in one helper so it is fixed in one place when it changes.

If key components have no explicit id and no accessible name:
- add `id` attributes in a **separate commit before capturing baselines**;
- verify that commit is behaviour-neutral (the screenshots look the same before and after it);
- then capture baselines on top of it.

Record that commit in `baseline.json`.

## 5. Capturing baselines from the original app

1. Check out the original code with no upgrade changes. Build it, start it, and load the frozen test data.
2. `PARITY_ALLOW_BASELINE=1 PARITY_BASE_URL=http://host:port/ctx ./run-in-container.sh --update-snapshots`. This is the **only** time `--update-snapshots` is allowed. The script refuses it unless `PARITY_ALLOW_BASELINE=1` is set, so it can't happen by accident later.
3. Run the suite twice more **without** `--update-snapshots`. Both runs must pass. A baseline that doesn't reproduce against the same build is noise and would hide real regressions.
4. Fill `baseline.json`: `primefacesVersion`, `gitSha`, `idCommit`, `playwrightVersion`, `container`, `capturedAt`, `dataSnapshot` (how the data was frozen) and `unverifiedAreas`. You don't need to list errors the original app already shows. The `*.health.txt` snapshots record them at capture time, so only new ones fail later.
5. Commit the `ui-parity/` folder, including `tests/__baselines__/`, and tag it: `git tag ui-baseline-<pf-version>`.

When you hand these steps to the user as one block, write every line to run from the project root, and put each directory change in a subshell: `(cd ui-parity && PARITY_ALLOW_BASELINE=1 … ./run-in-container.sh --update-snapshots)`. A block that chains `cd` commands breaks when it is pasted, because each `cd` is relative to the one before. Read the block through once from the project root before you hand it over.

## 6. Running after each hop

```bash
PARITY_BASE_URL=http://host:port/ctx ./ui-parity/run-in-container.sh
```

The HTML report (`ui-parity/playwright-report/`) shows expected, actual and diff images side by side. Traces from failed tests and `auth/state.json` hold a live session cookie, so keep `test-results/`, `playwright-report/` and `auth/` out of git (the bundled `.gitignore` does) and never attach them to a ticket or CI artefact that others can read.

Before you write any report, check that the baselines are untouched:

```bash
git diff --stat ui-baseline-<pf-version> -- ui-parity/tests/__baselines__
```

Every baseline lives in that one folder (the config's `snapshotPathTemplate` puts screenshots, ARIA and text snapshots there), so one command checks them all.

That command must print nothing.

## 7. Triage: what to do with a failure

Classify every failing assertion and record it in `upgrade-reports/parity-report.md` with its category, cause and resolution, plus the paths to the expected, actual and diff images.

| Category | Meaning | Resolution |
|---|---|---|
| **Regression** | The upgrade changed what the user sees or can do | Fix the app: restore the old default with an attribute, CSS or config (see "Restoring the old look and behaviour" in `breaking-changes.md`), or fix the code. Re-run until it passes |
| **Unavoidable visual change** | The new PrimeFaces version renders something differently, and no attribute or reasonable CSS restores it (for example, a rewritten carousel) | Try CSS first. If it stays different, list it with images for the user's explicit acceptance. Until they accept, parity status is FAILED, not passed |
| **Accessibility improvement** | Only the ARIA snapshot differs, because new versions added roles or labels; the visuals match | List it as an improvement; it needs the user's acceptance like any other difference |
| **Test fragility** | The test relied on markup that changed (a selector, timing) while the app behaves the same | Fix the **test** (selector or wait), never the baseline image, and explain why in the report |
| **Flaky** | Fails intermittently on the same build | Find and remove the source of nondeterminism. Masking needs a stated reason |

Never classify something as fragility or flakiness to make it disappear. When in doubt, it's a regression until you show otherwise. Show the user the images.

Health failures work the same way:
- A console error that isn't in the page's baseline `*.health.txt` is a regression.
- A 404 for a theme or icon resource usually means a theme or FontAwesome dependency was removed (themes in 10 and 15, FontAwesome in 11).

## 8. Checklist of journeys by component

Cover every component type the inventory found. Here, "screenshot" means `toHaveScreenshot` on the page, or on the component when the page is long.

- **p:dataTable**
  - Initial render.
  - Sort a column (asc, then desc).
  - Filter, with the row count asserted.
  - Next page, with the paginator position checked; it defaults to the bottom only from 16.
  - Row selection and row expansion if used.
  - Lazy load: the total count is shown.
  - Editable cells: edit, save, value persisted.
  - Empty message.
- **p:dialog / confirmDialog / dialog framework:** opening, closing with the close icon and with Escape, modal overlay, and the position screenshot.
- **p:selectOneMenu / selectCheckboxMenu / autoComplete:** panel open (screenshot), choose an option, value submitted, filter typing.
- **p:calendar / p:datePicker**
  - Popup open (screenshot).
  - Pick a date, then check the input's text **format**. Locale and pattern defaults changed across versions (client-side localisation became the default in 14).
  - Min/max dates enforced.
- **p:fileUpload:** the chooser's rendered state; a small file upload succeeds; a rejected type or size produces a message (validation moved to `p:validateFile` in 14/15).
- **Forms with validation:** an empty submit shows the same messages in the same place (`p:messages` and `p:growl`), required markers shown, and the tab-order snapshot.
- **p:tabView / accordionPanel / wizard:** switch each tab (screenshot), lazy tabs load, and the wizard's next/back with validation.
- **p:menu / menubar / tieredMenu / breadcrumb / contextMenu:** submenus open (screenshot), navigation works.
- **p:tree / treeTable:** expand and collapse, selection.
- **Charts:** a screenshot of each chart once rendered. These change most in 13 and 15, so expect compensation work.
- **p:growl / messages:** a message appears after an action; position and severity styling.
- **Custom JavaScript that calls widgets** (`PF('x').show()`, `PrimeFaces.widget.*` extensions): run the exact user action that triggers it, and assert the outcome.
- **Responsive layouts:** if the app is used on small screens, add a second Playwright project with a 390×844 viewport for the key pages.
