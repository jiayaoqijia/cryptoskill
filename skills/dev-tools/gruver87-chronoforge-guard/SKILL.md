---
name: chronoforge-guard
description: >-
  DUP ChronoForge honesty + fix-loop: import-blackbox, shrink_verify, repro +
  emit_script, doctor. Use when editing agent/sim logic or replaying failures.
  ready=false always; never PASS; no MCP merge with BlackBox/ProofPack.
license: MIT
compatibility: Local; sibling of blackbox-recorder and proofpack-sealer.
metadata:
  author: dup-labs
  version: "0.1.12"
  product: dup-chronoforge
---

# ChronoForge guard (DUP Labs)

## When to Use

- Editing agent / DST / MCP logic in `dup-chronoforge`
- Fixing a bug found by `run` / `shrink` / `explore`
- Replaying a saved bundle or `case_id` after a code change
- Bridging a `dup-blackbox` artifact into the simulator (sibling only)

## Required protocol

### a) Before finishing a fix

1. MCP **`chronoforge_doctor`** (or `chronoforge doctor --determinism`) — confirm `ready=false`.
2. If a failing bundle / `out` / **`case_id`** exists → **`chronoforge_repro`**
   (`path` or `case_id`; optional `emit_env`, `repeat`, `emit_script`).
3. `same_trace_hash=true` after an alleged fix usually means the bug **still** reproduces.

### b) New failure → shrink + verify

1. **`chronoforge_shrink_verify`** (or `chronoforge shrink --verify`).
2. **`chronoforge_verify_bundle`** on the run dir / `bundle.json`.
3. Optional pin: `chronoforge case pin <case_id> --expect fail` then `case check` / MCP `chronoforge_case_check`.

### c) BlackBox bridge (no merge)

- ChronoForge MCP must **not** expose `blackbox_*`; BlackBox must **not** embed ChronoForge tools.
- `chronoforge import-blackbox --artifact PATH [--ref ID]` (dry-run) → `--commit` only when intentional.
- `blackbox_ref` alone without `path`/`case_id` → `blackbox_ref_unresolved` (fail-closed).
- See `dup-chronoforge/docs/BLACKBOX_BRIDGE.md`.

### d) Honesty

- **`ready=false` always.** Never PASS / soak / «агент безопасен» from `trace_hash` or green CI.
- Matching hash = observed bytes under this envelope — observation only.
- Prefer JSON `next_steps` and TROUBLESHOOTING over invented success language.

## Quick commands

```powershell
$env:PYTHONHASHSEED=0
chronoforge mcp --selftest
chronoforge doctor --determinism
chronoforge run --seed 7 --buggy --out runs/fail
chronoforge shrink --seed 7 --by send --verify
chronoforge repro runs/fail --emit-env --emit-script
chronoforge import-blackbox --artifact path\to\recording.jsonl
```

## Refuse

- MCP tool merge with BlackBox or ProofPack
- Hand-editing `bundle.json` to force green
- Inventing hypervisor / disk-fault coverage still listed open in GAPS

## See also

- Sibling skills: `blackbox-recorder`, `proofpack-sealer`
- MCP template: [`mcp.trust-trio.json`](../../mcp.trust-trio.json) (three servers, no merge)
