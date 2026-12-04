---
name: harden
description: Post-quantum readiness for any repo. Audits a codebase for quantum-vulnerable cryptography and hardens it. Inventories every crypto use into a CycloneDX CBOM, lists quantum-readiness gaps (auto-fix / needs approval / report-only), and applies the smallest per-site fix such as hybrid X25519MLKEM768 key exchange. Use when asked about post-quantum, PQC, quantum readiness, harvest-now-decrypt-later, ML-KEM/ML-DSA migration, a crypto inventory or CBOM, or NIST/CNSA 2.0 deadlines.
license: MIT
compatibility: Python 3.8+ (stdlib only) and git. Works with any agent that runs shell commands.
---

# harden: post-quantum readiness

Default mode is **read-only**. Apply only when the user asks, and only on a new branch.
`$SKILL` below means this skill's own folder, the directory that contains this SKILL.md,
wherever it was installed. Run the scripts from there; they need only Python 3.8+ and git.

## Workflow

1. **Scan** (read-only; outputs go outside the repo):
   `python3 -I $SKILL/scripts/pqscan.py <repo> --out <dir>`
   This writes `cbom.json` (CycloneDX 1.6), `findings.json` and `gaps.md`.
2. **Report**: show the user the verdict line and sections 1–4 of `gaps.md`, plus the coverage notes in section 7.
   If the report shows little to fix, say so plainly. That is a common and valid result.
3. **Plan**: for every item in section 2, propose the change and the migration path. Use
   `references/selection-matrix.md` for the algorithm choice and `references/recipes.md` for how to apply it.
   Get an explicit yes per ID before changing anything.
4. **Apply** (only when asked): `python3 -I $SKILL/scripts/pqapply.py <repo> <dir>/findings.json`
   runs a dry run and prints the diff. Then run it again with `--write --branch pqe/<name>`,
   adding `--approve ID,...` for approved items that have a mechanical fix. Do the other
   approved items by hand, following the recipes.
5. **Verify**: run the repo's own tests and build. Then re-scan with `--baseline <dir>/findings.json`
   and report what was resolved. Revert any change whose tests fail. Never commit to the
   default branch, and never push.

## Rules (non-negotiable)

- Prefer hybrid (classical + PQ) wherever a hybrid exists, such as X25519MLKEM768 or mlkem768x25519-sha256.
  Never go PQ-only when a hybrid is available.
- Use only vetted library features and config. Never hand-roll a primitive, KEM combiner or encoding.
- Never make existing data unreadable. Encrypted data, issued tokens, password hashes and stored
  signatures must keep working: dual-read or dual-verify first, then re-encrypt, rehash or reissue.
- Report-only items stay gaps. Don't force a PQ change the peer or ecosystem can't verify,
  such as public web certificates, browser WebRTC, or JWT verifiers without ML-DSA.
- Never print, copy or move secrets. Refer to keys and secrets by file:line only.
- Hash, MAC, AES-128+ and password-KDF findings need no PQ change. Don't swap AES-128 for AES-256
  unless the user requires CNSA 2.0.
- A pattern scan can miss things. Always pass on the section 7 "Not covered" notes, and never
  present an empty report as a clean bill of health.
