---
name: blackbox-recorder
description: >-
  DUP BlackBox flight recorder for multi-MCP sessions: journal calls, hole map,
  seal/verify, export failures. Use when capturing real tool traffic or proving
  what was observed. ready=false always; never PASS; no MCP merge with ChronoForge/ProofPack.
license: MIT
compatibility: Local; sibling of chronoforge-guard and proofpack-sealer (separate MCP servers).
metadata:
  author: dup-labs
  version: "0.1.12"
  product: dup-blackbox
---

# BlackBox recorder (DUP Labs)

## When to Use

- Recording real MCP tool calls / results across a Cursor session
- Inspecting gaps (`holes`), unmatched pairs, or exportable failure cassettes
- Sealing a session before handoff — digest match ≠ authenticity / ≠ audit

## Required protocol

1. Prefer MCP tools `blackbox_*` on the **blackbox** server only (never expect them inside ChronoForge or ProofPack).
2. Start / attach a session (`blackbox_init` / sessions inventory) before claiming a recording exists.
3. After work: `blackbox_holes` (or CLI `blackbox holes`) — residual rails are expected; list them honestly.
4. Optional seal + pack: digests matched means **these bytes** at verify time — **not** PASS, soak, or «подлинный».
5. Export failures / cassettes for ChronoForge via files only; ChronoForge uses `import-blackbox` (CLI), not BlackBox tool merge.

## Quick commands

```powershell
dup-blackbox-mcp
# or CLI if installed:
blackbox sessions
blackbox holes --session <path>
blackbox seal --session <path>
blackbox readiness   # always ready=false
```

## Honesty

- Machine **`ready=false`** always.
- Never write PASS / soak / authentic / C2PA from a green chain.
- Hole map = residual attack surface still unproven — keep it visible.

## Refuse

- Merging `blackbox_*` into ChronoForge or ProofPack MCP lists
- Inventing a continuous recording when gaps exist
- Equating seal verify with product readiness

## See also

- Sibling skills: `chronoforge-guard`, `proofpack-sealer`
- Repos: `dup-blackbox`, bridge docs in `dup-chronoforge/docs/BLACKBOX_BRIDGE.md`
