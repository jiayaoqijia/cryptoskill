# MM CLI Command Reference for Mobile (iOS and Android)

Command reference for the prod-only MetaMask Mobile consumer. The generic core CLI exposes commands for multiple consumers; availability here is determined by the mobile platform driver and session manager. Platform differences are marked iOS or Android.

## Contents

- [Syntax Rules](#syntax-rules)
- [Global Options](#global-options)
- [Lifecycle](#lifecycle)
- [Destructive Launch Flags](#destructive-launch-flags)
- [Installed State](#installed-state)
- [Interaction](#interaction)
- [Discovery](#discovery)
- [Batching](#batching)
- [Hermes CDP](#hermes-cdp)
- [Session Events](#session-events)
- [Device Selection](#device-selection)
- [Not Available on Mobile](#not-available-on-mobile)

## Syntax Rules

Flag names and argument positions are exact. Mistyped interaction flags may be parsed as literal targets and eventually time out.

### Use exact lowercase interaction flags

```bash
# Correct
mm click --testid unlock-submit
mm type --testid unlock-password "<wallet password>"

# Incorrect
mm click --testId unlock-submit
mm click --test-id unlock-submit
```

The shared CLI parses `--testid`, `--selector`, `--timeout`, and `--within`, but the mobile driver only supports `--testid` (and positional a11y refs). `--selector` and `--within` are accepted by the parser and then **rejected at runtime by the mobile driver** — see [Targeting on mobile](#targeting-on-mobile).

### Accessibility references are positional

```bash
# Correct
mm click e5
mm type e2 "text"

# Incorrect: there is no --ref flag
mm click --ref e5
```

Use exactly one targeting method per command: a positional accessibility reference or `--testid`.

| Goal | Correct syntax |
| --- | --- |
| Click by test ID | `mm click --testid X` |
| Click by accessibility reference | `mm click e5` |
| Type by test ID | `mm type --testid X "text"` |
| Type by accessibility reference | `mm type e2 "text"` |

### Targeting on mobile

- **Supported:** `--testid <id>` and positional a11y refs (`e1`, `e2`, ...).
- **Not supported:** `--selector <css>` throws `CSS selectors are not supported on mobile`. `--within <scope>` throws `Scoped element search (within) is not supported on mobile`. The parser accepts both flags, but the mobile driver rejects them at runtime.
- **A test ID or ref matches the whole identifier, case-sensitively.** `--testid` matches the iOS accessibility identifier or the whole Android `resource-id` (`io.metamask:id/action_bar_root`); a ref matches its node's whole test ID, label or text. A prefix (`--testid account-pick`) or another case (`ACCOUNT-PICKER`) finds nothing, and the command fails after its timeout instead of acting on a longer ID that contains the value. There is no `--within` scoping fallback on mobile.
- **`--testid` is lowercase.** `--testId` is not recognized as a flag and its value is treated as a positional target.

## Global Options

These flags work with every command and can appear anywhere in the command line.

| Flag | Description |
| --- | --- |
| `--project <path>` | Target a specific project directory. Overrides `MM_PROJECT` and git-based discovery |
| `--observe <none\|diff\|full>` | Observation returned after the call. Default: `diff` for mutating commands and `run-steps`, `none` for reads, discovery and `cdp` |
| `--pretty` | Indent JSON output. Default: one line per result when stdout is not a terminal, indented on a terminal. `MM_PRETTY=1` / `0` sets the default |

| `--observe` level | Response |
| --- | --- |
| `none` | No `observations`. Fastest. Refs are **not** refreshed: run `mm describe-screen` before you use refs again |
| `diff` | Only what changed since the previous observation |
| `full` | The whole compacted screen (`a11y` + `testIds`). Becomes the new diff baseline |

Observations contain `testIds`, `a11y` and, when the device read had a problem, `warnings`; no app state. `describe-screen` and `accessibility-snapshot` carry the same top-level `warnings` (`ax-tree-fallback(…)` or `ax-tree-truncated(…)` on iOS, each followed by what to do): the tree is partial, see [`warnings`](../repos/metamask-mobile.md#2-observe-before-acting). The mobile a11y tree is flat: layout-only nodes, the status bar, the navigation bar and the Expo dev-launcher "Tools" button are filtered out (the button is still drawn, and can cover a target). The Android soft keyboard is not: while it is open, its `com.google.android.inputmethod.latin:id/*` IDs appear.

A mobile ref of a node with a test ID, label or text that no other node shares is resolved again at action time by that identity. Two kinds of ref only work with `mm click`: refs of nodes with no test ID, label or text, and refs marked `"ambiguous": true` (another node has the same test ID, or the same label or text and type). `mm click` taps the listed element at its `bounds`, and the result's `target` ends in ` (bounds)`. If the element is no longer at those bounds, the click fails with `MM_TARGET_NOT_FOUND` and taps nothing: run `describe-screen` again. `type`, `wait-for`, `get-text`, `scroll-to-element` and `long-press` refuse such a ref with `MM_TARGET_NOT_FOUND` (exit 4) and send nothing to the device; the `hint` says what to use instead (a unique `--testid`, `mm click <ref>`, or `mm tap-coordinates <x> <y>`).

After a mutating call, an observation that takes longer than 8 s does not fail the call: it is `{"timedOut": true}` with no tree and does not replace the diff baseline. Run `describe-screen` before you use refs.

Every tool, `launch` and `cleanup` response includes `meta.timing` (`queueMs`, `toolMs`, `observationMs`, `totalMs`).

### Failure output

A successful result has no `ok` field. A failed command prints **one JSON line on stdout** and exits non-zero:

```json
{"ok":false,"error":{"code":"MM_CLICK_FAILED","message":"Operation failed: Timed out waiting for element: {\"identifier\":\"does-not-exist\"} (2000ms)","retryable":false},"meta":{"timing":{…}}}
```

Branch on `error.code` or the exit code, never on the message text. `error.retryable` is always present and is `true` only when the same command can be re-run unchanged (reads and waits, never a click, type or request timeout, whose action state is unknown). `meta` is present when the daemon answered, so the CLI has no `meta` for a request it rejected before sending (a usage error, exit 2) or for a missing daemon (exit 3); a daemon-side schema `VALIDATION_ERROR` does have `meta`. stderr carries human logs only.

| Exit | Meaning |
| --- | --- |
| 1 | anything else (internal error, tool failure, unknown `MM_*` code) |
| 2 | usage or validation; nothing ran |
| 3 | no session, daemon not running, daemon connection lost |
| 4 | target not found or not actionable |
| 5 | timeout (click, type, queue and request timeouts: state unknown) |
| 6 | platform, device, Metro or Hermes not available |

Exit 0 is success. Exit 7 is reserved for a daemon version mismatch. An unknown command, or a bad `launch` value such as `--platform foo`, exits 2 with `MM_INVALID_INPUT` before any daemon starts. A numeric flag whose value is not an integer also exits 2 (`--timeout expects an integer, got "abc"`), but only once a daemon runs; with no daemon, that command exits 3 (`MM_DAEMON_NOT_RUNNING`).

`mm stop` is the exception: it prints plain text, not JSON (`Daemon stopped (was PID <pid> on port <port>).`). With no daemon it prints `No daemon is running.` on stderr and exits 0. See [error-recovery.md](error-recovery.md#reading-a-failure) for recovery per code.

Run `mm` as `node_modules/.bin/mm` from the repository root; see [Prerequisites](../SKILL.md#prerequisites).

## Lifecycle

| Command | Description |
| --- | --- |
| `mm launch [options]` | Start the daemon and launch an iOS or Android session using the installed app state |
| `mm cleanup` | Close the app and clear the active session |
| `mm cleanup --shutdown` | Clean up the session and stop the daemon |
| `mm status` | Show daemon and session status. With no daemon it exits 3 with `MM_DAEMON_NOT_RUNNING` |
| `mm stop [--force]` | Stop the daemon; `--force` also clears stale daemon state. Prints plain text, not JSON |
| `mm serve [--background]` | Start the daemon without launching a session |

### Supported launch flags

The locally installed core CLI parser exposes these launch flags that are meaningful for this consumer:

| Flag | Description |
| --- | --- |
| `--platform ios\|android` | Select the platform. Omitted means iOS; only an explicit `--platform android` uses Android |
| `--device-id <UDID \| emulator-NNNN>` | iOS: a Simulator UDID. Android: an `emulator-<port>` serial (physical devices are rejected) |
| `--app-bundle <path>` | iOS only: install a specific `.app` bundle before launching (for example `ios/build/MetaMask.app`). Required before any destructive flag. Android rejects it with `MM_INVALID_CONFIG` |
| `--metro-port <port>` | Attach to a running Metro bundler on the given port. Equivalent to `MM_METRO_PORT`; the flag wins when both are set |
| `--force` | Replace an existing active session |

Session metadata is written to `test-artifacts/<sessionId>/session.json`. `MM_ARTIFACTS_DIR=<dir>` moves it to `<dir>/<sessionId>/session.json`: the daemon reads the variable when it starts, so set it before `mm launch` starts the daemon. On mobile it moves `session.json` only — `mm screenshot` keeps writing into device-mcp's own temporary directory.

Launch timeout is 120 seconds. The project CLI does not build MetaMask. Install the intended app on the device before launching, or (iOS) pass `--app-bundle <path>` to install a specific build.

The `launch` result has `sessionId`, `extensionId` (the bundle ID / package), `state` and `observations`. `state` can include `isUnlocked`, and the result can include a generic `prerequisites` list written for the extension ("Use the extension UI…"). Do not rely on them; identify the screen from `observations` or `describe-screen`.

The destructive flags `--reinstall`, `--reset-app-data`, and `--allow-fox-code-mismatch` are also parsed but guarded — see [Destructive Launch Flags](#destructive-launch-flags). For command-line Metro attachment, use `--metro-port <port>` or the `MM_METRO_PORT` environment variable as documented below.

## Destructive Launch Flags

iOS only. These flags replace the installed app and destroy the wallet state it holds, so this prod-only consumer guards them. Do not use them on a wallet you need to preserve. Android rejects all of them, and `--app-bundle`, with `MM_INVALID_CONFIG` (`Android reuses the installed io.metamask app`).

| Flag | Description |
| --- | --- |
| `--reinstall` | Uninstall and reinstall the app before launching. Rejected unless `--app-bundle` is also supplied |
| `--reset-app-data` | Clear the app container/wallet state before launching. Rejected unless `--app-bundle` is also supplied |
| `--allow-fox-code-mismatch` | Bypass the app-identity guard so a bundle with a different `fox_code` can be installed. May make existing wallet/keychain data unreadable |

Guardrails enforced at launch:

- `--reinstall` and `--reset-app-data` are rejected unless `--app-bundle` is also supplied, because the installed app is otherwise the only copy and would be destroyed by the uninstall step. The rejection surfaces as `MM_INVALID_CONFIG`.
- Installing a bundle whose `fox_code` differs from the installed app is rejected (`MM_INVALID_CONFIG`) unless `--reinstall` or `--allow-fox-code-mismatch` is passed.
- A warning is printed to stderr whenever a destructive flag is honored.

```bash
# Replace the installed app with a local build, discarding wallet state
mm launch --app-bundle ios/build/MetaMask.app --reinstall
```

## Installed State

`mm launch` opens the MetaMask app already installed on the selected simulator or emulator and preserves its current wallet state. The workflow does not guarantee:

- an onboarding or unlocked screen
- a password
- a particular account, network, token, or balance

Always run `mm describe-screen` and inspect the current app before interacting. Obtain credentials from the user or approved environment rather than assuming them.

The generic core package may display environment-selection and test-state commands because it supports other consumers. This mobile consumer always reports prod, cannot switch environments, and does not provide local test-state capabilities. Do not use those generic commands in a mobile visual-testing flow.

## Interaction

| Command | Description |
| --- | --- |
| `mm click <ref>` | Click by accessibility reference or test ID |
| `mm type <ref> <text>` | Clear and type into an editable element. `""` clears it and exits 0 with `textLength: 0` |
| `mm get-text <ref>` | Read an element's text |
| `mm wait-for <ref>` | Wait for an element to become visible |
| `mm scroll-to-element <ref>` | Swipe until the element is inside the viewport |

`click`, `type`, `get-text` and `wait-for` accept:

- `--timeout <ms>`: one deadline for visibility and action
- `--testid <id>`: target by test ID

Timeouts form one budget: the action gets `--timeout` (default 15 s), the daemon queue adds the 8 s observation and a margin, and the CLI waits longer than the queue (32 s for a default click; 187 s on Mobile for tools without an action timeout, because the Mobile daemon allows 180 s per request). Without `--timeout`, a mobile click on a missing target still fails after the 15 s default (`MM_CLICK_FAILED`, exit 4).

`mm click` also accepts `--dismiss-keyboard`: when the keyboard covers the target, the driver closes it and taps once more, and the result has `keyboardDismissed: true`:

```bash
mm click --testid log-in-button --dismiss-keyboard
# {"clicked":true,"target":"testId:log-in-button","keyboardDismissed":true,"screenChanged":true,"observations":{…}}
```

On mobile a `click` result is `{"clicked":true,"target":"testId:…"}`. With an observation (any level except `--observe none`, and when there is an earlier screen to compare with) it also has `screenChanged`: `false` means the screen looks the same as before the click.

Before the tap, iOS and Android hit-test the tap point. When another element covers it (keyboard, sheet, overlay, the Expo "Tools" button of dev builds) nothing is tapped and the click fails with `MM_TARGET_OBSCURED` (exit 4); the message names the cover, for example `… covered at (937, 1903) by the keyboard: android.widget.TextView`. A target outside the screen fails with `MM_TARGET_NOT_VISIBLE`. `screenChanged: true` does not prove navigation (press feedback counts as a change): check the new screen's test ID, and on Android `mm wait-for` it after a first visit to a slow tab.

`mm dismiss-keyboard` closes the keyboard and returns `{"dismissed":true}`. On Android it checks that the keyboard is gone and fails with `MM_DEVICE_ACTION_FAILED` (exit 6) when it is still shown.

`--selector` and `--within` are parsed but rejected by the mobile driver (see [Targeting on mobile](#targeting-on-mobile)). To disambiguate duplicate targets, use a unique test ID or the exact element's fresh a11y ref — there is no scoped-search fallback on mobile.

### `mm scroll-to-element <ref>`

Swipes until the element is inside the viewport. React Native keeps off-screen rows in the accessibility tree, so this checks the element's frame, not the tree.

| Flag | Description |
| --- | --- |
| `--direction auto\|down\|up` | Content direction; see the note below. Default `auto` |
| `--maxAttempts <n>` | Maximum swipes, 1–50. Default 10; a 10-swipe failure takes about 13–17 s, so set a lower value to bound it |
| `--timeout <ms>` | Browser only; on mobile the call is bounded by `--maxAttempts`, so a timeout does not shorten the wait |

```bash
mm scroll-to-element --testid homepage-section-title-tokens
mm scroll-to-element --testid import-token-button --direction down
```

Success returns the swipes, the viewport flag and the element's frame:

```json
{"scrolled":true,"target":"testId:homepage-section-title-tokens","swipes":2,"inViewport":true,"bounds":{"width":402,"x":0,"y":401.66666666666663,"height":44},"observations":{…}}
```

Failures carry no observations: `MM_TARGET_NOT_VISIBLE` (found, still outside the viewport after the allowed swipes or at the end of the list) or `MM_TARGET_NOT_FOUND` (never in the tree). A target present in one snapshot can be unmounted later by a conditionally rendered section, so re-check with `describe-screen` after a `MM_TARGET_NOT_FOUND`.

`--direction` is the **content** direction: `down` reveals content below. This is the opposite of the finger direction used by `mm device-swipe`. `auto` picks the direction from the element's position, and turns around once when the screen stops changing before the element is found; an explicit `up`/`down` never turns around.

## Discovery

| Command | Description |
| --- | --- |
| `mm describe-screen` | Return the current screen, the test IDs (`testIds.items`), the accessibility tree with refs (`a11y.nodes`), and the partial mobile `state` (`source: "stub"`). A test ID with `visible: false` is in the tree but off screen |
| `mm screenshot [--name <name>]` | Capture the current device screen. The returned `path` is a file in device-mcp's temporary directory (`…/T/device-mcp-XXXX/screenshot-<hex>.png`): on mobile `--name` is not reflected in the path, and `MM_ARTIFACTS_DIR` does not move it |
| `mm accessibility-snapshot` | Return a trimmed accessibility tree (the shared `--root <selector>` flag is ignored on mobile; the full tree is always returned) |
| `mm list-testids [--limit <n>]` | List the test IDs in the tree (`items`); `visible: false` means in the tree but off screen |
| `mm get-state` | Return a partial app-state snapshot: `isLoaded`, `extensionId` (the bundle ID / package) and `source: "stub"`. There is no `currentScreen`, and wallet fields (unlock, account, network, balance) are omitted, not guessed. Identify the screen from `describe-screen` test IDs (for example `login-password-input` = unlock, `account-picker` = wallet home) |
| `mm get-context` | Report the static prod environment and available mobile capabilities |

`visible` follows the tap rule on both platforms: `true` only when the element's frame overlaps the screen with a positive area. Android gives off-screen rows a zero height, so they are `visible: false`. Call `scroll-to-element` before you tap one.

Mutating tools (`click`, `type`, ...) and `run-steps` return observations with fresh references, as a compact diff from the prior observation by default. Reads, discovery commands and `cdp` return no observation. Use `describe-screen` whenever a complete tree or refreshed baseline is needed.

Only mutating and batch calls wait for animations before they observe. To get a settled screen after an action, let the action observe (`--observe full`) instead of running a read afterwards.

## Batching

### `mm run-steps '<json>'`

The argument must be a JSON object containing a `steps` array:

```bash
mm run-steps '{"steps":[
  {"tool":"click","args":{"a11yRef":"e3"}},
  {"tool":"wait_for","args":{"testId":"home-screen","timeoutMs":10000}}
]}'
```

| Parameter | Description |
| --- | --- |
| `steps` | Required array of `{tool, args}` objects |
| `stopOnError` | Stop after the first failure; defaults to `false` (remaining steps still run). Set `true` to abort on the first error |
| `observe` | `none`, `diff` (default) or `full`: the observation collected after the batch. Check `summary.ok` to react to failures |
| `batchTimeoutMs` | Overall deadline, 1000–30000 ms, checked between steps: the running step finishes with its own timeout, then the remaining steps are skipped (`summary.skipped`) and partial results come back. The CLI and the daemon wait for the deadline plus the slowest step |

`ref` is shorthand for `a11yRef` in every target step (`click`, `type`, `wait_for`, `get_text`, `scroll_to_element`, `long_press`), for example `{"tool":"get_text","args":{"ref":"e14"}}`.

Each step is independently checked for mobile platform support. Do not put browser-only commands in a mobile batch.

## Hermes CDP

### `mm cdp <method> [params-json] [flags]`

On mobile, `cdp` connects to the Hermes runtime through Metro's inspector proxy. It does not expose browser DOM, Page, or Network domains.

```bash
mm cdp Runtime.evaluate '{"expression":"JSON.stringify(globalThis.__DEV__)"}'
mm cdp Runtime.evaluate '{"expression":"1+1","returnByValue":true}' --timeout 30000
```

| Flag | Description |
| --- | --- |
| `--timeout <ms>` | Per-command timeout, 1000–30000 ms (default 30000) |
| `--metro-port <port>` | Use this Metro port for this call only, instead of the session's |
| `--app-id <id>` | Use this app identity for this call only (`io.metamask.MetaMask` on iOS, `io.metamask` on Android) |
| `--target hermes\|android-webview` | `hermes` (default): the React Native runtime. `android-webview`: a debuggable in-app WebView (Android only, not validated) |

`cdp` uses the Metro port of the session: the launch `--metro-port <port>`, else the port the launch resolved from `MM_METRO_PORT`, else `HERMES_METRO_PORT`, else 8081. The session keeps one Hermes connection: the first call connects, so it can take a bit longer, and later calls reuse it. A call with `--metro-port` or `--app-id` uses a one-shot connection and leaves the session's connection alone. A failure names the port: `MM_CDP_FAILED` (exit 1), `[HERMES_CONNECTION_FAILED] Hermes CDP connection failed: fetch failed (Metro port 8099)`.

### `mm hermes-targets [flags]`

Read-only, mobile-only. Lists and diagnoses the debuggable React Native Hermes targets Metro exposes, reporting which target would be chosen or why selection is ambiguous. Use it to confirm Metro is running, the app is registered, and to discover the real app identity.

| Flag | Description |
| --- | --- |
| `--all` | List every discovered target instead of only the selected one |
| `--metro-port <port>` | Override the session's Metro port for this call |
| `--app-id <id>` | Require a matching app identity for target selection |

The report also has `sessionMetroPort` (the launch port), `connected` (`true` once a `cdp` call opened the session's connection), `pinnedDeviceId` and the session `deviceId`.

The driver verifies app identity and device pinning before executing commands.

Start Metro attachment before runtime inspection, using either the `--metro-port` flag or the `MM_METRO_PORT` environment variable (the flag wins when both are set):

```bash
yarn watch:clean
mm launch --metro-port 8081

# Equivalent, still supported
MM_METRO_PORT=8081 mm launch
```

On Node 20, add `NODE_OPTIONS="--experimental-websocket"` when launching. `mm cdp` returns no observation by default. After runtime mutation, add `--observe full` or run `mm describe-screen` to resynchronize observations.

## Session Events

A Metro-attached dev build session records the app's Hermes console from `mm launch` on. `mm network` is browser only (`MM_TOOL_NOT_SUPPORTED_ON_PLATFORM`).

| Command | Description |
| --- | --- |
| `mm events mark` | `{ cursor, summary }`: the current cursor. Take it at the start of a flow |
| `mm events clear [--kind console]` | Empty the buffer; the cursor keeps counting |
| `mm logs [--cursor <n> \| --since <iso\|epoch-ms>] [--limit <n>] [--grep <regex>]` | Console records since the cursor, oldest first: `{ records, cursor, hasMore, gap, summary }`. Read again with the returned `cursor` while `hasMore` |
| `mm logs configure --levels <error,warning,info,log,debug>` | Levels recorded from now on, for this session (default `error`; `warn` is accepted as `warning`) |

A record is `{ seq, t, target: { kind: "hermes", id, url: "" }, level, text, location? }`. Uncaught JS errors have `"uncaught": true`, and `"fatal": true` when React Native reported them as fatal (the app's handler can still recover). `text` is cut at 2000 characters; URLs, JWTs, `Bearer` values and sensitive property names in objects are redacted, other secrets in free text are not. `gap: true` means records after the cursor were dropped, or the cursor is from an earlier session. Recording continues across JS reloads; `summary.captureErrors` counts lost Hermes connections, during which records can be missing. `mm cdp Runtime.disable` is refused with `MM_CDP_BLOCKED` (exit 2). Native crashes and native logs are not recorded: use `mm device-logs`.

## Device Selection

iOS Simulator:

```bash
xcrun simctl list devices
xcrun simctl boot <UDID>
mm launch --device-id <UDID>
```

Android emulator:

```bash
adb devices                                        # one emulator-NNNN in state `device`
adb -s emulator-5554 shell getprop sys.boot_completed   # 1
mm launch --platform android --device-id emulator-5554 --metro-port 8081
```

Without `--device-id`, Android launch needs exactly one online emulator. With `--metro-port`, launch creates `adb reverse tcp:<port> tcp:<port>` when it is missing and removes only that mapping on cleanup; a conflicting mapping fails the launch. The workflow never starts or stops an emulator.

Prefer one booted device and one Metro process per worktree, especially during Hermes inspection.

## Not Available on Mobile

The core CLI is shared across consumers, so its help lists commands that this prod-only mobile consumer does not support. Two groups are unavailable here: browser-only commands, and e2e-context commands (fixtures, seeding, environment switching). Do not use any of these in a mobile visual-testing flow.

### Browser-only

These commands are gated off mobile sessions and fail cleanly with `MM_TOOL_NOT_SUPPORTED_ON_PLATFORM` (exit 6), for example `Tool "inspect" is not supported on ios platform`.

| Command | Mobile behavior or alternative |
| --- | --- |
| `mm navigate <url>` | Navigate through visible UI elements |
| `mm navigate-home` / `navigate-settings` | Gated as `navigate`; click the Wallet or Settings control in the UI |
| `mm reload` | There is no page to reload; use a UI action or `mm launch` |
| `mm inspect <ref>` | Element attributes and computed styles are browser-only; use `mm cdp` on the Hermes runtime if you need values |
| `mm hover <ref>` / `unhover` | No hover on touch; tap the element |
| `mm set-viewport <width> <height>` / `reset-viewport` | The device screen size is fixed; launch on a different `--device-id` instead |
| `mm switch-to-tab` / `close-tab` | Browser tabs do not exist in the mobile session |
| `mm wait-for-notification` | Browser notification-page command |
| `mm clipboard` | Browser command; use `mm device-clipboard` for the device clipboard |
| `mm mock-network` | Browser-only network interception |
| `mm network` | Browser-only request log; on mobile use the fetch interceptor in [runtime-monitoring.md](runtime-monitoring.md) |
| `mm build` | No mobile build capability; build and install separately |

### E2E-context only (not applicable to prod-only mobile)

This consumer always reports the static `prod` environment and provides no local test infrastructure, so these commands are meaningless here even though the shared CLI still lists them.

| Command | Mobile behavior or alternative |
| --- | --- |
| `mm set-context` | Environment switching is unavailable; the mobile consumer is always `prod` |
| `mm seed-contract` | Contract seeding needs the e2e chain, which this consumer does not run |
| `mm seed-contracts` | Contract seeding needs the e2e chain, which this consumer does not run |
| `mm get-contract-address` | Depends on seeded e2e contracts that do not exist here |
| `mm list-contracts` | Depends on seeded e2e contracts that do not exist here |

`mm get-context` is available and always reports the static `prod` environment plus the mobile capabilities on offer.

`mm cdp` and `mm hermes-targets` are available for Metro-attached mobile development sessions.
