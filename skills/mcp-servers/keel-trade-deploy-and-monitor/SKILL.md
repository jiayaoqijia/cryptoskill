---
name: deploy-and-monitor
description: >
  Take a validated, backtested strategy live on Hyperliquid and read its first
  hours: check readiness blockers, hand the user to the web deploy flow (the
  human picks the account, reviews sizing, accepts risk), observe the handoff
  completing, then read the first monitoring views. Use when the user says
  "deploy", "go live", "start trading this", "put it on my account". Not for
  surveying running deployments (portfolio-review) or for backtesting.
  Not for paper trading — "paper trade this" / "try it without real money" go
  to `keel_paper_deploy` directly (one call, no workflow).
tools:
  - keel_strategy_readiness
  - keel_accounts_list
  - keel_live_deploy
  - keel_live_monitor
references:
  - step: 4
    topic: capability_boundaries
    why: "how execution actually works, bar-close semantics, per-series freshness before making live claims"
  - step: 4
    topic: trading_domain
    why: "leverage is a risk decision: the caps and what to say once"
level1:
  description: >
    Use when the person wants a tested strategy running, on paper or with real
    money: "run it forward", "paper trade this", "try it without real money",
    "tell me when I'll know", "can my account even trade this?", "I have a few
    hundred dollars", "take it live", "put real money on it, but small" or
    "deploy". Covers starting a paper run in one call, what it rests on, Keel's
    size in dollars, the paper run's finish line and first reads, and the
    hand-off to the Keel web app for real money. Not for building, changing or
    backtesting a strategy.
  references:
    - step: 0
      topic: capability_boundaries
      why: "how execution works, bar-close semantics, per-series freshness before stating live facts"
    - step: 0
      topic: trading_domain
      why: "leverage is a risk decision: the caps and what to say once"
---

# Method

<!-- level1: off -->

## Step 1 — Pre-flight

`keel_strategy_readiness(strategy_id=<id>)`: a non-empty `live_readiness_blockers`
(no baseline, no diagnosis, no readiness review) is a stop — name the missing
evidence and hand off (`backtest-and-analyze`, `overfit-check` when the
baseline looked too good). Check the `Execution(...)` matches the path:
continuous strategies go live `buffered` (every-bar rebalancing bleeds to
fees); entry/exit and rank-and-select strategies are `on_change`.

## Step 2 — Accounts

`keel_accounts_list` tells you what is connected, so you can say whether the
user needs to connect a Hyperliquid account first. The wallet needs a first
deposit on Hyperliquid (at least 5 USDC) before Keel can be authorized; after
that, it can be funded whenever the user likes, before or after deploying. The
choice of account is made by the user inside the deploy flow — never pick one
for them.

## Step 3 — Hand off

`keel_live_deploy(strategy_id=<id>)`. It returns `code=handoff_required` with an
`action_url` (the web deploy flow: select or connect the account, review the
server-computed sizing, accept the risk, go live) and a `resume` block. Give
the user the `action_url` in plain prose, outside any tool accordion, and say
what they will decide there. This tool places no orders.

<!-- profile: full -->

With the live scope and an `account_id`, `keel_live_deploy` previews from here
instead: the sizing, what blocks it, and a confirmation. `direct=true` with that
confirmation starts the strategy, inside the limit the account's owner set.
Without the scope or the account it returns the web link, and a hosted
connection always returns the link.

<!-- /profile -->

## Step 4 — Observe the handoff completing

When the user says they have finished (or asks), poll
`keel_live_deploy(intent_token=<resume.token>, preview=true)` →
`handoff_state` `pending` / `completed` / `expired`. `expired` → mint a new
handoff. `completed` → the `deployment_id`.

## Step 5 — First monitoring read

`keel_live_monitor(deployment_id=<id>, view="overview")`, then only the views your
claims need: `positions` (on-demand exchange snapshot), `executions`
(`limit=5`, worker status and errors), `orders` (`limit=20`). Read the
`freshness` block first — backend-recorded views can lag the live dashboard.
Return the deployment `hero_url` so the user can watch live.

# Decision points

- Any hesitation from the user is a risk concern to surface, not a prompt to
  push.
- A high-leverage request: one sentence on what it costs, which cap binds,
  then build — never talk them out of it twice.
- Updating an already-live deployment to a newer version is
  `keel_live_update`, not a second deploy.

# Output shape

Before the handoff: strategy and readiness verdict; `Execution` mode
confirmed; the `action_url` with what the user decides there.

After `completed`: `deployment_id` + `hero_url`; the overview with freshness
called out; positions if fetched; orders/executions if any (say so if none
yet); errors, if any; next step (open the dashboard, or `portfolio-review`
later).

# When NOT to use

- Monitoring an existing deployment → `portfolio-review`.
- Stopping, pausing, or rebalancing a live deployment → `keel_live_control`
  (host-confirmed), not this skill.
- Updating a live deployment's version → `keel_live_update`.
- Curiosity about deployment → answer in prose; fire nothing.

# Test prompts

1. "Deploy str_K9p2Lz to my main HL account."
2. "Go live with the funding carry strategy."
3. "I'm ready to start trading this — push it to Hyperliquid."
   <!-- /level1 -->
   <!-- level1: on -->

## Gotchas

- **Paper is one call.** "Run it forward" or "paper trade this" is
  `keel_paper_deploy(strategy_id=...)`: a simulated run of the newest version
  at live prices, nothing at risk. Say what it rests on.
- **When will I know.** `keel_live_monitor(deployment_id=...)` on a paper run
  carries `graduation.criteria`: the days (`age.required_days`) and evaluations
  (`evals.required`) it must run and the drawdown it is held to before the
  go-live hand-off is offered; its gap to the backtest is reported against
  `parity.band_bps`, not gated. Say them, with the date they make. The
  person's own bar, recorded before the first result
  (`keel_record(kind="terms", ...)`, then `terms` on the paper start), is the
  test the paper run is read against; one written after a result tests nothing.
- **A step the person reserved stays theirs.** After "nothing on paper without
  me", a "go" that answers a list of options does not lift it; naming the step
  does.
- **Before real money,** `keel_strategy_readiness(strategy_id=...)` says what
  the backtest showed and names any evidence still missing. Costs are
  `keel_backtest_summarize`'s `fee_share`, not a raw readiness field.
- **Keel's size, in dollars.** `keel_backtest_summarize`'s `capital_guide.line`
  says the amount the strategy runs from and the amount that tracks it; the
  strategy's `keel_app_link` gives the hand-off size and the backtest it rests
  on. Say them beside the person's own amount.
- **Real money is the person's step in the Keel web app,** which the
  strategy's `keel_app_link` opens; no tool here places an order. The account
  needs a first deposit on Hyperliquid (at least 5 USDC) before Keel can be
  authorized; the person picks the account there.
- **A high-leverage ask:** one sentence on what it costs and which cap binds,
  then build; never talk them out of it twice.

## Output

What it rests on and Keel's size; for paper, the finish line and its date; for
live, the link and what the person decides there.

<!-- /level1 -->
