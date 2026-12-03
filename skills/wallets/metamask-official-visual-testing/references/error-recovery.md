# Error Recovery & Troubleshooting

## Contents

- [On Failure](#on-failure)
- [Exit Codes](#exit-codes)
- [Error Codes](#error-codes)
- [Common Failures & Solutions](#common-failures--solutions)
- [Daemon Log](#daemon-log)

## On Failure

1. Read the JSON line on stdout (not stderr): `error.code` says what failed, `error.hint` what to do next, `error.retryable` whether the same command can run again unchanged.
2. Act on the exit code and `error.code` (tables below). A click, type or request timeout has `retryable: false` and says "state unknown": the action can have happened.
3. Run `mm describe-screen` (or `mm wait-for`) to see the state before you retry.
4. Capture `mm screenshot --name "debug"` for diagnosis.
5. Read what the app reported since your last mark: `mm logs --cursor <mark>` and `mm network --errors --cursor <mark>` (see [logs-and-network.md](logs-and-network.md)).
6. If the cause is not in the app, read the [daemon log](#daemon-log).

Success has no `ok` field, and `mm stop` prints plain text. For the exact JSON shape, see [Output and Errors](cli-reference.md#output-and-errors).

## Exit Codes

| Exit | Meaning                                                | Do                                                                    |
| ---- | ------------------------------------------------------ | --------------------------------------------------------------------- |
| 0    | ok                                                     |                                                                       |
| 1    | anything else (internal, tool failure, unknown code)   | Read `error.message`                                                  |
| 2    | usage or validation; nothing ran                       | Fix the command                                                       |
| 3    | no session, daemon not running, daemon connection lost | `mm launch`; after `MM_DAEMON_CONNECTION_LOST` check the screen first |
| 4    | target not found or not actionable                     | `mm describe-screen`, then re-target, scroll or dismiss the keyboard  |
| 5    | timeout (click, type, queue or request: action state unknown) | `mm describe-screen` before any retry                          |
| 6    | platform, device, Metro or Hermes not available        | Check the device, Metro and the build                                 |
| 7    | daemon version mismatch (reserved)                     |                                                                       |

## Error Codes

| Code                         | Meaning                                                                                      |
| ---------------------------- | -------------------------------------------------------------------------------------------- |
| `MM_SESSION_ALREADY_RUNNING` | Session exists — `mm cleanup` first, or launch with `--force`                                |
| `MM_NO_ACTIVE_SESSION`       | No session — `mm launch` first                                                               |
| `MM_LAUNCH_FAILED`           | Browser launch failed                                                                        |
| `MM_INVALID_INPUT`           | Invalid parameters or flag; nothing ran                                                      |
| `MM_TARGET_NOT_FOUND`        | Element not found, or a selector or testId matches several elements (strict mode violation, at once); a click without `--timeout` and `screenshot --selector` fail after 2 s, a stale ref at once — `mm describe-screen` |
| `MM_TAB_NOT_FOUND`           | Tab not found                                                                                |
| `MM_CLICK_FAILED`            | Click failed (post-find)                                                                     |
| `MM_CLICK_TIMEOUT`           | Click timed out; state unknown; the message ends with Playwright's last step — `mm describe-screen` before retrying |
| `MM_TYPE_FAILED`             | Type failed (post-find); also when the target is not an input, textarea, select or contenteditable, e.g. a button: `locator.isEditable: Element is not an <input>…`, not `MM_ELEMENT_NOT_EDITABLE` |
| `MM_TYPE_TIMEOUT`            | The field did not appear or `fill()` hung; state unknown                                     |
| `MM_ELEMENT_NOT_EDITABLE`    | Type target is read-only or disabled (browser, fails at once)                                |
| `MM_GETTEXT_FAILED`          | `get-text` failed (element detached) — re-target                                             |
| `MM_GETTEXT_TIMEOUT`         | The element did not appear or `textContent()` hung; `retryable: true`                        |
| `MM_INSPECT_FAILED`          | `mm inspect` could not read the element (non-timeout)                                        |
| `MM_HOVER_FAILED`            | `mm hover` / `mm unhover` failed (non-timeout)                                               |
| `MM_VIEWPORT_FAILED`         | `mm set-viewport` / `mm reset-viewport` could not resize the page                            |
| `MM_WAIT_TIMEOUT`            | `wait-for`, `hover`, `inspect` or `scroll-to-element` timed out                              |
| `MM_NOTIFICATION_TIMEOUT`    | `wait-for-notification` timed out                                                            |
| `MM_PAGE_CLOSED`             | Page closed during interaction — normal after some confirmations; exits 3                    |
| `MM_SCREENSHOT_FAILED`       | Screenshot capture failed, for example the `--selector` element stayed hidden for `--timeout`; exits 1 |
| `MM_BATCH_TIMEOUT`           | `batchTimeoutMs` deadline exceeded                                                           |
| `MM_CONTEXT_SWITCH_BLOCKED`  | Cannot switch context during active session                                                  |
| `MM_SET_CONTEXT_FAILED`      | Context switch failed                                                                        |
| `MM_CDP_BLOCKED`             | CDP method is blocked: destructive (`Browser.close`, …) or it would stop the session's event recording (`Network.disable`, `Network.enable` with params); exits 2 |
| `MM_CDP_FAILED`              | CDP command execution failed or timed out                                                    |
| `MM_DAEMON_NOT_RUNNING`      | No daemon, or it refused the connection — `mm launch`                                        |
| `MM_DAEMON_CONNECTION_LOST`  | Connection failed after the request was sent; the action may have run — `mm describe-screen` |
| `MM_REQUEST_TIMEOUT`         | The CLI stopped waiting for the daemon; state unknown                                        |
| `MM_QUEUE_TIMEOUT`           | The daemon stopped a request with no action timeout after its 30 s queue limit; state unknown; exits 5 |
| `MM_TOOL_NOT_SUPPORTED_ON_PLATFORM` | Mobile-only tool on the browser, or the reverse; exits 6                              |
| `VALIDATION_ERROR`           | Input failed the tool schema; nothing ran                                                    |

## Common Failures & Solutions

| Symptom                                                 | Likely Cause                                                           | Solution                                                           |
| ------------------------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `MM_SESSION_ALREADY_RUNNING`                            | Previous session not cleaned                                           | `mm cleanup`, or `mm launch --force`                               |
| `MM_NO_ACTIVE_SESSION` / `MM_DAEMON_NOT_RUNNING`        | No browser or no daemon                                                | `mm launch`                                                        |
| Extension not loading                                   | Extension not built                                                    | `yarn build:test` then `mm launch`                                 |
| `EADDRINUSE` port error                                 | Orphan processes                                                       | Check `.mm-server` for ports, kill the orphaned process            |
| `MM_TARGET_NOT_FOUND` on a ref                          | Removed, re-mounted or other text since the snapshot                   | `mm describe-screen`; target by `--testid` when stable             |
| `MM_WAIT_TIMEOUT`                                       | Element did not appear                                                 | `mm describe-screen`, check the screen, increase `--timeout`       |
| `MM_TARGET_NOT_FOUND` after 2 s on a click (exit 4)      | No element matches the testId or selector (wrong or not rendered yet)  | Check `mm describe-screen`; if the screen is still loading, retry with `--timeout <ms>` |
| `MM_CLICK_TIMEOUT` / `MM_TYPE_TIMEOUT`                  | Action hung; state unknown                                             | Read `(last Playwright step: …)` in the click message: `element is not enabled`, `… intercepts pointer events` (close the overlay), `resolved to hidden` (click the label); `mm describe-screen` before retrying |
| `MM_ELEMENT_NOT_EDITABLE`                               | Field is read-only or disabled                                         | Expected when verifying a read-only field; check with `mm inspect` |
| `MM_GETTEXT_TIMEOUT`                                    | Element missing (wrong testId or not rendered yet)                     | `mm describe-screen` and re-target                                 |
| `MM_GETTEXT_FAILED`                                     | Element detached                                                       | `mm describe-screen` and re-target                                 |
| `MM_PAGE_CLOSED`                                        | Confirmation auto-closed                                               | Expected — `mm describe-screen` to find the active page            |
| `MM_CDP_BLOCKED`                                        | Destructive CDP method, or `Network.disable` / `Network.enable` with params while the session records | Use `mm network` instead; add `--fresh` only if you need that call on its own session |
| `MM_CDP_FAILED`                                         | Invalid CDP params, or `CDP call "…" timed out after <n>ms`           | Check method & params; retry with `--timeout` (max 30000)          |
| `MM_CONTEXT_SWITCH_BLOCKED`                             | Active session                                                         | `mm cleanup` before `mm set-context`                               |
| Fixtures not available                                  | Running in prod context                                                | `mm set-context e2e`                                               |
| Stale a11yRefs after navigate or reload                 | Refs not refreshed                                                     | `mm describe-screen` for fresh refs                                |
| A ref clicks the wrong element                          | After `--observe none`: a fallback `role=`/`text=` or icon-button ref  | `mm describe-screen`, or target by `--testid`                      |
| Ref click fails at once with `MM_TARGET_NOT_FOUND`      | Removed, re-mounted or changed text after the snapshot                 | Expected; `mm describe-screen` and re-target                       |
| `MM_TARGET_NOT_FOUND`: strict mode violation (exit 4)   | A fallback ref or an explicit selector/testId matches several elements; nothing was done | Target by `--testid`/`--selector`; scope it with `--within`        |
| `MM_TARGET_NOT_FOUND` after 2 s on `mm screenshot --selector` | No element matches the selector                              | Check `mm describe-screen`; if it appears later, `mm wait-for` it before the screenshot |
| `MM_QUEUE_TIMEOUT`: `The daemon stopped the request after 30000ms` (exit 5) | A command with no action timeout ran past the queue limit, for example `run-steps` without `batchTimeoutMs` whose steps take longer | `mm describe-screen` before retry; add `batchTimeoutMs` or split the batch |
| `MM_TARGET_NOT_FOUND`: `Frame not found: …` or `strict mode violation` on `--frame` (exit 4) | The `--frame` ref is not an iframe, or the testId/selector is not an iframe and holds zero or several iframes | Use the iframe's ref from `mm describe-screen`, or a selector that matches one iframe |
| `MM_INVALID_INPUT`: `frame cannot be used with a ref` (exit 2) | `--frame` plus a ref target | Drop `--frame` (`f1e*` refs point into the iframe), or target by `--testid` / `--selector` |
| `MM_REQUEST_TIMEOUT`: `request timed out after <n>ms; state unknown` (exit 5) | The daemon did not answer before the CLI's limit | `mm describe-screen` before retry; the action can have happened |

## Daemon Log

`.mm-daemon.log` at the project root records every request with its outcome and what it acted on:

```text
[2026-11-13T15:25:10.579Z] [INFO] POST /tool/click 200 ok=false code=MM_TARGET_NOT_FOUND testid=does-not-exist 2050ms
[2026-11-13T13:54:23.290Z] [INFO] POST /tool/scroll_to_element 200 ok=false code=MM_WAIT_TIMEOUT testid=row 2063ms
```

A failed tool call still answers HTTP 200 and puts the failure in the body, so the status code is not the outcome (only a schema failure logs `400 ok=false code=VALIDATION_ERROR`). Run `grep ok=false .mm-daemon.log` to list the failed calls of a run. A `run_steps` line with failed steps adds `failed=<n>/<total>` and the first failed step's code: `POST /tool/run_steps 200 ok=true failed=1/3 code=MM_WAIT_TIMEOUT …`.
