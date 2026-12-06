# Risk model

`emit.py assess()` computes everything below deterministically. Your job is to feed it the right inputs (profile and per-asset overrides in `triage.json`), not to hand-assign severities.

## Quantum status (from scan)
- **vulnerable:** Shor breaks it (RSA, ECDSA/ECDH, EdDSA, X25519/X448, finite-field DH).
- **broken:** already broken or deprecated classically (MD5, SHA-1, DES/3DES, RC4, Blowfish, AES-ECB, RSA-1024, DSA, TLS < 1.2, SHA-1/MD5-signed certs).
- **weakened:** Grover halves strength (AES-128, SHA-256). Fine under NIST, non-compliant under CNSA/ASD.
- **safe:** ML-KEM, ML-DSA, SLH-DSA, LMS/XMSS, hybrids, AES-256, SHA-384+.
- **unknown:** couldn't tell (e.g. bare `AES`, encrypted keystores). Read the code and set `quantum_status` / `notes` in an override.

## Function (drives HNDL)
- **confidentiality:** key exchange, encryption, protocols (via their KEX). **Harvest-now-decrypt-later applies:** traffic and ciphertext recorded today can be decrypted later.
- **authentication:** signatures and certificates. An attack needs a CRQC *at the time of forgery*, so urgency comes from trust lifetime (root CAs, firmware/code signing, signed archives, long-lived documents).
- **integrity:** hashes and MACs. **other:** libraries etc.

For RSA/EC keys, the engine infers function from call sites (encrypt/derive → confidentiality; sign/verify/cert/JWT → authentication). Override it when the code says otherwise.

## Mosca: X + Y > Z
- **X:** how long the protection must hold. Confidentiality: `data_shelf_life_years` (profile default, per-asset override). Certificates: remaining validity, at least 10 years for CAs. Other signatures: `signature_lifetime_years` (default 1).
- **Y:** migration time = effort (S 0.25 · M 0.75 · L 1.5 · XL 3 years) + `org_lead_time_years` (default 1). Override with `migration_years`.
- **Z:** `crqc_year − current year`. The default `crqc_year` is **2032**, a planning assumption (not a prediction) that sits before most regulatory deadlines. Use 2030 for a conservative org or 2035 for a relaxed one, and say which in assumptions.
- **margin = X + Y − Z.** A margin > 0 on a vulnerable/broken asset means **exposed**. The report labels confidentiality exposure "HNDL" and authentication exposure "trust outlives CRQC".

## Severity rubric
| Severity | When |
|---|---|
| **Critical** | Committed private key/keystore in prod/CI context · broken crypto protecting confidentiality in prod · HNDL-exposed confidentiality asset handling sensitive data in prod |
| **High** | Vulnerable confidentiality asset in prod · vulnerable long-lived authentication (CA, code signing, Mosca-exposed) · broken crypto elsewhere · TLS ≤ 1.2 caps that block hybrid KEX · private key in test context |
| **Medium** | Vulnerable short-lived authentication · crypto library without a PQC path · weakened under CNSA/ASD · PQC below the regime's floor · unknown |
| **Low** | Weakened under NIST-only · unknown libraries |
| **Info** | Quantum-safe and compliant (positive inventory; shown as "Already quantum-safe") |

Test/example/docs contexts drop one level, except secrets.

Two calibration flags in `asset_overrides` keep severity honest:
- `"classical_fallback": true`: the endpoint already prefers a hybrid PQ group by default, and this classical group (X25519, P-256) only serves clients that can't do PQ. The residual risk is legacy clients, which is Medium; raise it again only if your client mix is mostly legacy. Without this flag a server that is already doing the right thing gets a Critical, which misleads executives.
- A library with no PQC path (NSS, Nettle, Mbed TLS) that the project uses **only for symmetric ciphers, hashes or KDFs** is not quantum-exposed. Set `"quantum_status": "safe"` with a `notes` reason rather than letting it read as vulnerable.
- Quantum-safe algorithms that FIPS 140-3/CNSA don't approve (Argon2, scrypt, bcrypt, Serpent, Twofish, Camellia) score Medium automatically when FIPS is required or CNSA is in scope, so don't hand-set their severity.
- `"upstream_fixture": true`: a committed key in the test fixtures of a third-party project the user deploys but doesn't develop (reviewing upstream Caddy, nginx, a library). It isn't in the shipped artefact, so it is Low. In the user's own repos, test keys stay Critical/High, because they get copied into real environments. Overriding `severity` directly is allowed but should be rare: say why in `notes`.

**Score** (sort order) = severity weight + Mosca margin (±10) + deadline proximity (up to 10). **Readiness /100** = 100 − weighted risk density (lightly smoothed, so a three-asset repo with one finding doesn't read 0). Use it for trends between scans, not as an absolute grade.

## Confirm-the-profile questions (one round)
Pre-fill each with your inference from `signals` and the code:
1. Regimes (see `regimes.md` §4 for mapping signals → regimes).
2. Longest confidentiality need of the data here, in years. Hints: card data / PCI → 7–10; health → 20+; government/classified → 25+; session-only data → 1–2; financial records retention (look for `RETENTION`/archive) → the retention period.
3. FIPS 140-3 required? (yes / no / some environments)
4. Exposure: internet-facing / partner / internal, plus sector.

Map answers to `profile`: `regimes`, `data_shelf_life_years`, `fips_required`, `sensitive_data`, `assumptions[]`, `confirmed_by_user: true`.

## False-positive patterns to dismiss
- Algorithm names in comments, docs strings, enums, error messages, i18n files.
- Allow-lists for *verification* of third-party tokens you don't issue (they still belong in vendor asks).
- Test vectors and fixtures (but **keep** committed private keys, at Critical/High).
- Generated code (protobuf descriptors, OpenAPI clients) unless it is the real call site.
- `SHA-1`/`MD5` used for non-security purposes (cache keys, ETags, git object ids). Dismiss with the reason, or lower it with a `notes` override. Still recommend replacing MD5 in a FIPS context.
