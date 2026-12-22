---
name: veltra-trench-agent
description: Use when an AI agent should inspect, create or control a Veltra PAPER memecoin (trench) or LP copy agent on Robinhood Chain through the Veltra REST API or MCP server. Covers presets (sniper, dip_buy, smart_money, degen), LP wallet-copy settings, locked liquidity, filter and sell-back results, holder estimates, lessons, and paper lifecycle. API keys and MCP are paper only.
---

# Veltra trench & LP paper agent

Veltra runs memecoin (`trench`) and LP copy (`lp`) agents on a virtual ETH ledger (0.5 ETH starting balance; `paperStartNative` in `GET /api/trench` is the current number) against live Robinhood Chain pools and read-only on-chain quotes. They use Uniswap v3 and v4 pools quoted in ETH or WETH; a pool quoted in anything else, and any Stock Token, is skipped with the reason. Pool data comes from GeckoTerminal only when the API says so: `feed.source` is `geckoterminal` (attribution "Pool data: GeckoTerminal. Powered by CoinGecko"). Otherwise (`chain`, GeckoTerminal off or failing) it comes from on-chain reads, with no GeckoTerminal attribution.
This skill is the HTTP workflow. The MCP server (`mcp/veltra-mcp.mjs`) wraps the main endpoints as `veltra_trench_overview`, `veltra_trench_create`, `veltra_trench_status` and `veltra_trench_action`.

## Rules (do not break)

- **Memecoins are high risk; suggest small sizes.** New pools can lose most or all of their value in minutes or become unsellable. Recommend small ETH sizes (`position_size_native` around `0.005` to `0.01` ETH, modest `max_open_positions` and `max_daily_native`, or small `deployNative` / `positionSizePct` for LP) and remind the user of total-loss risk.
- **Never call a token safe.** Passing filters, a passing sell-back probe, or low estimated holder concentration does not make a token safe. A contract or pool can change behaviour or turn unsellable after a check.
- **Say what locked liquidity is and is not.** On Robinhood Chain anyone can open a pool and take the money out minutes later. `min_locked_liquidity_pct` (buying agents, starts at `95`) and `minLockedLiquidityPct` (LP copy agents, starts at `0`) say how much of a pool's liquidity must sit in a known locker contract; `0` turns the check off, and the creator can then take the money out of the pool at any time. It is the user's choice: lower it only when they ask. Locked liquidity does not stop a price crash. Each candidate's `safety.liquidity_lock` holds what was found (`locked_pct`, `locker`, `reason`); a `null` share means unknown, never `0`.
- **Report filter failures, sell-back results and holder estimates as they are.** Do not smooth over or hide rejections: quote the exact filter failures, round-trip / sell-back loss or revert (`stuck` / "Cannot be sold", `exit_estimated`), and holder numbers (`top10`, `dev`, `snipers`, `bundlers`, `insiders`, `holders`) with their `estimate: true` caveat. Holder metrics are heuristics from ERC-20 `Transfer` logs, not verdicts, and a `null` value means unknown, never `0`.
- **Name the pool data source as the API reports it.** Quote `feed.source` and `feed.attribution` from `GET /api/trench` (or the detail's `feed`). Write "Pool data: GeckoTerminal" with "Powered by CoinGecko" only when `feed.source` is `geckoterminal`; for `chain` say the pool data comes from on-chain reads. Never credit GeckoTerminal for chain data.
- **Keep paper and live results apart.** On a live or confirm-mode agent, `balance_native` and `initial_native` are `null` (its ETH is in the user's trench vault) and `pnl_native` comes from its live positions only (`null` means unknown, never `0`). Every position carries `live` (`true` in the vault, `false` on paper): a live agent keeps the paper trades from before it went live, so never report a `live: false` result as real money.
- **Never claim a buy unless it is in `positions` or `log`.** A token appearing in `candidates` or an AI decision favouring a buy is not an execution. Confirm a buy or LP entry only when it is recorded in `positions` (or `lpPositions`) or `log` from `GET /api/trench/{id}`.
- **API keys and MCP stay in paper.** Never send a `mode` field to `POST /api/trench` — the API always creates `"paper"` and rejects `mode` with 422. API keys and MCP never start, resume or run a live agent and never place, close or cancel a live order. Never ask for seed phrases or private keys; authenticate with an API key (`vlt_…` from `/developers/api-keys`) sent as `Authorization: Bearer <key>`, and never print the full key.
- **Never invent wallet addresses.** Only use `0x` + 40-hex addresses supplied by the user (for `savedWallets` or `allowedHooks`) or returned by the API (such as `knownHooks` from `GET /api/trench`). If `kind: "lp"` needs at least one saved wallet and the user has not given one, ask the user for the address instead of fabricating one.

## Base URL, feature flag and scopes

`VELTRA_API_URL` (default `https://veltrahq.xyz`). Paper trench actions accept a session (with CSRF) or an API key with the `agents` scope.
When the `trench_agents` feature flag is off, `GET /api/trench` still answers with `enabled: false`, and every other `/api/trench/*` endpoint returns 403 `"Memecoin agents are turned off by the administrator"`.

## Kinds and presets

- **`kind: "trench"`** — scans pools, applies strict snake_case `strategy` filters, runs a read-only sell-back probe, checks holder estimates, and optionally asks an AI model. Built-in presets: `sniper`, `dip_buy`, `smart_money`, `degen` (read `presetTable` from `GET /api/trench` to show the user exact current rules).
- **`kind: "lp"`** — watches `savedWallets` (at least one required, max 20) for liquidity deposits, checks `allowedHooks` against `knownHooks`, and manages paper LP positions with camelCase `lp` settings (`lpDefaults` from `GET /api/trench`).

## Workflow

1. **Check the overview first** (`veltra_trench_overview` / `GET /api/trench`):
   - Check `enabled`. If `false`, stop and tell the user memecoin agents are turned off by the administrator.
   - Review `presetTable`, `lpDefaults`, `knownHooks`, `feed` (including `errors` and `attribution`), and the user's current `agents` (at most 10 trench/LP agents per user).
2. **Create a paper agent** (`veltra_trench_create` / `POST /api/trench`):
   - Send `{kind, name, preset?, strategy?, lp?, model?, provider?, savedWallets?, allowedHooks?}`. Omit `mode`.
   - For `kind: "lp"`, include at least one user-supplied `{label, address}` in `savedWallets`.
   - Suggest conservative sizes before creating; confirm the returned `mode` is `"paper"`.
3. **Inspect status and evidence** (`veltra_trench_status` / `GET /api/trench/{id}`):
   - Returns `{agent, strategy, lp, savedWallets, allowedHooks, candidates, decisions, positions, lpSignals, lpPositions, log, lessons}`.
   - Quote filter failures, sell-back results, and holder estimates (noting `estimate: true`) directly. Only report buys or sells that appear in `positions`, `lpPositions`, or `log`.
4. **Control the paper agent** (`veltra_trench_action` / `PATCH /api/trench/{id}`):
   - `{"action": "run"}` — run one evaluation cycle now (`run_now`).
   - `{"action": "pause"}` / `{"action": "resume"}` — pause or resume (resume is paper only).
   - `{"action": "settings", strategy?, lp?, model?, provider?, savedWallets?, allowedHooks?}` — update and re-validate settings.
   - `{"action": "close", "position": "<position_id>"}` — close one paper swap position (`paper_sell(1, "manual")`) or paper LP position.
   - `{"action": "write-off", "position": "<position_id>"}`: close a stuck paper position ("Cannot be sold") at what already came back; its tokens are kept on record and never priced. Paper only, and it cannot be undone: do it only when the user asks, and ask first. It is an HTTP action; use it through MCP only if `veltra_trench_action` lists it.
   - `{"action": "stop"}`: stop the agent (409 while it holds open positions: close them or pause instead). `pause` and `stop` also work on a live or confirm agent (an API key stops one only while it holds nothing and has nothing in flight); every other action is paper only.
   - `{"action": "learn"}`: ask the agent to summarize lessons from recent trades (may return 402 when the user's credits do not cover the AI call, 409, 502 or 503).
   - `{"action": "reset-paper"}` — reset the virtual ETH ledger (returns 409 if any position is still open). Destructive: do it only when the user asks, and ask first.
5. **Lessons and deletion (HTTP API)**:
   - `GET /api/trench/{id}/lessons` — list lessons.
   - `POST /api/trench/{id}/lessons {"text"}` — add a user lesson (1–280 chars, max 20 per agent, `source: "user"`).
   - `PATCH /api/trench/{id}/lessons/{lid} {text?, enabled?}` — edit or toggle a lesson (editing `text` sets `source: "user"`).
   - `DELETE /api/trench/{id}/lessons/{lid}` — remove a lesson.
   - `DELETE /api/trench/{id}`: delete a paper agent (cascade). An API key gets 403 on a live or confirm agent; a web session gets 409 while such an agent holds open or stuck positions or has a transaction in flight. Destructive: do it only when the user asks, and ask first.

## Errors

| Status | Meaning | What to do |
|---|---|---|
| 401 / 403 | Missing key, missing `agents` scope, non-paper action, or `trench_agents` off | Check scope or tell the user the exact 403 text; never retry live |
| 404 | Not found, or belongs to another user | Check the 32-character agent id |
| 402 | `learn` needs AI credits the user does not have | Tell the user; do not retry until they top up |
| 409 | At 10-agent limit, `reset-paper` with open positions, `learn` unavailable, the agent running right now, or a delete with positions or a transaction in flight | Read `detail`; close open positions before `reset-paper` |
| 422 | `mode` sent on create, `kind: "lp"` without a saved wallet, invalid settings or bad `0x` address | Fix the input; ask the user for real addresses |
| 503 | AI provider unavailable during `learn` | Report the error and retry later |
