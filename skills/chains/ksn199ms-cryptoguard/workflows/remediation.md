# Workflow: Remediation Engineering (Module 8)

**Load references:** [references/remediation-guidelines.md](../references/remediation-guidelines.md), [references/algorithm-reference.md](../references/algorithm-reference.md), [references/secure-implementation.md](../references/secure-implementation.md).

## 1. Design Before Editing
For each prioritized finding:
1. **Explain the problem:** Root cause, affected call sites/configs, and why existing behavior fails.
2. **Verify library & runtime compatibility:** Check language runtime, OpenSSL/OS crypto libraries, and third-party dependencies.
3. **Evaluate migration dependencies:**
   - Will existing encrypted records, tokens, or password hashes break if algorithms change?
   - If yes, design versioned envelopes (`v2:alg:...`), dual-read decryption, or lazy password re-hashing on login.
4. **Assess performance & operational trade-offs:** Memory/CPU cost (Argon2id, PBKDF2), TLS ClientHello size (`X25519MLKEM768`), or key/cert size impacts.
5. **Never invent custom crypto:** Use established standard APIs only.

## 2. Prepare Diffs and Rollback Plan
Draft:
- Minimal, clean code or configuration diffs (`git diff` preview)
- Rollback instructions (config backup restore, feature flag / cipher version toggle, canary abort criteria)
- Concrete verification procedure (to be executed in [verification.md](verification.md))

## 3. Mandatory Human Approval Gate
- Present the root cause, diffs, compatibility notes, migration risks, and rollback plan to the user.
- **Wait for explicit human confirmation** before modifying security-sensitive files or configurations.
- **Never** automatically push or deploy changes to production.
