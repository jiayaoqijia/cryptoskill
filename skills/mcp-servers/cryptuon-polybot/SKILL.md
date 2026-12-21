---
name: polybot
description: Operate PolyBot safely - read Polymarket data, check strategies and risk, and paper-trade (shadow mode) through the polybot MCP tools or the polybot CLI. Use when the user asks about PolyBot markets, positions, strategies, shadow trades, the AI trading mode, pending approvals or the audit log.
---

# Operate PolyBot

> **Safety first.** PolyBot can place real orders on Polymarket with real money.
>
> - Work in **shadow (paper) mode** unless the user has set live mode up themselves. The plugin starts the MCP server with `MCP_AI_TRADING_MODE=shadow` and `MCP_REQUIRE_APPROVAL=true`.
> - **Never place, approve or enable a real trade on your own.** Before any live order (`submit_order`, `close_position` in live mode) show the user the exact market, side, size and price and wait for an explicit "yes" in this conversation. Even then the order only enters the approval queue: a human approves it with `polybot mcp approve <id>`.
> - **Never run these for the user**; show the command and let them run it: `polybot mcp approve`, `polybot mcp mode live`, `polybot strategy shadow <name> --disable`, `polybot auth --create`/`--derive`.
> - **Never ask for, read, print or write private keys or API secrets** (`POLYMARKET_PRIVATE_KEY`, `POLYMARKET_API_SECRET`, passphrases). They belong in the user's `.env` or secret store, not in the conversation. Do not `cat .env`.

## Two ways in

- **MCP tools** (preferred; the plugin starts `polybot mcp start`). Which tools exist depends on the mode: `disabled` lists read-only and assessment tools, `shadow` adds `shadow_buy`, `shadow_sell`, `shadow_close_position`, and only `live` adds `submit_order`, `cancel_order`, `close_position`. Call `get_config` to see the mode before you plan anything.
- **CLI** (`polybot --help`). Run read-only commands yourself; leave anything in the "never run" list above to the user.

| Purpose | Commands |
|---|---|
| Read-only, safe to run | `polybot --version`, `polybot config`, `polybot strategy list`, `polybot db stats`, `polybot mcp pending`, `polybot mcp audit --tail 20`, `polybot ai plugins`, `polybot ai info <plugin>`, `polybot statarb correlations\|opportunities\|prices` |
| Changes state; ask first | `polybot strategy enable\|disable <name>`, `polybot strategy shadow <name> --enable`, `polybot db init`, `polybot statarb compute --hours 48`, `polybot ai predict <market_id>` and `polybot ai scan` (may spend LLM tokens) |
| Long-running; the user starts them | `polybot start`, `polybot api`, `polybot scanner`, `polybot executor`, `polybot strategy run <name>` |
| Human only; never run | `polybot mcp approve <id>`, `polybot mcp reject <id>`, `polybot mcp mode <mode>`, `polybot strategy shadow <name> --disable`, `polybot auth --create\|--derive` |

## Most tools need the services running

`list_markets`, `get_market`, `get_strategies`, positions, orders and every shadow trade talk to PolyBot's state service over NNG (IPC sockets) and read the local SQLite/DuckDB files in `data/`. If the services are not running, these calls hang or fail, and so do `polybot strategy list` and similar CLI commands.

- Check with `curl -s -m 3 http://127.0.0.1:8000/health/live` (the API's default host and port; see `get_config`).
- If nothing answers, ask the user to start PolyBot in their own terminal with `polybot start` (scanner, executor, analytics and API). Do not start long-running services yourself.
- `list_markets` returns only markets the scanner has stored; an empty list right after start-up means the scanner has not run yet, not that there are no markets.
- Relative paths (`data/`, `.env`) resolve against the directory the server was started in: the project directory with the plugin.

## Typical paper-trading loop

1. `get_config`: confirm `ai_trading_mode` is `shadow` (or `disabled` for analysis only). If it is `live`, tell the user before doing anything else.
2. `get_risk_status` and `get_strategies`: note exposure and which strategies are enabled and whether each is still `shadow: true`.
3. `list_markets` / `get_market`, optionally `analyze_market` (uses the configured AI plugin; it can cost the user LLM tokens).
4. `shadow_buy` / `shadow_sell` with `market_id`, `side` (`YES` or `NO`), `size` in USD and a one-line `reason`. Sizes above `MCP_MAX_POSITION_USD` (default 100) are refused; do not split an order to get round the limit. **Currently these tools fail** with `Error executing shadow_buy: ... create_shadow_position` because the state client method they call does not exist yet ([#9](https://github.com/cryptuon/polybot/issues/9)). Report that to the user and do not retry or work around it with live tools; until #9 is fixed, paper trading runs through a strategy in shadow mode (see Strategies below).
5. `get_positions`, `get_shadow_performance` to follow up. Report results as paper results.

## Strategies

- `strategy_enable` keeps a strategy's current shadow flag (new strategies start in shadow). `strategy_set_shadow` can only turn shadow **on** for an agent; switching a strategy to live is reserved for a human.
- `run_cli` runs a whitelist only: `strategy list|enable|disable|run`, `mcp status|pending|audit`, `ai plugins|info|predict|scan`, `db init|stats`, `config`, `statarb correlations|compute|opportunities|prices`. `auth` and `start` are blocked. `strategy run <name>` is long-running and `run_cli` stops it after 30 seconds, so leave it to the user; before they enable or run a strategy, check with `get_strategies` that it is `shadow: true`, and if it is live, stop and tell them.
- For writing or changing a strategy, use the `polybot-strategy` skill. For judging results, use `polybot-review`.

## Approvals and audit

- `polybot mcp pending` lists live orders waiting for a human; `polybot mcp audit --tail 20` shows recent agent actions (`data/mcp_audit.jsonl`). Both are safe to run; the first creates an empty `data/mcp_approvals.json` if there is none.
- `polybot mcp status` currently fails with `KeyError: 'errors'` when there is no audit log yet ([#75](https://github.com/cryptuon/polybot/issues/75)). Prefer `get_config` plus `polybot mcp pending`.

## Known limits

- `MCP_RATE_LIMIT_PER_MIN` (tool calls per minute) and `MCP_MAX_DAILY_TRADES` (`shadow_buy`, `shadow_sell` and `submit_order` per UTC day) are enforced: calls over them return an error, so pace your calls and plan trades within the daily count. `MCP_DAILY_LOSS_LIMIT_USD` is configured but not yet enforced ([#11](https://github.com/cryptuon/polybot/issues/11)); keep your own track of losses.
- Approvals live in a cwd-relative JSON file ([#22](https://github.com/cryptuon/polybot/issues/22)): run `polybot mcp pending` from the same directory as the server.
- `get_strategy_logs` and `get_strategy_signals` need the strategy logs service. When it is not running they return an empty list with an `error` field: say the logs were unavailable instead of reporting no activity. The performance tools sum the `strategy_stats` table and do not separate shadow from live trades.
- The live tools (`submit_order`, `cancel_order`, `close_position`) also call executor client methods that do not exist yet ([#9](https://github.com/cryptuon/polybot/issues/9)).
- Kalshi and Opinion venues are stubs. Only Polymarket works.
- Nothing PolyBot or you produce is financial advice; say so when you report a trade idea.
