# Classification, priority, and triage

How a finding gets its status, how priority is set, and how your judgment is recorded so it
survives a re-run.

## Two profiles

| Profile | For | What changes |
|---|---|---|
| `general` (default) | Commercial and other non-NSS systems | Hybrid and smaller PQC parameter sets are a good outcome. Symmetric and hash items below CNSA sizes are listed for information (P4) |
| `nss` | National Security Systems, and suppliers contractually held to CNSA | CNSA parameter sets are requirements: `pqc` and `symmetric-review` items become P2 work |

If nothing says which applies, use `general` and say so in the report's scope. Signals for
`nss`: the user says NSS, DoD/DoW, IC, CNSSP 15, CNSA compliance, or a contract clause that
names them. A defense contractor's commercial product is not automatically NSS: ask.

## Statuses

| Status | Meaning | Examples |
|---|---|---|
| `fix-now` | Weak or deprecated today, quantum or not. Ordinary hygiene; nothing about PQC blocks it | TLS 1.0/1.1, SSLv3, RC4, 3DES, MD5 or SHA-1 in signatures, DH under 2048 bits, IKE groups 22 to 24, verification switched off, a private key in the repo |
| `replace` | Quantum-vulnerable and not approved even as an interim under CNSA 1.0 | P-256, X25519, Ed25519, DSA, RSA or DH from 2048 to 3071 bits, static-RSA TLS suites |
| `interim` | CNSA 1.0 approved classical. Acceptable while PQC is unavailable; still quantum-vulnerable | P-384 ECDH/ECDSA, RSA or DH of 3072 bits and up, TLS 1.2 with CNSA 1.0 suites |
| `pqc` | Quantum-resistant but hybrid or below the CNSA 2.0 parameter set | X25519MLKEM768, SecP384r1MLKEM1024, ML-KEM-768, ML-DSA-65, SLH-DSA, sntrup761x25519 |
| `cnsa2` | Meets CNSA 2.0 | ML-KEM-1024, ML-DSA-87, LMS/XMSS (signing firmware and software), AES-256, SHA-384/512, TLS 1.3 as a protocol version |
| `symmetric-review` | Symmetric or hash below CNSA sizes. Not quantum-broken | AES-128, SHA-256, HMAC-SHA-256, ChaCha20-Poly1305 |
| `unknown` | Cryptography is used but the algorithm or size is not visible statically | RS256 with the key elsewhere, a `cosign sign` step, a keystore file, a TLS listener on defaults |
| `practice` | Not an algorithm verdict: a habit that weakens the system or slows the transition | A hand-rolled cipher, a signature column sized for ECDSA, a certificate pin in a mobile app, a certificate compiled into source |

Findings from the practice areas (`references/practice-areas.md`) also carry a `practice`
field: `custody`, `implementation`, or `agility`. A key in the wrong place (committed,
base64 in a manifest, a literal in code) is `fix-now` with `practice: custody`. A boot or
firmware signature type keeps its algorithm status and adds `practice: agility`.

`quantum_vulnerable: true` is a separate fact from status. P-384 is `interim` and
quantum-vulnerable; AES-128 is `symmetric-review` and not. When someone asks "what breaks when
a quantum computer arrives", the answer is every finding with that flag, whatever its status.

## Why priority is not just status

Two different quantum risks, on two different clocks:

- **Key establishment (confidentiality).** Traffic recorded today can be decrypted once a
  capable quantum computer exists (harvest now, decrypt later). The exposure has already
  started, and it scales with how long the data must stay secret. This is why key exchange
  outranks signatures by default, and why the advisory flags "data needing long term
  protection".
- **Signatures and certificates (authenticity).** A forgery needs the quantum computer at the
  time of the attack, so a short-lived session token signed with RSA is not exposed today.
  Signatures become urgent when they must be trusted for a long time (firmware and software
  signing, roots of trust, signed records kept for years) or when replacing them is slow
  (anything burned into devices, anything other parties pin).

The scanner's starting priority:

| Priority | Scanner rule |
|---|---|
| P1 | `fix-now` (except low-confidence hash hits): weak against an attacker today, no quantum computer needed. This includes any key or signing secret held in the repo, whatever its algorithm. Under `nss`, also `replace` on key establishment, because it is outside CNSA 1.0 as well |
| P2 | Quantum-vulnerable key establishment or protocol version (`replace`, `interim`, or `unknown`): the harvest-now-decrypt-later exposure. `replace` or `unknown` on a CA certificate or on code signing. A `replace` key whose use the scanner could not see. Low-confidence `fix-now` hashes. Hand-rolled cryptography candidates (`practice: implementation`), until you have read them. Under `nss`, all other `replace`, plus `pqc` and `symmetric-review` |
| P3 | Other `replace` and `interim` signatures, certificates, and tokens; other `unknown`; a classical group kept as fallback behind a PQ group; agility findings (fixed-size fields, pins, embedded anchors) |
| P4 | `symmetric-review` under `general`; anything in tests, examples, or fixtures |
| - | `pqc` under `general`, `cnsa2`, and anything dismissed in triage |

P1 is deliberately narrow. A sound classical algorithm such as X25519 or ECDSA P-256 is not an
emergency, and ranking it beside 1024-bit DH leaves a team unable to tell what to do first.
It reaches P1 only when you raise it in triage with evidence about what it protects.

Then you adjust, because the scanner cannot see what the advisory tells you to weigh. Raise an
item when the evidence shows: it protects data that must stay confidential or verifiable for
years; it is internet-facing or mission critical; many other systems depend on it (a shared
gateway, an internal CA, a signing key). Lower it when the code is unreachable, dev-only, or
the data is public and short-lived. Every change of priority gets a one-line reason in triage.
Where the evidence is missing, do not guess the lifetime or exposure: keep the scanner's
priority and put the question in the report.

## triage.json

The scan is regenerated on every run. `pqc/triage.json` is the part you write. The scanner
merges it by stable finding id, so judgment survives re-runs and every number in the report
still comes from the script.

```json
{
  "dispositions": {
    "PQC-1a2b3c4d": {
      "disposition": "confirmed",
      "priority": "P1",
      "reason": "Signs shipment manifests that must verify for 10 years (README.md:7).",
      "exposure": "internet-facing",
      "data_lifetime": "10 years",
      "owner": "@team/edge",
      "action": 4
    },
    "PQC-5e6f7a8b": {
      "disposition": "false-positive",
      "reason": "MD5 builds an ETag for a cache; not a security control (src/cache.ts:5)."
    }
  },
  "added": [
    {
      "surface": "tls", "function": "protocol", "algorithm": "TLS",
      "parameter": "terminated at a vendor load balancer", "status": "unknown",
      "path": "deploy/README.md", "line": 14, "priority": "P2",
      "note": "TLS for the public API terminates on an appliance configured outside this repo."
    }
  ]
}
```

- `disposition`: `confirmed`, `false-positive`, `out-of-scope`, `accepted-risk`, `needs-info`.
  `false-positive`, `out-of-scope`, and `accepted-risk` need a `reason`; the script rejects
  them without one (exit 3).
- `false-positive` and `out-of-scope` leave the counts. `accepted-risk` stays counted: someone
  decided to live with it, which is different from it not existing.
- `added` records what you found by hand (see where-to-look.md). `status` must be one of the
  eight above; `surface` and `function` use the scanner's vocabulary
  (surfaces: tls, ssh, ipsec-vpn, wifi, pki-cert, code-signing, token-signing, key-material,
  app-crypto, datastore-link, storage-schema, trust-pinning; functions: key-establishment, signature, certificate, protocol,
  hash, symmetric, authentication, asymmetric).
- An added item may set `"practice": "custody" | "implementation" | "agility"` so it is
  counted in its practice area (a record format with no algorithm identifier, a size limit in
  an API schema, a key copied into an image).
- Ids that no longer match a finding are reported as orphans: the code changed or the issue was
  fixed. Remove them once you have confirmed which.

## Common false positives and how to tell

| Hit | Not a finding when | Still a finding when |
|---|---|---|
| MD5 or SHA-1 | Cache keys, ETags, dedup of public content, git object ids, a protocol that mandates it (and is itself tracked) | It feeds a signature, a MAC, a certificate, a password or token check, or an integrity check an attacker could target |
| SHA-256, AES-128, HS256 | `general` profile: informational | `nss` profile |
| RS256/ES256 string | A list of algorithms the code rejects, a test, an OpenAPI enum of what a third party sends | The algorithm the service signs or accepts |
| Curve or cipher name | A deny list, a compatibility table, documentation | An allow list, a default, a generated key |
| Verification disabled | Test code talking to a local fixture | Anything reachable in production, including "temporary" partner workarounds |
| Private key in repo | A throwaway key generated for tests and used nowhere else (still say so) | Anything else: treat as compromised whatever its algorithm |
| Hardcoded signing secret | A test fixture, a documented placeholder the deployment overrides and the code refuses to start with | A literal the running service would sign or verify with |
| Hand-rolled candidate | The function wraps a library call; the constant table is in a vendored, maintained dependency | The file implements the cipher, hash, padding, or key agreement itself |
| Fixed-size field | The column holds an identifier or a digest that will not change; the value is truncated by design | It stores a signature, public key, ciphertext, certificate, or signed token whose algorithm is on the replace list |
| Pin or verification hook | The hook adds checks on top of normal chain validation and assumes no key type | It compares against a fixed key, certificate, or fingerprint that a migration will change |

A dismissed finding is a claim that you read the code. Cite the line that shows why.
