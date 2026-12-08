---
name: astraquant-ops
description: Companion operations skill for self-hosted AstraQuant nodes (OKX, Gate, Binance). Query public health, Strategy Plaza telemetry, and news event clusters, or authenticate with local session credentials to inspect live positions, trace cycles, and trigger superadmin-gated strategy replays.
---

# AstraQuant Ops — Companion Node Inspector & Replay Skill

Use this skill when the user wants to inspect or operate a self-hosted **AstraQuant** trading terminal (`okx.astraquant.top`, `gate.astraquant.top`, `bn.astraquant.top`, or local `http://127.0.0.1:8086`) from Claude Code, Cursor, Codex, Windsurf, OpenCode, or Antigravity.

## Security & Approval Boundaries

1. **Read-only by default**: `health`, `plaza`, `overview`, and `news` use public read-only endpoints and require zero credentials.
2. **Session-gated diagnostics**: `positions`, `trace-cycles`, `trace-cycle`, `trace-position`, `replay-status`, and `replay-attribution` require a valid admin session (`ASTRA_SESSION` env var or `ASTRA_USERNAME` + `ASTRA_PASSWORD` login against `/api/v1/admin/auth/login`). Credentials are never logged or echoed.
3. **Superadmin write approval**: `replay-start` (`POST /api/v1/admin/strategy-workbench/replays`) is strictly fail-closed: the CLI refuses to submit a replay unless `--confirm-replay` is explicitly passed AND the user has authorized a `superadmin` session. Never pass `--confirm-replay` without explicit user approval.
4. **Never place live orders**: This companion skill exposes telemetry, trace diagnostics, and strategy replay only — never exchange order placement or emergency kill-switch writes.

## Configuration

```sh
export ASTRA_BASE_URL="http://127.0.0.1:8086"   # or https://okx.astraquant.top
export ASTRA_SESSION="<session-token>"          # optional for public commands; required for admin reads/replays
```

## Commands (`scripts/astraquant_cli.py`)

### 1. Public Telemetry & News Clusters (No Auth)

```sh
python3 scripts/astraquant_cli.py health
python3 scripts/astraquant_cli.py plaza
python3 scripts/astraquant_cli.py overview
python3 scripts/astraquant_cli.py news --window 24h --limit 12
```

### 2. Authenticated Read-Only Diagnostics (`ASTRA_SESSION`)

```sh
python3 scripts/astraquant_cli.py positions
python3 scripts/astraquant_cli.py trace-cycles --limit 20
python3 scripts/astraquant_cli.py trace-cycle <cycle_id> --include-snapshot
python3 scripts/astraquant_cli.py trace-position <position_uid>
python3 scripts/astraquant_cli.py replay-status <job_id>
python3 scripts/astraquant_cli.py replay-attribution <job_id>
```

### 3. Superadmin-Gated Strategy Replay (Explicit `--confirm-replay` Required)

```sh
python3 scripts/astraquant_cli.py replay-start \
  --version-id <version_id> \
  --start 2026-01-01 \
  --end 2026-02-01 \
  --news-events context \
  --confirm-replay
```

### 4. Offline Self-Test

```sh
python3 scripts/astraquant_cli.py --self-test
```
