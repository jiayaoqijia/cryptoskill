---
name: recover-from-error
description: >
  Triage repeated keel_* tool failures: capture the errors, read keel_account_status and
  keel_connection_check, classify by the error's code (auth, scope, quota, sync,
  validation rule, handoff), and propose one specific next step. Use when the
  user says "this keeps failing", "what's wrong", "debug this", or pastes an
  error. Not for a single failure — the originating tool's error already says
  what to do.
tools:
  - keel_account_status
  - keel_connection_check
  - keel_help
  - keel_feedback
  - keel_auth_login
references:
  - step: 4
    topic: "rule:<CODE>"
    why: "the lesson behind a validation issue code"
  - step: 4
    topic: mistakes
    why: "structural mistakes that validate but do not work (zero trades, wrong polarity)"
  - step: 4
    topic: universe_selection
    why: "Universe selectors and resolved semantics behind EMPTY_UNIVERSE / unknown-symbol errors"
level1:
  description: >
    Use when a Keel call keeps failing or being refused, or the person pastes
    a Keel error or asks "what's wrong?"; and when the person states a standing
    rule for every later Keel run (its costs, period, coins or report) or asks
    what Keel has kept about how they work. Covers each refusal's code and fix,
    the connection and account checks, and keeping those rules as preferences
    where Keel keeps them. Not for a single refusal whose answer already names
    its fix.
  references:
    - step: 0
      topic: "rule:<CODE>"
      why: "the lesson behind a validation issue code"
    - step: 0
      topic: mistakes
      why: "structural mistakes that validate but do not work"
---

# Method

<!-- level1: off -->

## Step 1 — Capture the last three errors

From the tool history: tool names, the `code` (envelope code or validation
issue code), the `message`, and the arguments. Fresh session and nothing
visible → the most recent error is the person's; its exact text is what
the next steps read.

## Step 2 — `keel_account_status`

Auth state and identity, API URL, the toolsets and tools visible right now,
remaining plan quota, cross-surface hints. Most "keeps failing" sessions are
one of: not authenticated, a tool outside the active toolsets, the wrong
account context, or an exhausted quota — all visible here.

## Step 3 — `keel_connection_check` when status looks clean

One read-only check of auth, API reachability, and the active tool surface;
it exits non-zero on any failed check. Quote what it names in prose, not raw
JSON.

## Step 4 — Classify by code and apply the documented fix

- **Validation issue code** (`TYPE_MISMATCH`, `UNKNOWN_COMPONENT`,
  `SLOT_REF_NOT_FOUND`, `LOADER_TIMEFRAME_UNBOUND`, …) →
  `keel_help(topic="rule:<CODE>")` for the lesson; the issue's `suggestion`
  and `location` say what and where. `UNKNOWN_COMPONENT` is a search-then-edit,
  never a delete.
- **A strategy that validates but trades zero / the wrong way** → the
  `mistakes` reference (binary signals re-normalized, polarity, a rule above
  TradeManager).
- **401 / 403, `authenticated: false`** → sign in again through whatever
  connected you: on the hosted endpoint, the client's own connect / reconnect.
  <!-- profile: full -->
  On the CLI / local MCP, `keel_auth_login` (`keel auth login`; headless:
  `keel auth login --key <token>`). Config lives in `~/.keel/config.yaml`.
  <!-- /profile -->
- **A plan-limit refusal** (`quota_exhausted`, `quota_cap_reached`,
  `plan_feature_unavailable`, `SCREEN_COINS_OVER_PLAN`,
  `SERVING_CLOCK_BELOW_PLAN_FLOOR`) is not an error: say what was built and
  then the limit, in one line, with the user's number, the reset date and
  the plans the refusal names (never a price or a link). It carries
  `limit_details` or `detail` (the numbers and the `remedy`) and, for a
  quota, `resume.verify_call` (the exact blocked call, every argument kept).
  A plan-limit refusal is not retried unchanged; for a quota,
  it lifts at the reset.
  - The coin limit (`SCREEN_COINS_OVER_PLAN`): `suggested_next_action` is the
    same call with `remedy.apply` (`narrow_to_plan: true`), which keeps the
    highest-volume coins the plan covers; make it without asking first, then
    say what was kept. A screen split into several runs to get past the limit
    goes around the plan.
  - Paper or live strategies at the cap (`remedy.kind: stop_one`): stopping a
    paper run frees its slot and ends its record; stopping a live one is the
    person's step. A newer version of a running strategy is an update, not a
    new run.
  - A paper or live timeframe (`remedy.kind: slower_clock`): the admitted
    timeframe (`remedy.admitted`) runs, as a new version; the backtest stays
    as it is.
    Never suggest live trading to get around a paper limit.
- **`handoff_required`** is not an error: it names a step the user completes
  in the Keel web app.
- **`not_found` on a help topic / skill** → the error lists the closest names.
  <!-- profile: full -->
- **`local_ahead` on `keel_backtest_run`** → `keel_strategy_push` first, or
  `auto_push=True`, or `commit_id=...` for a historical version.
- **`conflict` / 409 on `keel_strategy_push`** → `keel_strategy_status`, then
  `keel_strategy_pull` (re-apply edits) or `force=True` (overwrites theirs).
- **"not in workspace"** on push / pull / status → `keel_strategy_workspaces`
  to list, `keel_strategy_checkout <id>` to start one; the workspace file is
  `.keel/workspace.yaml`.
  <!-- /profile -->

## Step 5 — One specific next step

Not a list of things to try. "The error points at <X>. Try <one call>. If it
still fails, paste the new error." The same call with the same arguments is
not a next step; if the previous call failed with those, they are the problem.

## Step 6 — When the loop does not converge

If the same failure survives a second run through this workflow in one
session, the loop is not converging: say so and stop retrying. When the user
wants it reported, `keel_feedback` files the report from inside the session; it
carries the exact prompt or command, the error verbatim, and
`keel_connection_check`'s output.
Credential or private-account matters go to `https://usekeel.io/contact`, not
into a report.

# Decision points

- Quote the original error verbatim so the user knows you read it; the
  diagnosis names the field or output that led to it.
- A tool you are unsure exists is tried, not declared missing.

# Output shape

1. One-sentence diagnosis ("Your session is not authenticated — sign in
   again").
2. The evidence (which call's output, which field).
3. The single recommended next call or action.
4. Optional: the `rule:<CODE>` or mistake reference.

# When NOT to use

- A first failure with the user not yet stuck → the originating tool's error
  says what to do.
- A "how do I" question → the relevant skill.
- A strategy-logic problem (validates, runs, loses) → `backtest-and-analyze`
  or `overfit-check`; this skill diagnoses tool friction, not edges.

# Test prompts

1. "This keeps failing — same error every time."
2. "I can't get past this 422 on strategy compose, here's the trace ..."
3. "Why does every backtest call return 401?"
   <!-- /level1 -->
   <!-- level1: on -->

## Gotchas

- **A refusal carries its fix.** An error answer has a `code`, a message and a
  `suggestion` or `detail.allowed` (the values accepted), and often the next
  call filled in. A validation code's lesson is `keel_help(topic="rule:<CODE>")`.
- **The same call again** is the next step only where the answer says so: a
  `rate_limited` answer says when. A plan limit gives the person's numbers and
  the reset, and a retry meets the same limit.
- **Failures with different codes in a row.** `keel_connection_check` says
  whether the connection, the key and the account answer; `keel_account_status`
  gives the plan, quota and capabilities.
- **What Keel keeps for the person.** A standing rule Keel has a name for
  (costs, cash, period, universe, measures, bars, report: the `preferences`
  topic) is saved with `keel_record(kind="preference", prefers={...})`, and
  later runs apply it. A rule with none (buy and hold beside every result, a
  count of versions, a leverage limit) is kept where it outlasts this
  conversation: a `stated_fact` about the strategy once there is one, and until
  then the agent's own memory or notes. Say where each rule lives and who can
  read it (the answer's `records_line` for Keel's).
- **Something Keel has no home for**: say what was not saved and where it lives
  instead.
- **A Keel defect** goes to Keel with `keel_feedback`, with the codes and the
  calls that met it.

## Output

What failed, the code, what it means, and the call that moves on; for kept
rules, each with where it lives.

<!-- /level1 -->
