---
name: proofpack-sealer
description: >-
  DUP ProofPack content seal for logs, bundles, and artifacts: hash, verify,
  journal, residual risk notes. Use when sealing ChronoForge bundle.json or
  BlackBox exports. Hash match = byte reproduction, never «файл подлинный» /
  PASS / audit. ready=false; no MCP merge with BlackBox/ChronoForge.
license: MIT
compatibility: Local; sibling of blackbox-recorder and chronoforge-guard.
metadata:
  author: dup-labs
  version: "0.1.12"
  product: dup-proofpack
---

# ProofPack sealer (DUP Labs)

## When to Use

- Sealing final artifacts: logs, `bundle.json`, exported cassettes, operator packs
- Verifying digests after handoff between BlackBox → ChronoForge → archive
- Recording residual attack surface that the seal does **not** cover

## Required protocol

1. Use the **proofpack** MCP server / CLI only — do not expect ProofPack tools inside BlackBox or ChronoForge lists.
2. Hash / seal the exact paths on disk; prefer confirm-write semantics where the product requires them.
3. After verify: state clearly that matching digests mean **these bytes were reproduced** — **not** authenticity, not C2PA, not audit PASS.
4. Always list **residual risks** the seal cannot close (unsigned upstream, missing hole map, unpinned env, open GAPS).
5. Never claim «файл подлинный», «production-ready», or soak from a green verify.

## Quick commands

```powershell
proofpack mcp
proofpack hash PATH
proofpack verify PATH
# Seal workflows per dup-proofpack docs — confirm_write when writing
```

## Honesty

- Machine readiness for trust theatre stays fail-closed (`ready=false` language in DUP Labs copy).
- Hash / Merkle / OTS inclusion (if used) ≠ finality ≠ PASS.
- Content seal ≠ L1 settlement; ≠ ChronoForge counterexample grade.

## Refuse

- Merging ProofPack tools into BlackBox or ChronoForge MCP
- Equating digest verify with authenticity or security audit
- Omitting residual attack surface when reporting a seal

## See also

- Sibling skills: `blackbox-recorder`, `chronoforge-guard`
- Repo: `dup-proofpack` (`docs/RELEASE_HONESTY.md`, MCP.md)
