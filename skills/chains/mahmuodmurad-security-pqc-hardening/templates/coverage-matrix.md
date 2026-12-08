# Security coverage matrix

> **How to use this template (agent instructions)**
> 1. At the start of the run (after the intake), copy this file into the user's project as `security/coverage-matrix.md`.
> 2. Fill in the header from the intake answers.
> 3. **Whole layers** that don't apply to the stack (for example no mobile app) go in "Excluded layers", with the reason tied to the intake answer. Delete their tables. Every other row stays.
> 4. Every remaining row MUST end with **exactly one** status from the legend. No empty status, no `TODO`, no `IN-PROGRESS` in the final version.
> 5. `N/A` is allowed only because of the **stack or scope** (an intake answer), never because a rule is hard. Quote the intake answer in the reason.
> 6. Before the final report, re-read `references/00-master-checklist.md` and confirm every relevant ID is here (completeness gate). The rule IDs below are generated from the master checklist and must match it 1:1.

## Header

| Field | Value |
|---|---|
| Project | |
| Repository / commit at start | |
| Date started / finished | |
| Run scope | audit only / audit + fix / greenfield |
| Project type | |
| Stacks (mobile / frontend / backend / DB / hosting) | |
| Auth model | |
| Data sensitivity | |
| Compliance targets | |
| Data confidentiality lifetime (years) | |
| PQC ambition | (a) / (b) / (c) / (d) |
| Constraints (min OS/browser, FIPS, perf, CI) | |
| ASVS level / MASVS profile (XC-SDLC-02) | |
| PQC support last verified (date) | |

## Status legend (exactly one per row)

| Status | Meaning | Evidence required |
|---|---|---|
| `DONE` | The agent implemented the control in this run | file:line and/or commit SHA, plus a test or command output |
| `ALREADY-OK` | The control already existed and was verified | file:line, config value, or command output |
| `N/A` | Not applicable because of stack or scope | Reason that quotes the intake answer (for example "No GraphQL — intake: backend = REST NestJS") |
| `NEEDS-USER-DECISION` | Needs a business, legal, cost, or risk decision, or the run is audit-only and the fix awaits approval | The question for the user + options + recommendation (+ finding ID if audit) |
| `BLOCKED` | Can't be done yet (for example no PQC support on the platform or version, or no access) | Specific reason + what would unblock it + recheck date |

Change tags used in commits and the report map to statuses like this: `[FIXED]` / `[ADDED]` → `DONE`; `[NEEDS-USER-DECISION]` → `NEEDS-USER-DECISION`; `[NOT-POSSIBLE-YET (reason)]` → `BLOCKED`.

## Excluded layers

| Layer / ID prefix | Reason (tied to intake answer) |
|---|---|
| | |

## Coverage summary (fill in at the end; must match the rows)

| Total relevant rules | DONE | ALREADY-OK | N/A | NEEDS-USER-DECISION | BLOCKED |
|---|---|---|---|---|---|
| | | | | | |

Check: DONE + ALREADY-OK + N/A + NEEDS-USER-DECISION + BLOCKED = Total relevant rules.

## Rule rows

<!-- BEGIN RULE ROWS (generated) -->

### Cross-cutting

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| XC-ARCH-01 | MUST |  |  |  |  |  |
| XC-TM-01 | MUST |  |  |  |  |  |
| XC-TM-02 | SHOULD |  |  |  |  |  |
| XC-TM-03 | SHOULD |  |  |  |  |  |
| XC-SDLC-01 | MUST |  |  |  |  |  |
| XC-SDLC-02 | MUST |  |  |  |  |  |
| XC-SDLC-03 | MUST |  |  |  |  |  |
| XC-SDLC-04 | SHOULD |  |  |  |  |  |
| XC-SDLC-05 | MUST |  |  |  |  |  |
| XC-SDLC-06 | MUST |  |  |  |  |  |
| XC-SDLC-07 | SHOULD |  |  |  |  |  |
| XC-SDLC-08 | SHOULD |  |  |  |  |  |
| XC-SEC-01 | MUST |  |  |  |  |  |
| XC-SEC-02 | MUST |  |  |  |  |  |
| XC-SEC-03 | MUST |  |  |  |  |  |
| XC-SEC-04 | MUST |  |  |  |  |  |
| XC-SEC-05 | MUST |  |  |  |  |  |
| XC-SEC-06 | MUST |  |  |  |  |  |
| XC-SUP-01 | MUST |  |  |  |  |  |
| XC-SUP-02 | MUST |  |  |  |  |  |
| XC-SUP-03 | MUST |  |  |  |  |  |
| XC-SUP-04 | SHOULD |  |  |  |  |  |
| XC-SUP-05 | SHOULD |  |  |  |  |  |
| XC-SUP-06 | MUST |  |  |  |  |  |
| XC-SUP-07 | MUST |  |  |  |  |  |
| XC-SUP-08 | MUST |  |  |  |  |  |
| XC-SUP-09 | SHOULD |  |  |  |  |  |
| XC-SUP-10 | SHOULD |  |  |  |  |  |
| XC-SUP-11 | MUST |  |  |  |  |  |
| XC-LOG-01 | MUST |  |  |  |  |  |
| XC-LOG-02 | MUST |  |  |  |  |  |
| XC-LOG-03 | MUST |  |  |  |  |  |
| XC-LOG-04 | MUST |  |  |  |  |  |
| XC-LOG-05 | MUST |  |  |  |  |  |
| XC-LOG-06 | SHOULD |  |  |  |  |  |
| XC-ERR-01 | MUST |  |  |  |  |  |
| XC-ERR-02 | MUST |  |  |  |  |  |
| XC-ERR-03 | MUST |  |  |  |  |  |
| XC-RATE-01 | MUST |  |  |  |  |  |
| XC-RATE-02 | MUST |  |  |  |  |  |
| XC-HDR-01 | MUST |  |  |  |  |  |
| XC-VAL-01 | MUST |  |  |  |  |  |
| XC-VAL-02 | MUST |  |  |  |  |  |
| XC-VAL-03 | MUST |  |  |  |  |  |
| XC-VAL-04 | SHOULD |  |  |  |  |  |
| XC-PRIV-01 | MUST |  |  |  |  |  |
| XC-PRIV-02 | MUST |  |  |  |  |  |
| XC-ACCT-01 | MUST |  |  |  |  |  |
| XC-ACCT-02 | MUST |  |  |  |  |  |
| XC-CRY-01 | MUST |  |  |  |  |  |
| XC-CRY-02 | MUST |  |  |  |  |  |
| XC-CRY-03 | MUST |  |  |  |  |  |
| XC-CRY-04 | MUST |  |  |  |  |  |
| XC-CRY-05 | MUST |  |  |  |  |  |
| XC-DATA-01 | MUST |  |  |  |  |  |
| XC-DATA-02 | MUST |  |  |  |  |  |
| XC-DATA-03 | MUST |  |  |  |  |  |
| XC-DATA-04 | MUST |  |  |  |  |  |
| XC-IR-01 | MUST |  |  |  |  |  |
| XC-IR-02 | MUST |  |  |  |  |  |
| XC-BAK-01 | MUST |  |  |  |  |  |
| XC-BAK-02 | MUST |  |  |  |  |  |

### Mobile

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| MOB-STORE-01 | MUST |  |  |  |  |  |
| MOB-STORE-02 | MUST |  |  |  |  |  |
| MOB-STORE-03 | MUST |  |  |  |  |  |
| MOB-STORE-04 | SHOULD |  |  |  |  |  |
| MOB-STORE-05 | MUST |  |  |  |  |  |
| MOB-STORE-06 | MUST |  |  |  |  |  |
| MOB-NET-01 | MUST |  |  |  |  |  |
| MOB-NET-02 | MUST |  |  |  |  |  |
| MOB-NET-03 | SHOULD |  |  |  |  |  |
| MOB-NET-04 | MUST |  |  |  |  |  |
| MOB-NET-05 | SHOULD |  |  |  |  |  |
| MOB-AUTH-01 | MUST |  |  |  |  |  |
| MOB-AUTH-02 | MUST |  |  |  |  |  |
| MOB-AUTH-03 | MUST |  |  |  |  |  |
| MOB-PLAT-01 | MUST |  |  |  |  |  |
| MOB-PLAT-02 | MUST |  |  |  |  |  |
| MOB-PLAT-03 | MUST |  |  |  |  |  |
| MOB-PLAT-04 | MUST |  |  |  |  |  |
| MOB-PLAT-05 | SHOULD |  |  |  |  |  |
| MOB-WEB-01 | MUST |  |  |  |  |  |
| MOB-WEB-02 | MUST |  |  |  |  |  |
| MOB-WEB-03 | MUST |  |  |  |  |  |
| MOB-WEB-04 | SHOULD |  |  |  |  |  |
| MOB-LEAK-01 | MUST |  |  |  |  |  |
| MOB-LEAK-02 | MUST |  |  |  |  |  |
| MOB-LEAK-03 | SHOULD |  |  |  |  |  |
| MOB-LEAK-04 | MUST |  |  |  |  |  |
| MOB-LEAK-05 | MUST |  |  |  |  |  |
| MOB-PUSH-01 | MUST | push |  |  |  |  |
| MOB-RES-01 | SHOULD |  |  |  |  |  |
| MOB-RES-02 | SHOULD |  |  |  |  |  |
| MOB-RES-03 | SHOULD |  |  |  |  |  |
| MOB-RES-04 | MUST |  |  |  |  |  |
| MOB-RES-05 | MUST |  |  |  |  |  |
| MOB-PRIV-01 | MUST |  |  |  |  |  |
| MOB-PRIV-02 | MUST |  |  |  |  |  |
| MOB-PRIV-03 | MUST |  |  |  |  |  |
| MOB-CODE-01 | MUST |  |  |  |  |  |
| MOB-CODE-02 | MUST |  |  |  |  |  |
| MOB-CODE-03 | MUST |  |  |  |  |  |
| MOB-FLT-01 | MUST | Flutter |  |  |  |  |
| MOB-FLT-02 | MUST | Flutter |  |  |  |  |
| MOB-FLT-03 | SHOULD | Flutter |  |  |  |  |
| MOB-FLT-04 | MUST | Flutter |  |  |  |  |
| MOB-FLT-05 | MUST | Flutter |  |  |  |  |
| MOB-RN-01 | MUST | React Native |  |  |  |  |
| MOB-RN-02 | MUST | React Native |  |  |  |  |
| MOB-RN-03 | MUST | React Native |  |  |  |  |
| MOB-RN-04 | MUST | React Native |  |  |  |  |
| MOB-RN-05 | MUST | React Native |  |  |  |  |
| MOB-RN-06 | MUST | React Native (Expo prebuild/CNG) |  |  |  |  |

### Web frontend

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| FE-XSS-01 | MUST |  |  |  |  |  |
| FE-XSS-02 | SHOULD |  |  |  |  |  |
| FE-XSS-03 | MUST |  |  |  |  |  |
| FE-XSS-04 | MUST |  |  |  |  |  |
| FE-XSS-05 | MUST |  |  |  |  |  |
| FE-CSP-01 | MUST |  |  |  |  |  |
| FE-CSP-02 | MUST |  |  |  |  |  |
| FE-CSP-03 | MUST |  |  |  |  |  |
| FE-CSP-04 | SHOULD |  |  |  |  |  |
| FE-CSP-05 | MUST |  |  |  |  |  |
| FE-CSRF-01 | MUST |  |  |  |  |  |
| FE-CSRF-02 | MUST |  |  |  |  |  |
| FE-CSRF-03 | SHOULD |  |  |  |  |  |
| FE-CLICK-01 | MUST |  |  |  |  |  |
| FE-CORS-01 | MUST |  |  |  |  |  |
| FE-CORS-02 | SHOULD |  |  |  |  |  |
| FE-SRI-01 | MUST |  |  |  |  |  |
| FE-SRI-02 | SHOULD |  |  |  |  |  |
| FE-COOKIE-01 | MUST |  |  |  |  |  |
| FE-COOKIE-02 | MUST |  |  |  |  |  |
| FE-COOKIE-03 | MUST |  |  |  |  |  |
| FE-TOKEN-01 | MUST |  |  |  |  |  |
| FE-TOKEN-02 | MUST |  |  |  |  |  |
| FE-TOKEN-03 | SHOULD |  |  |  |  |  |
| FE-AUTH-01 | MUST |  |  |  |  |  |
| FE-AUTH-02 | MUST |  |  |  |  |  |
| FE-AUTH-03 | SHOULD |  |  |  |  |  |
| FE-AUTH-04 | MUST |  |  |  |  |  |
| FE-DOM-01 | MUST |  |  |  |  |  |
| FE-DOM-02 | MUST |  |  |  |  |  |
| FE-DOM-03 | SHOULD |  |  |  |  |  |
| FE-DOM-04 | MUST |  |  |  |  |  |
| FE-3P-01 | MUST |  |  |  |  |  |
| FE-3P-02 | SHOULD |  |  |  |  |  |
| FE-3P-03 | SHOULD |  |  |  |  |  |
| FE-REDIR-01 | MUST |  |  |  |  |  |
| FE-HDR-01 | MUST |  |  |  |  |  |
| FE-NEXT-01 | MUST | Next.js/SSR |  |  |  |  |
| FE-NEXT-02 | MUST | Next.js/SSR |  |  |  |  |
| FE-NEXT-03 | MUST | Next.js/SSR |  |  |  |  |
| FE-NEXT-04 | MUST | Next.js/SSR |  |  |  |  |
| FE-NEXT-05 | MUST | Next.js/SSR |  |  |  |  |
| FE-NEXT-06 | SHOULD | Next.js/SSR |  |  |  |  |
| FE-BUILD-01 | SHOULD |  |  |  |  |  |
| FE-BUILD-02 | MUST |  |  |  |  |  |
| FE-BUILD-03 | MUST |  |  |  |  |  |
| FE-BUILD-04 | SHOULD | SPA |  |  |  |  |
| FE-BUILD-05 | MUST | SPA |  |  |  |  |
| FE-BUILD-06 | MUST |  |  |  |  |  |
| FE-BUILD-07 | MUST |  |  |  |  |  |

### Backend / API

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| API-AUTHN-01 | MUST |  |  |  |  |  |
| API-AUTHN-02 | MUST |  |  |  |  |  |
| API-AUTHN-03 | MUST |  |  |  |  |  |
| API-AUTHN-04 | SHOULD |  |  |  |  |  |
| API-AUTHN-05 | MUST |  |  |  |  |  |
| API-AUTHN-06 | MUST |  |  |  |  |  |
| API-AUTHN-07 | MUST |  |  |  |  |  |
| API-AUTHN-08 | MUST |  |  |  |  |  |
| API-AUTHN-09 | MUST |  |  |  |  |  |
| API-AUTHN-10 | MUST |  |  |  |  |  |
| API-AUTHN-11 | MUST | MFA |  |  |  |  |
| API-AUTHN-12 | MUST |  |  |  |  |  |
| API-OTP-01 | MUST | OTP |  |  |  |  |
| API-OTP-02 | MUST | OTP |  |  |  |  |
| API-SESS-01 | MUST |  |  |  |  |  |
| API-SESS-02 | MUST |  |  |  |  |  |
| API-SESS-03 | MUST |  |  |  |  |  |
| API-SESS-04 | MUST |  |  |  |  |  |
| API-SESS-05 | MUST |  |  |  |  |  |
| API-AUTHZ-01 | MUST |  |  |  |  |  |
| API-AUTHZ-02 | MUST |  |  |  |  |  |
| API-AUTHZ-03 | MUST |  |  |  |  |  |
| API-AUTHZ-04 | MUST |  |  |  |  |  |
| API-AUTHZ-05 | MUST |  |  |  |  |  |
| API-AUTHZ-06 | MUST | multi-tenant |  |  |  |  |
| API-AUTHZ-07 | MUST |  |  |  |  |  |
| API-ADMIN-01 | MUST | admin/staff |  |  |  |  |
| API-ADMIN-02 | SHOULD | admin/staff |  |  |  |  |
| API-JWT-01 | MUST |  |  |  |  |  |
| API-JWT-02 | MUST |  |  |  |  |  |
| API-JWT-03 | MUST |  |  |  |  |  |
| API-JWT-04 | MUST |  |  |  |  |  |
| API-JWT-05 | MUST |  |  |  |  |  |
| API-JWT-06 | MUST |  |  |  |  |  |
| API-JWT-07 | SHOULD |  |  |  |  |  |
| API-INJ-01 | MUST |  |  |  |  |  |
| API-INJ-02 | MUST |  |  |  |  |  |
| API-INJ-03 | MUST |  |  |  |  |  |
| API-INJ-04 | MUST | LDAP |  |  |  |  |
| API-INJ-05 | MUST |  |  |  |  |  |
| API-INJ-06 | MUST |  |  |  |  |  |
| API-INJ-07 | MUST |  |  |  |  |  |
| API-INJ-08 | MUST |  |  |  |  |  |
| API-SSRF-01 | MUST |  |  |  |  |  |
| API-SSRF-02 | MUST |  |  |  |  |  |
| API-DESER-01 | MUST |  |  |  |  |  |
| API-FILE-01 | MUST |  |  |  |  |  |
| API-FILE-02 | MUST |  |  |  |  |  |
| API-FILE-03 | SHOULD |  |  |  |  |  |
| API-FILE-04 | MUST |  |  |  |  |  |
| API-FILE-05 | MUST |  |  |  |  |  |
| API-FILE-06 | MUST | uploads |  |  |  |  |
| API-FILE-07 | MUST | private files |  |  |  |  |
| API-MASS-01 | MUST |  |  |  |  |  |
| API-LOGIC-01 | MUST |  |  |  |  |  |
| API-LOGIC-02 | MUST |  |  |  |  |  |
| API-LOGIC-03 | MUST |  |  |  |  |  |
| API-LOGIC-04 | MUST |  |  |  |  |  |
| API-GQL-01 | MUST | GraphQL |  |  |  |  |
| API-GQL-02 | SHOULD | GraphQL |  |  |  |  |
| API-GQL-03 | MUST | GraphQL |  |  |  |  |
| API-WS-01 | MUST | WebSocket |  |  |  |  |
| API-WS-02 | MUST | WebSocket |  |  |  |  |
| API-HOOK-01 | MUST |  |  |  |  |  |
| API-HOOK-02 | MUST |  |  |  |  |  |
| API-IDEM-01 | MUST | payments |  |  |  |  |
| API-PAY-01 | MUST | payments |  |  |  |  |
| API-PAY-02 | MUST | payments |  |  |  |  |
| API-PUSH-01 | MUST | push |  |  |  |  |
| API-INV-01 | MUST |  |  |  |  |  |
| API-INV-02 | MUST |  |  |  |  |  |
| API-INV-03 | MUST |  |  |  |  |  |
| API-CFG-01 | MUST |  |  |  |  |  |
| API-CFG-02 | MUST |  |  |  |  |  |
| API-CFG-03 | MUST |  |  |  |  |  |
| API-CFG-04 | MUST | Node.js |  |  |  |  |
| API-CFG-05 | MUST | PHP |  |  |  |  |
| API-CFG-06 | MUST |  |  |  |  |  |
| API-LLM-01 | MUST | AI/LLM |  |  |  |  |
| API-LLM-02 | MUST | AI/LLM |  |  |  |  |
| API-LLM-03 | MUST | AI/LLM |  |  |  |  |
| API-LLM-04 | MUST | AI/LLM |  |  |  |  |
| API-LLM-05 | MUST | AI/LLM |  |  |  |  |
| API-LLM-06 | SHOULD | AI/LLM |  |  |  |  |
| API-CRY-01 | MUST |  |  |  |  |  |
| API-CRY-02 | MUST |  |  |  |  |  |
| API-CRY-03 | MUST |  |  |  |  |  |

### Servers / infra

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| SRV-OS-01 | MUST |  |  |  |  |  |
| SRV-OS-02 | MUST |  |  |  |  |  |
| SRV-OS-03 | MUST |  |  |  |  |  |
| SRV-OS-04 | MUST |  |  |  |  |  |
| SRV-OS-05 | MUST |  |  |  |  |  |
| SRV-OS-06 | SHOULD |  |  |  |  |  |
| SRV-SSH-01 | MUST |  |  |  |  |  |
| SRV-SSH-02 | MUST |  |  |  |  |  |
| SRV-SSH-03 | MUST |  |  |  |  |  |
| SRV-SSH-04 | MUST |  |  |  |  |  |
| SRV-SSH-05 | MUST |  |  |  |  |  |
| SRV-SSH-06 | SHOULD |  |  |  |  |  |
| SRV-DNS-01 | MUST | custom domain |  |  |  |  |
| SRV-DNS-02 | SHOULD | custom domain |  |  |  |  |
| SRV-DNS-03 | MUST | custom domain |  |  |  |  |
| SRV-DNS-04 | MUST | custom domain |  |  |  |  |
| SRV-DNS-05 | MUST | CDN/WAF in front |  |  |  |  |
| SRV-FW-01 | MUST |  |  |  |  |  |
| SRV-FW-02 | SHOULD |  |  |  |  |  |
| SRV-FW-03 | MUST |  |  |  |  |  |
| SRV-FW-04 | MUST | cloud VPC |  |  |  |  |
| SRV-FW-05 | MUST | cloud VPC |  |  |  |  |
| SRV-FW-06 | MUST | hosts you operate |  |  |  |  |
| SRV-TLS-01 | MUST |  |  |  |  |  |
| SRV-TLS-02 | MUST |  |  |  |  |  |
| SRV-TLS-03 | MUST |  |  |  |  |  |
| SRV-TLS-04 | SHOULD |  |  |  |  |  |
| SRV-TLS-05 | MUST |  |  |  |  |  |
| SRV-TLS-06 | MUST |  |  |  |  |  |
| SRV-TLS-07 | MUST |  |  |  |  |  |
| SRV-TLS-08 | MUST |  |  |  |  |  |
| SRV-TLS-09 | MUST |  |  |  |  |  |
| SRV-TLS-10 | MUST |  |  |  |  |  |
| SRV-PROXY-01 | MUST |  |  |  |  |  |
| SRV-PROXY-02 | MUST |  |  |  |  |  |
| SRV-PROXY-03 | MUST |  |  |  |  |  |
| SRV-PROXY-04 | MUST |  |  |  |  |  |
| SRV-PROXY-05 | SHOULD |  |  |  |  |  |
| SRV-PROXY-06 | MUST |  |  |  |  |  |
| SRV-PROXY-07 | MUST |  |  |  |  |  |
| SRV-PROXY-08 | MUST |  |  |  |  |  |
| SRV-PROXY-09 | SHOULD |  |  |  |  |  |
| SRV-BAN-01 | SHOULD | hosts you operate |  |  |  |  |
| SRV-BAN-02 | MUST |  |  |  |  |  |
| SRV-CTR-01 | MUST |  |  |  |  |  |
| SRV-CTR-02 | MUST |  |  |  |  |  |
| SRV-CTR-03 | MUST |  |  |  |  |  |
| SRV-CTR-04 | MUST |  |  |  |  |  |
| SRV-CTR-05 | MUST |  |  |  |  |  |
| SRV-CTR-06 | MUST |  |  |  |  |  |
| SRV-CTR-07 | SHOULD |  |  |  |  |  |
| SRV-CTR-08 | MUST |  |  |  |  |  |
| SRV-CTR-09 | MUST |  |  |  |  |  |
| SRV-K8S-01 | MUST | Kubernetes |  |  |  |  |
| SRV-K8S-02 | MUST | Kubernetes |  |  |  |  |
| SRV-K8S-03 | MUST | Kubernetes |  |  |  |  |
| SRV-K8S-04 | MUST | Kubernetes |  |  |  |  |
| SRV-K8S-05 | MUST | Kubernetes |  |  |  |  |
| SRV-K8S-06 | SHOULD | Kubernetes |  |  |  |  |
| SRV-K8S-07 | MUST | Kubernetes |  |  |  |  |
| SRV-K8S-08 | SHOULD | Kubernetes |  |  |  |  |
| SRV-K8S-09 | MUST | Kubernetes |  |  |  |  |
| SRV-CLOUD-01 | MUST |  |  |  |  |  |
| SRV-CLOUD-02 | MUST |  |  |  |  |  |
| SRV-CLOUD-03 | MUST |  |  |  |  |  |
| SRV-CLOUD-04 | MUST |  |  |  |  |  |
| SRV-CLOUD-05 | MUST |  |  |  |  |  |
| SRV-CLOUD-06 | SHOULD |  |  |  |  |  |
| SRV-CLOUD-07 | MUST |  |  |  |  |  |
| SRV-CLOUD-08 | MUST | serverless |  |  |  |  |
| SRV-CLOUD-09 | MUST | object storage |  |  |  |  |
| SRV-WAF-01 | SHOULD |  |  |  |  |  |
| SRV-WAF-02 | SHOULD |  |  |  |  |  |
| SRV-WAF-03 | MAY |  |  |  |  |  |
| SRV-CDN-01 | MUST | CDN/caching proxy |  |  |  |  |
| SRV-PATCH-01 | MUST |  |  |  |  |  |
| SRV-PATCH-02 | MUST |  |  |  |  |  |
| SRV-PATCH-03 | MUST |  |  |  |  |  |

### Databases

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| DB-NET-01 | MUST |  |  |  |  |  |
| DB-NET-02 | MUST |  |  |  |  |  |
| DB-TLS-01 | MUST |  |  |  |  |  |
| DB-TLS-02 | MUST |  |  |  |  |  |
| DB-TLS-03 | SHOULD |  |  |  |  |  |
| DB-ENC-01 | MUST |  |  |  |  |  |
| DB-ENC-02 | MUST | sensitive data |  |  |  |  |
| DB-ENC-03 | SHOULD |  |  |  |  |  |
| DB-ENC-04 | MUST |  |  |  |  |  |
| DB-PRIV-01 | MUST |  |  |  |  |  |
| DB-PRIV-02 | MUST |  |  |  |  |  |
| DB-PRIV-03 | MUST |  |  |  |  |  |
| DB-PRIV-04 | MUST |  |  |  |  |  |
| DB-QRY-01 | MUST |  |  |  |  |  |
| DB-RLS-01 | MUST | PostgreSQL multi-tenant |  |  |  |  |
| DB-RLS-02 | MUST | Supabase |  |  |  |  |
| DB-RLS-03 | MUST |  |  |  |  |  |
| DB-FB-01 | MUST | Firebase |  |  |  |  |
| DB-FB-02 | MUST | Firebase |  |  |  |  |
| DB-FB-03 | SHOULD | Firebase |  |  |  |  |
| DB-FB-04 | MUST | Firebase |  |  |  |  |
| DB-REDIS-01 | MUST | Redis |  |  |  |  |
| DB-REDIS-02 | MUST | Redis |  |  |  |  |
| DB-REDIS-03 | MUST | Redis |  |  |  |  |
| DB-MONGO-01 | MUST | MongoDB |  |  |  |  |
| DB-MONGO-02 | MUST | MongoDB |  |  |  |  |
| DB-MYSQL-01 | MUST | MySQL |  |  |  |  |
| DB-BAK-01 | MUST |  |  |  |  |  |
| DB-BAK-02 | MUST |  |  |  |  |  |
| DB-BAK-03 | SHOULD |  |  |  |  |  |
| DB-AUD-01 | MUST |  |  |  |  |  |
| DB-AUD-02 | SHOULD |  |  |  |  |  |
| DB-RET-01 | MUST |  |  |  |  |  |
| DB-RET-02 | MUST |  |  |  |  |  |
| DB-RET-03 | MUST |  |  |  |  |  |
| DB-RET-04 | MUST |  |  |  |  |  |
| DB-CFG-01 | MUST |  |  |  |  |  |

### Post-quantum crypto

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| PQC-INV-01 | MUST |  |  |  |  |  |
| PQC-INV-02 | MUST |  |  |  |  |  |
| PQC-INV-03 | MUST |  |  |  |  |  |
| PQC-INV-04 | MUST |  |  |  |  |  |
| PQC-INV-05 | MUST |  |  |  |  |  |
| PQC-INV-06 | SHOULD |  |  |  |  |  |
| PQC-AGI-01 | MUST |  |  |  |  |  |
| PQC-AGI-02 | MUST |  |  |  |  |  |
| PQC-AGI-03 | MUST |  |  |  |  |  |
| PQC-AGI-04 | MUST |  |  |  |  |  |
| PQC-AGI-05 | MUST |  |  |  |  |  |
| PQC-AGI-06 | MUST |  |  |  |  |  |
| PQC-HYB-01 | MUST |  |  |  |  |  |
| PQC-HYB-02 | MUST |  |  |  |  |  |
| PQC-HYB-03 | SHOULD |  |  |  |  |  |
| PQC-HYB-04 | MUST |  |  |  |  |  |
| PQC-SYM-01 | MUST |  |  |  |  |  |
| PQC-TLS-01 | MUST |  |  |  |  |  |
| PQC-TLS-02 | MUST |  |  |  |  |  |
| PQC-TLS-03 | MUST |  |  |  |  |  |
| PQC-TLS-04 | MUST |  |  |  |  |  |
| PQC-TLS-05 | MUST |  |  |  |  |  |
| PQC-SSH-01 | MUST |  |  |  |  |  |
| PQC-SSH-02 | SHOULD |  |  |  |  |  |
| PQC-VPN-01 | MUST | VPN |  |  |  |  |
| PQC-SRV-01 | MUST |  |  |  |  |  |
| PQC-SRV-02 | MUST |  |  |  |  |  |
| PQC-SRV-03 | MUST |  |  |  |  |  |
| PQC-DB-01 | SHOULD |  |  |  |  |  |
| PQC-APP-01 | MUST | (ambition ≥ c, or data lifetime ≥ 10 y) |  |  |  |  |
| PQC-APP-02 | SHOULD |  |  |  |  |  |
| PQC-APP-03 | MUST |  |  |  |  |  |
| PQC-APP-04 | MUST |  |  |  |  |  |
| PQC-APP-05 | SHOULD |  |  |  |  |  |
| PQC-SIG-01 | MUST | (if you sign code or firmware) |  |  |  |  |
| PQC-SIG-02 | MUST |  |  |  |  |  |
| PQC-SIG-03 | SHOULD |  |  |  |  |  |
| PQC-SIG-04 | MAY |  |  |  |  |  |
| PQC-SIG-05 | MUST |  |  |  |  |  |
| PQC-PKI-01 | MUST |  |  |  |  |  |
| PQC-PKI-02 | SHOULD |  |  |  |  |  |
| PQC-MOB-01 | MUST | iOS |  |  |  |  |
| PQC-MOB-02 | MUST | Android |  |  |  |  |
| PQC-MOB-03 | MUST | Flutter / React Native |  |  |  |  |
| PQC-WEB-01 | MUST |  |  |  |  |  |
| PQC-WEB-02 | MUST |  |  |  |  |  |
| PQC-BE-01 | MUST | Node.js |  |  |  |  |
| PQC-BE-02 | MUST | Python |  |  |  |  |
| PQC-BE-03 | MUST | Go |  |  |  |  |
| PQC-BE-04 | MUST | Java/Kotlin |  |  |  |  |
| PQC-BE-05 | MUST | .NET |  |  |  |  |
| PQC-BE-06 | MUST | PHP / Ruby / others |  |  |  |  |
| PQC-KMS-01 | MUST |  |  |  |  |  |
| PQC-TEST-01 | MUST |  |  |  |  |  |
| PQC-TEST-02 | SHOULD |  |  |  |  |  |
| PQC-TEST-03 | MUST |  |  |  |  |  |
| PQC-MON-01 | SHOULD |  |  |  |  |  |
| PQC-MON-02 | MUST |  |  |  |  |  |
| PQC-MON-03 | SHOULD |  |  |  |  |  |
| PQC-CNSA-01 | MUST | (ambition = d) |  |  |  |  |
| PQC-FIPS-01 | MUST | (FIPS required) |  |  |  |  |

### Verification / CI

| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |
|---|---|---|---|---|---|---|
| VER-SAST-01 | MUST |  |  |  |  |  |
| VER-SAST-02 | SHOULD |  |  |  |  |  |
| VER-SCA-01 | MUST |  |  |  |  |  |
| VER-SECRET-01 | MUST |  |  |  |  |  |
| VER-CRYPTO-01 | SHOULD |  |  |  |  |  |
| VER-DAST-01 | SHOULD |  |  |  |  |  |
| VER-MOB-01 | MUST | mobile |  |  |  |  |
| VER-CTR-01 | MUST | containers |  |  |  |  |
| VER-IAC-01 | MUST | IaC |  |  |  |  |
| VER-TLS-01 | MUST | servers |  |  |  |  |
| VER-EXT-01 | MUST |  |  |  |  |  |
| VER-SBOM-01 | MUST |  |  |  |  |  |
| VER-SIGN-01 | SHOULD |  |  |  |  |  |
| VER-GATE-01 | MUST |  |  |  |  |  |
| VER-TEST-01 | MUST |  |  |  |  |  |
| VER-DOD-01 | MUST |  |  |  |  |  |
| VER-COV-01 | MUST |  |  |  |  |  |

<!-- END RULE ROWS (generated) -->
