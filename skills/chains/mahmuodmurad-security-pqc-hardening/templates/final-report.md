# Security & PQC hardening report

> **Agent instructions:** copy this to `security/final-report.md` in the user's project and fill in **every** section. Use rule IDs from `references/00-master-checklist.md`, which are the same IDs as in `security/coverage-matrix.md`. Don't leave placeholders. Write "None" where a section is empty.

| Field | Value |
|---|---|
| Date | |
| Run scope | audit only / audit + fix / greenfield |
| Commit range | `<start-sha>..<end-sha>` (or "uncommitted working tree") |
| Agent / skill version | security-pqc-hardening vX.Y.Z |
| ASVS level / MASVS profile | |
| PQC support last verified | YYYY-MM-DD (sources in Appendix B) |

## 1. Summary

3–6 sentences: what was in scope, overall posture before and after, the most important fixes, the most important open risks, and PQC status in one line.

## 2. Completeness gate (coverage numbers)

- [ ] Re-read `references/00-master-checklist.md` in full on: YYYY-MM-DD
- [ ] Every relevant rule ID is in `security/coverage-matrix.md`
- [ ] No row has an empty, `TODO`, or `IN-PROGRESS` status
- [ ] Every `N/A` cites an intake answer; none is N/A because the rule was "hard"

| Total relevant rules | DONE | ALREADY-OK | N/A | NEEDS-USER-DECISION | BLOCKED |
|---|---|---|---|---|---|
| | | | | | |

Excluded layers (whole prefix not applicable): `<prefix>` — reason.

## 3. Findings by severity

Severity rubric: `references/08-verification-ci.md`.

### Critical
| # | Rule ID | Finding | Location (file:line / endpoint) | Evidence | Status |
|---|---|---|---|---|---|

### High
| # | Rule ID | Finding | Location | Evidence | Status |
|---|---|---|---|---|---|

### Medium
| # | Rule ID | Finding | Location | Evidence | Status |
|---|---|---|---|---|---|

### Low
| # | Rule ID | Finding | Location | Evidence | Status |
|---|---|---|---|---|---|

## 4. What was changed

| Tag | Rule ID(s) | Change | Files / commit | Test or verification evidence |
|---|---|---|---|---|
| [FIXED] | | | | |
| [ADDED] | | | | |

## 5. Needs a user decision

| Rule ID | Question | Options | Recommendation | Impact if deferred |
|---|---|---|---|---|
| [NEEDS-USER-DECISION] | | | | |

## 6. Not possible yet (blocked)

| Rule ID | Tag | Reason | What would unblock it | Recheck date |
|---|---|---|---|---|
| | [NOT-POSSIBLE-YET (reason)] | | | |

## 7. PQC status per layer

| Layer | Key exchange (TLS/SSH/DB) | App-level encryption | Signatures | Status | Evidence (command output / config) |
|---|---|---|---|---|---|
| Web edge / CDN / LB | e.g. X25519MLKEM768 negotiated | — | classical certificates (PQC-PKI-01) | DONE / BLOCKED | `openssl s_client ... -groups X25519MLKEM768` output |
| Mobile (iOS) | | | | | |
| Mobile (Android) | | | | | |
| Backend runtime(s) | | | | | |
| Service-to-service | | | | | |
| Databases | | | | | |
| SSH / admin access | | | | | |
| VPN / tunnels | | | | | |
| KMS / HSM | | | | | |
| CI/CD signing | | | | | |

**Not claimed:** say plainly what is still classical (for example "public TLS certificates and JWT signatures remain classical"). Write "key exchange is hybrid post-quantum on X and Y", never "the app is quantum-proof".

### Still classical, and why (PQC-INV-05)

Every `TODO(pqc)` marker in the code appears here, and nowhere else is a blocked item hidden.

| What | Where (`file:line`) | Why | Unblocked by (library / version / provider) | Recheck date |
|---|---|---|---|---|

### Outside the repo

| System (CDN, LB, managed DB, KMS, IdP, VPN gateway, partner API) | Current | Needed | Owner | How to check |
|---|---|---|---|---|

### Key rotation and data migration steps (PQC-SIG-05, PQC-APP-03)

One block per real key or data set. Steps only; nothing here was executed by the agent.

```
### Rotate <key name> (<purpose>) from <old alg> to <new alg>
Owner: <team>   Lives in: <KMS ARN / Vault path / secret name — never the value>
1. Create the new key in <KMS/HSM> with spec <ML_DSA_65 / ...>; record its key ID.
2. Publish the new public key to verifiers (<JWKS / trust bundle / config>) next to the old one. Deploy.
3. Confirm every verifier accepts it (<test command or metric>).
4. Switch the signer/encryptor to the new key ID via <config key>. Deploy.
5. Wait <longest lifetime of artifacts made with the old key> (+ backup retention for encryption keys).
6. Remove the old public key from verifiers; disable (don't delete) the old private key.
7. After <retention period>, delete per policy.
Rollback: set <config key> back to the old key ID (the old key stays enabled until step 6).
Data migration: <job name> — dry-run command, run command, progress metric, when old keys can be disabled.
```

**HNDL exposure remaining:** list the data flows whose confidentiality lifetime exceeds the migration horizon and that are still classical-only, with their recheck dates.

## 8. CBOM summary

Full inventory: `security/cbom.json` (CycloneDX) or `security/cbom.md`.

| Category | Count | Quantum-vulnerable (RSA/ECC) | Hybrid PQ | PQ only | Symmetric/hash (OK) |
|---|---|---|---|---|---|
| TLS endpoints (inbound) | | | | | |
| TLS clients (outbound) | | | | | |
| SSH | | | | | |
| Certificates | | | | | |
| KMS/HSM keys | | | | | |
| Signing keys (code/JWT/webhooks/docs) | | | | | |
| App-level encryption | | | | | |
| Password hashing | | | | | n/a |

Libraries and versions that matter for PQC (OpenSSL, BoringSSL/AWS-LC, Go, JDK, .NET, Node, pyca, Bouncy Castle, CryptoKit): ___

## 9. Compliance mapping (from XC-DATA-03)

| Framework | Requirement | Rule IDs | Status |
|---|---|---|---|

The agent isn't a lawyer. Legal interpretations are marked NEEDS-USER-DECISION.

## 10. Deployment order and rollback (XC-SDLC-06)

| # | Change (rule IDs) | Depends on | Lockout risk? | Rollback |
|---|---|---|---|---|

## 11. Manual actions for the owner

Settings the agent can't apply from the repo (provider consoles, MFA enrollment, credential rotation, registrar locks, app-store settings).

| # | Action | Where | Rule IDs | Done? |
|---|---|---|---|---|

## 12. Residual and accepted risks (XC-SUP-11)

| Risk / advisory | Why it remains | Compensating controls | Owner | Revisit date or trigger |
|---|---|---|---|---|

## 13. Not verified

What the agent could not check (no access, no network, tool missing, production-only behavior) and how the owner can check it. Never guess.

| Item | Rule IDs | Reason not verified | How to verify |
|---|---|---|---|

## 14. Checked and fine

Areas reviewed and found correct, with evidence (so they aren't re-audited without reason).

## 15. Next steps (prioritized)

1. …
2. …
3. …

**Next PQC re-verification date (PQC-MON-02):** YYYY-MM-DD
**Recommended next professional review:** penetration test / audit scope suggestions.

## Appendix A — Tool runs

| Tool | Version | Command | Result | Report location |
|---|---|---|---|---|
| gitleaks | | | | |
| Semgrep / CodeQL | | | | |
| OSV-Scanner / ecosystem SCA | | | | |
| Trivy / Checkov | | | | |
| OWASP ZAP | | | | |
| MobSF | | | | |
| testssl.sh / ssh-audit | | | | |
| PQ negotiation check | | | | |

## Appendix B — Sources checked for PQC claims in this run

| Platform | Claim | Source URL | Date checked |
|---|---|---|---|

---

*This report doesn't replace a professional penetration test or audit. PQC support changes quickly, so re-verify before production rollout. The project owner remains responsible for production changes.*
