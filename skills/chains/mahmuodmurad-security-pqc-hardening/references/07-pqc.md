# 07 — Post-quantum cryptography (PQC): threat model, standards, playbook, per-layer guidance

> Open this file whenever the intake's **PQC ambition** is (a)–(d), when data must stay confidential for **5+ years**, or when any TLS, SSH, KMS, signing, or encryption code is touched.
> **Last verified: 2026-12-07 (rows and rules marked "checked 2026-12-08" were re-verified in 1.2.0).** PQC support changes every few months. Before you recommend a version, **re-check the "Source" link** in the status tables below. If the current official docs disagree with this file, the docs win. Record the date you checked in the final report.
> Status words used here: **GA** (generally available, on by default or a supported API) · **OPT-IN** (available, needs config) · **PREVIEW/EXPERIMENTAL** · **DRAFT** (standard not final) · **UNVERIFIED** (couldn't be confirmed from an official source on the verification date; the agent MUST check before relying on it).

---

## 1. Threat model: why key exchange is urgent and signatures are less urgent

| Threat | What the attacker does | When it hurts | Urgency |
|---|---|---|---|
| **Harvest now, decrypt later (HNDL)** | Records encrypted traffic or ciphertext **today** (TLS, SSH, VPN, backups, messages). Decrypts it once a cryptographically relevant quantum computer (CRQC) exists, by breaking the ECDH or RSA key exchange or key wrapping with Shor's algorithm. | **Retroactively.** Data captured today is exposed in the future. | **High now** for any data whose confidentiality lifetime extends past the CRQC horizon. |
| **Future signature forgery** | Once a CRQC exists, forges RSA, ECDSA, or EdDSA signatures: fake certificates, code updates, tokens, documents. | **Only after** a CRQC exists. Past signatures verified in the past aren't affected (except long-term document signatures and roots of trust that must stay valid for years). | **Medium.** Plan now, migrate before CRQC. Urgent for long-lived roots of trust, firmware, and code signing (devices in the field for 10+ years). |
| **Symmetric (Grover's algorithm)** | Quadratic speed-up against AES and hashes. | Negligible in practice for AES-256 and SHA-384/512. | Low. Use 256-bit keys and you're done. |

**Mosca's inequality.** If **X** (years the data must stay secret) + **Y** (years your migration will take) > **Z** (years until a CRQC), you are already late. The agent asks for X in the intake (data lifetime). Use Y ≥ 2–5 years for most organizations. Treat Z as uncertain. Policy bodies have set fixed dates instead (see §2): NIST deprecates quantum-vulnerable public-key algorithms after **2030** and disallows them after **2035**.

**Decision rule used by this skill:**
- Data lifetime ≥ 5 years, *or* regulated or government data, *or* ambition (b)–(d) → **enable hybrid PQ key exchange everywhere it is supported now** (TLS edge, internal TLS, SSH, DB), and **hybrid PQ envelope encryption** for stored long-lived secrets if ambition ≥ (c).
- Data lifetime < 5 years and ambition (a) → **inventory + crypto-agility now**; turn on PQ TLS where it is free (defaults already on), and schedule the rest.

---

## 2. Standards and policy status (verified 2026-12-07)

| Item | Status | Notes | Source |
|---|---|---|---|
| **FIPS 203 — ML-KEM** (Kyber) | **Final** (Aug 13 2024) | Key encapsulation. Parameter sets ML-KEM-512/768/1024. **ML-KEM-768 is the general-purpose default**; ML-KEM-1024 for CNSA 2.0. | https://csrc.nist.gov/pubs/fips/203/final |
| **FIPS 204 — ML-DSA** (Dilithium) | **Final** (Aug 13 2024) | Signatures. ML-DSA-44/65/87. ML-DSA-65 general; ML-DSA-87 for CNSA 2.0. | https://csrc.nist.gov/pubs/fips/204/final |
| **FIPS 205 — SLH-DSA** (SPHINCS+) | **Final** (Aug 13 2024) | Stateless hash-based signatures: conservative, large and slow. Good for roots of trust and long-term signatures. | https://csrc.nist.gov/pubs/fips/205/final |
| **FIPS 206 — FN-DSA** (Falcon) | **DRAFT** | NIST submitted the draft for approval on Aug 28 2025. A final version could not be confirmed on the verification date. **Don't use in production.** Re-check. | https://csrc.nist.gov/presentations/2025/fips-206-fn-dsa-falcon · https://csrc.nist.gov/projects/post-quantum-cryptography |
| **HQC** (backup KEM, planned FIPS 207) | **Selected** (Mar 11 2025). **No draft FIPS** confirmed on the verification date. | Code-based backup to ML-KEM. NIST said: draft about 1 year after selection, final in 2027. As of Oct 2026, IETF authors reported that no initial public draft had appeared. Not for production. | https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption |
| **SP 800-208** — LMS/XMSS | **Final** | **Stateful** hash-based signatures (firmware and code signing; state management is critical). CNSA 2.0 approves them for software and firmware signing. | https://csrc.nist.gov/pubs/sp/800/208/final |
| **SP 800-227** — KEM recommendations | Final (verify) | Guidance on using KEMs, including hybrid combiners. | https://csrc.nist.gov/pubs/sp/800/227/final |
| **NIST IR 8547** — transition timeline | **Final** (Oct 2026, per the published PDF and secondary reports) | Quantum-vulnerable public-key algorithms (RSA, ECDSA, EdDSA, ECDH, DH) are **deprecated after 2030 and disallowed after 2035**. Hybrid deployments are allowed during the transition. AES, SHA-2, and SHA-3 stay. | https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf |
| **NSA CNSA 2.0** | In force (advisory 2022, FAQ updated since) | Algorithms: **ML-KEM-1024, ML-DSA-87, LMS/XMSS, AES-256, SHA-384/512**. Timeline: software and firmware signing — prefer by 2025, **exclusive by 2030**; web browsers, servers, and cloud services — support and prefer by 2025, **exclusive by 2033**; traditional networking equipment — 2026 / 2030; operating systems — 2027 / 2033; niche equipment — 2030 / 2033; custom and legacy apps — replace or update by 2033. Overall NSS transition by 2035. | https://media.defense.gov/2022/Sep/07/2003071834/-1/-1/0/CSA_CNSA_2.0_ALGORITHMS_.PDF |
| **TLS hybrid groups** (`X25519MLKEM768` = 0x11EC, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`) | **RFC 10024** (Proposed Standard, Aug 2026; published from `draft-ietf-tls-ecdhe-mlkem`) | Already deployed by browsers, CDNs, OpenSSL, Go, and the JDK. | https://www.rfc-editor.org/rfc/rfc10024.html |
| **HPKE with PQ / X-Wing** | IETF **DRAFT** (`draft-ietf-hpke-pq`) | Hybrid KEMs for HPKE (RFC 9180), e.g. `MLKEM768-X25519` (X-Wing). Already shipped in Go 1.26 `crypto/hpke` and Apple CryptoKit (iOS 26). | https://datatracker.ietf.org/doc/draft-ietf-hpke-pq/ |
| **Composite ML-DSA** (X.509 hybrid signatures) | IETF **DRAFT** (`draft-ietf-lamps-pq-composite-sigs`) | Experimental in .NET 10 and pyca main. Don't use for production PKI until it is an RFC **and** your verifiers support it. | https://datatracker.ietf.org/doc/draft-ietf-lamps-pq-composite-sigs/ |
| **JOSE/COSE ML-DSA** | **RFC 9964** | Registers `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` for JWS/COSE and the `AKP` (Algorithm Key Pair) key type. Composite JOSE/COSE signatures are still a draft (`draft-ietf-jose-pq-composite-sigs`). | https://www.rfc-editor.org/rfc/rfc9964.html (checked 2026-12-08) |
| **IKEv2 multiple key exchanges** | **RFC 9370** | Adds up to 7 extra key exchanges to IKEv2, so IPsec VPNs can run ML-KEM next to (EC)DH. strongSwan ≥ 6.0 supports ML-KEM this way. | https://www.rfc-editor.org/rfc/rfc9370.html · https://strongswan.org/blog/2024/12/03/strongswan-6.0.0-released.html (checked 2026-12-08) |
| **EU coordinated PQC roadmap** | Adopted Jun 2025 | Member States start the transition by end of 2026, high-risk use cases and critical infrastructure by end of 2030, everything feasible by end of 2035. | https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography (checked 2026-12-08) |
| **NSA advisory "Immediate Actions to Push Toward Post-Quantum"** | Issued early Dec 2026 (per press coverage; read the advisory on nsa.gov before quoting it) | For national security systems: inventory now (flagging RSA, DH, and elliptic curves other than P-384/P-521), TLS 1.3 with approved PQ or hybrid key exchange, PQ-capable CAs, re-issue certificates and re-sign firmware, apply vendor PQ updates, and isolate what can't be upgraded. No new deadline beyond CNSA 2.0. A same-day joint government statement said recent research is not an immediate, widespread threat. | https://www.nsa.gov/ (search the title) · press: https://thequantuminsider.com/2026/12/02/nsa-faster-post-quantum-cryptography-migration/ (checked 2026-12-08) |
| **CycloneDX CBOM** | Spec 1.6+ | Format for the cryptographic bill of materials. | https://cyclonedx.org/capabilities/cbom/ |

---

## 3. Principles (apply to every layer)

1. **Hybrid first.** Combine a classical algorithm and a PQ algorithm, so security holds if *either* survives: `X25519MLKEM768` for TLS, `mlkem768x25519-sha256` for SSH, `MLKEM768-X25519` (X-Wing) for HPKE and app-level encryption. Pure PQ only when a mandate requires it (CNSA 2.0 → ML-KEM-1024).
2. **Crypto-agility.** Algorithm IDs travel with the data. Envelopes are versioned. One central crypto config. No hard-coded algorithms in business code. A migration is a config change plus a re-wrap job, not a rewrite.
3. **Inventory first.** You can't migrate what you haven't found: produce a CBOM.
4. **Symmetric crypto stays.** AES-256-GCM, ChaCha20-Poly1305, SHA-384/512, HMAC-SHA-256/384, HKDF-SHA-256/384. Upgrade AES-128 to AES-256 where data is long-lived or CNSA applies.
5. **Plan for bigger sizes.** ML-KEM-768 public key is 1184 B and ciphertext 1088 B (vs. 32 B for X25519). ML-DSA-65 public key is 1952 B and signature 3309 B (vs. 64 B for Ed25519). SLH-DSA-128s signatures are 7856 B. Budget for DB columns, HTTP headers and cookies (JWTs!), certificate chains, QUIC and TCP first-flight size, and BLE or embedded constraints.
6. **Don't roll your own.** No homemade KEM combiners, no hand-written ML-KEM, no "encrypt the AES key with Kyber" glue code. Use standardized constructions (TLS hybrid groups, HPKE X-Wing, the vendor's hybrid KEM API).
7. **Production vs. test.** Open Quantum Safe (liboqs, oqs-provider, liboqs-python) is **for prototyping and testing only**. Its own project states it isn't recommended for production or for protecting sensitive data. Production uses OpenSSL ≥ 3.5, BoringSSL, AWS-LC, the Go stdlib, the JDK, .NET, CryptoKit, Bouncy Castle, or pyca/cryptography.

---

## 4. Migration playbook (run in this order; each step has a definition of done)

| # | Step | Actions | Definition of done |
|---|---|---|---|
| 1 | **Inventory (CBOM)** | Find all crypto: TLS endpoints (inbound and outbound), SSH, VPN, certificates, KMS keys, JWT signing, password hashing, app-level encryption, signing (code, documents, webhooks), libraries and versions. Tools: grep and SAST for crypto APIs, `testssl.sh`, `ssh-audit`, cloud KMS key listings, IBM `sonar-cryptography` / CBOMkit (if available), CycloneDX CBOM output. | `security/cbom.json` (CycloneDX 1.6+) or `security/cbom.md` lists every asset with algorithm, key size, library and version, owner, and data lifetime. (PQC-INV-01) |
| 2 | **Classify by data lifetime** | Attach the XC-DATA-01 confidentiality lifetime to every crypto asset. Apply Mosca's inequality. | Every CBOM row has a priority: P1 (HNDL-exposed, lifetime ≥ 5 y), P2, P3. (PQC-INV-02/03) |
| 3 | **Hybrid PQ TLS at the edge** | CDN, load balancer, or reverse proxy: enable `X25519MLKEM768` (often already default). | `openssl s_client -groups X25519MLKEM768` shows the hybrid group negotiated at every public hostname. (PQC-TLS-01, PQC-SRV-*) |
| 4 | **Backend-to-backend and DB connections** | Service mesh, internal TLS, outbound HTTP clients, DB drivers and servers, message brokers, SSH. | Internal hops negotiate hybrid where both ends support it; the rest are listed BLOCKED with the reason and a recheck date. (PQC-TLS-02/03, PQC-SSH-01, PQC-DB-01) |
| 5 | **App-level encryption** | Long-lived stored secrets: hybrid KEM (HPKE X-Wing or ML-KEM + X25519 through a vetted API) wrapping AES-256-GCM DEKs, in a versioned envelope, or KMS-wrapped DEKs once the KMS offers PQ. | New writes use envelope v2 (PQ hybrid); a re-wrap job exists for v1 data; decrypt supports both. (PQC-APP-*) |
| 6 | **Signatures** | Code and firmware signing → plan ML-DSA or LMS (CNSA: exclusive by 2030). JWT and tokens → keep EdDSA or ES256 with agile `kid`/`alg`; pilot ML-DSA where verifiers support it. Documents → SLH-DSA or ML-DSA where long-term validity matters. | Signing inventory has a target algorithm and date per signer; verifiers can accept multiple algorithms by `kid`. (PQC-SIG-*) |
| 7 | **Certificates and PKI** | WebPKI stays classical until browsers and CAs support PQ certificates. Internal PKI: pilot ML-DSA certificates (OpenSSL 3.5, Bouncy Castle) in a test CA. Short-lived certificates. | PKI roadmap documented; pins and trust stores are agile. (PQC-PKI-*) |
| 8 | **Testing and fallback** | KAT and interop tests, performance tests (handshake latency, CPU, ClientHello size), middlebox tests, a feature flag to fall back to classical. | Test results attached; rollback tested. (PQC-TEST-*, PQC-AGI-04) |
| 9 | **Monitoring** | Measure the share of connections that negotiate hybrid groups; alert on unexpected classical fallback for internal hops; re-verify vendor support quarterly. | Dashboard and alert exist; next re-verification date set. (PQC-MON-*) |

---

## 5. Rules

### PQC-INV — Inventory and prioritization

#### PQC-INV-01 · MUST
**Rule:** Build and maintain a **cryptographic inventory (CBOM)** covering protocols, algorithms, key sizes, libraries and versions, certificates, keys and their locations (KMS, HSM, keystore, files), owners, and the systems that depend on them. Store it as CycloneDX CBOM (JSON) or a Markdown table in `security/cbom.*`.
**Why:** It is the starting point of every PQC migration and is required by US federal guidance (OMB M-23-02).
**Verify:** The CBOM file exists, has a date, and covers every layer in scope; the final report has a CBOM summary.
**Ref:** CycloneDX CBOM; NIST SP 1800-38 (Migration to PQC); OMB M-23-02; ASVS 5.0 V11 (crypto inventory)

#### PQC-INV-02 · MUST
**Rule:** Tag every CBOM entry with the **confidentiality lifetime** of the data it protects (from XC-DATA-01) and compute the HNDL exposure with Mosca's inequality.
**Why:** It decides what to migrate first.
**Verify:** CBOM column `lifetime_years` and `hndl_exposed: yes|no` filled for each entry.
**Ref:** NIST IR 8547; NIST SP 1800-38

#### PQC-INV-03 · MUST
**Rule:** Produce a prioritized PQC roadmap: P1 = HNDL-exposed key exchange (TLS, SSH, VPN, DB) and long-lived encrypted data; P2 = long-lived signatures (firmware, code, roots); P3 = short-lived signatures and tokens. Each item gets a target date that fits NIST IR 8547 (2030/2035) and CNSA 2.0 if applicable. Within each priority, migrate 112-bit-strength algorithms (RSA-2048, P-256, X25519, Ed25519) first (PQC-INV-06), and order external, internet-facing exposure before internal-only links.
**Why:** It turns the inventory into an executable plan.
**Verify:** `security/pqc-roadmap.md` exists with owners and dates.
**Ref:** NIST IR 8547; CNSA 2.0

#### PQC-INV-04 · MUST
**Rule:** Don't migrate what isn't a quantum problem, and say so in the CBOM with a reason instead of changing it: password hashing (Argon2id, scrypt, bcrypt, PBKDF2 with adequate cost); HMAC-SHA-256 and `HS256` JWTs with a ≥ 256-bit random key; SHA-256 fixed by an external protocol (git object IDs, AWS SigV4, OAuth PKCE `S256`, provider webhook HMACs, SRI, container digests, lockfile hashes); non-security hashes (cache keys, ETags, deduplication, corruption checksums); third-party protocols you don't control; public WebPKI certificates (PQC-PKI-01); and test fixtures that deliberately exercise legacy paths. AES-128 is acceptable for short-lived data (PQC-SYM-01).
**Why:** Changing these adds outage and interop risk (broken caches, rejected webhooks, unreadable data) with no quantum benefit, and distracts from the urgent key-exchange work.
**Verify:** Every CBOM row has a decision: migrate now, hybrid, make agile and wait (`TODO(pqc)`), leave as is (with reason), or outside the repo. No diff replaces one of the items above without a separate, non-quantum reason.
**Ref:** NIST IR 8547 (symmetric and hash algorithms stay); NIST SP 800-131A Rev 2

#### PQC-INV-05 · MUST
**Rule:** When something can't be post-quantum yet, keep the classical code working and leave a marker at the exact location: `TODO(pqc): <what> — blocked on <library/version/provider>`. Every marker has a matching `BLOCKED` row in the coverage matrix and a line in the report's "Still classical" table, and gets re-checked at each PQC-MON-02 review. Never pull in an unvetted package just to tick the box.
**Why:** Blocked work disappears unless it is visible in the code and in the tracking documents.
**Verify:** `grep -rn "TODO(pqc)" .` matches the BLOCKED rows in `security/coverage-matrix.md` one to one.
**Ref:** NIST SP 1800-38B (inventory and tracking); NIST CSWP 39

#### PQC-INV-06 · SHOULD
**Rule:** Start the inventory with an automated scan, then review by hand: run `python3 <skill-dir>/scripts/pqc_scan.py <repo> --format markdown` (read-only, standard library only, redacts secrets), confirm each finding in the file, and add what text search can't see (§7b). Rank within each category by strength: 112-bit-strength algorithms (RSA-2048, P-256, X25519, Ed25519, secp256k1) before RSA-3072+ and P-384/P-521.
**Why:** Manual inventories miss code paths, and NIST IR 8547 deprecates 112-bit-strength public-key algorithms after 2030, earlier than the rest.
**Verify:** The scanner output (JSON or Markdown) is archived with the CBOM; every high or critical finding has a CBOM row and a decision.
**Ref:** NIST IR 8547; NIST SP 1800-38B; CISA/NSA/NIST "Quantum-Readiness" factsheet

### PQC-AGI — Crypto-agility

#### PQC-AGI-01 · MUST
**Rule:** All algorithm choices live in **one central crypto config or module** (XC-CRY-02) that exposes intent-level functions (`seal`, `open`, `sign`, `verify`, `kemEncap`). Algorithm choices can be changed per environment without code changes.
**Why:** Migration then touches one place.
**Verify:** Grep shows no algorithm literals (`"aes-256-gcm"`, `"RS256"`, `"ES256"`, `x25519`) outside the crypto module and config.
**Ref:** NIST CSWP 39 (Considerations for Achieving Crypto Agility); ASVS 5.0 V11

#### PQC-AGI-02 · MUST
**Rule:** Every stored ciphertext, wrapped key, and signature carries a **versioned envelope** with algorithm identifiers, for example `{"v":2,"kem":"MLKEM768-X25519","aead":"A256GCM","kid":"k-2026-12","enc":"...","ct":"...","iv":"..."}` (or a compact binary header). Decryptors dispatch on `v`/`kem`/`aead`, and **reject unknown or disallowed algorithms** (no downgrade).
**Why:** It lets you migrate data incrementally and prevents algorithm-confusion attacks.
**Verify:** Sample stored records show the version and algorithm fields; a unit test with an unknown `v` fails closed.
**Ref:** NIST CSWP 39; RFC 9180 (HPKE structure); CWE-327

#### PQC-AGI-03 · MUST
**Rule:** Check **size budgets** before switching algorithms: DB column types (use `bytea`/`BLOB`/`TEXT` rather than `VARCHAR(255)` for keys and signatures), HTTP header and cookie limits (JWTs with ML-DSA-65 signatures are about 4.5 KB or more after base64), certificate-chain size, UDP/QUIC first-flight, and mobile bandwidth.
**Why:** PQ keys, ciphertexts, and signatures are 10–100× larger, and silent truncation or 431 errors break production.
**Verify:** Schema and limit review documented; a load test with PQ-sized artifacts passes.
**Ref:** FIPS 203 §8; FIPS 204 §4 (parameter sizes)

#### PQC-AGI-04 · MUST
**Rule:** Every PQ change ships behind a **reversible switch** (config flag or feature flag, or a TLS group list that keeps classical fallbacks), with a tested rollback procedure.
**Why:** Interop or middlebox failures have to be reversible within minutes.
**Verify:** The rollback runbook exists; it was tested in staging.
**Ref:** NIST SSDF PW.9; NIST SP 1800-38

#### PQC-AGI-05 · MUST
**Rule:** Roll out algorithm changes so no reader ever meets data it can't read: keep the **write** algorithm (one configured value) separate from the **read allow-list**; deploy readers that accept the new algorithm to the whole fleet **before** any writer switches; never remove an algorithm from readers or verifiers in the same change that stops writing it (removal is a later, separate change after migration and backup expiry); never infer the algorithm from length, field name, or context; pass the envelope header (version, algorithm ID, key ID) and the record identity (table, row ID, field) as AEAD associated data; and give legacy data without a header an implicit ID by one documented rule in one place.
**Why:** A rolling deploy that writes new formats before all readers understand them corrupts or strands data, and unauthenticated headers allow algorithm-swap and cut-and-paste attacks.
**Verify:** Tests: a v1 fixture still decrypts after the change; swapping the header's algorithm ID or moving a ciphertext to another record fails; config shows separate `write` and `read_allow` values; the release plan lists reader deploy before writer switch.
**Ref:** NIST CSWP 39 (crypto agility); NIST SP 800-38D (AAD); CWE-327; CWE-757

#### PQC-AGI-06 · MUST
**Rule:** Check PQ capability at startup and fail loudly instead of silently downgrading: if the configured algorithm is missing from the runtime (`MLKem.IsSupported` / `MLDsa.IsSupported` in .NET, an import or `UnsupportedAlgorithm` guard in pyca/cryptography, a `crypto.subtle` probe in Node, `Security.getProviders()` in Java), stop with a clear error naming the runtime and its OpenSSL version, unless the config explicitly allows the classical path for that environment (with `TODO(pqc)`). Pin runtime versions (`engines`, `.nvmrc`, Docker tags, toolchain files) when relying on new PQ APIs.
**Why:** Deploying to an older image otherwise turns PQ off without anyone noticing.
**Verify:** A test or startup log shows the capability check; starting the app on an image without PQ support fails with the expected message.
**Ref:** NIST CSWP 39; CWE-757

### PQC-HYB — Hybrid by default

#### PQC-HYB-01 · MUST
**Rule:** Use **hybrid** classical + PQ constructions by default: `X25519MLKEM768` (TLS), `mlkem768x25519-sha256` (SSH), `MLKEM768-X25519` (X-Wing) for HPKE or app encryption, and composite or dual signatures where the verifiers support them.
**Why:** It protects against both a CRQC and undiscovered flaws in the young PQ algorithms and implementations.
**Verify:** The negotiated or configured algorithm names in configs and test output.
**Ref:** RFC 10024; draft-ietf-tls-hybrid-design; NIST SP 800-227; ANSSI and BSI PQC position papers

#### PQC-HYB-02 · MUST
**Rule:** Never write your own hybrid combiner or KEM-DEM glue (for example "XOR the two shared secrets" or "SHA-256(ss1 || ss2)" made up ad hoc). Use the library's standardized hybrid (TLS groups, HPKE PQ KEMs, X-Wing, CryptoKit `HPKE` X-Wing ciphersuite, Go `crypto/hpke` `MLKEM768X25519`, Node hybrid KEM algorithms where available).
**Why:** Combiners have subtle requirements (binding ciphertexts and public keys).
**Verify:** Code review: there is no custom KDF over concatenated shared secrets.
**Ref:** XC-CRY-01; NIST SP 800-227; draft-ietf-hpke-pq

#### PQC-HYB-03 · SHOULD
**Rule:** Use **pure** PQ (for example ML-KEM-1024 alone, or `SecP384r1MLKEM1024` with CNSA-approved parameters) only when a mandate (CNSA 2.0, a national scheme) requires it, and document the mandate.
**Why:** Hybrid is the safer default during the transition; mandates may dictate otherwise.
**Verify:** The decision record names the mandate.
**Ref:** CNSA 2.0; NIST IR 8547

#### PQC-HYB-04 · MUST
**Rule:** Remove pre-standard PQ algorithms and names (`Kyber*`, `X25519Kyber768Draft00` / `0x6399`, `Dilithium*`, `SPHINCS+`, pre-FIPS 206 `Falcon`) and educational or hobby implementations (for example `crystals-kyber`, `pqc-kyber`, `kyber-py`, `dilithium-py`). Replace them with the FIPS 203/204/205 algorithms from a vetted library. Data encrypted or signed with a draft version needs a dual-read period and re-encryption or re-signing (PQC-APP-03).
**Why:** Draft versions aren't interoperable with the final standards, and unmaintained implementations have no security review.
**Verify:** `python3 scripts/pqc_scan.py .` reports no `prestandard-pq` findings and no pre-standard dependencies.
**Ref:** FIPS 203; FIPS 204; FIPS 205; RFC 10024

### PQC-SYM — Symmetric and hash baseline

#### PQC-SYM-01 · MUST
**Rule:** For long-lived data and CNSA scope, use AES-256 (GCM) or ChaCha20-Poly1305, SHA-384/512 (or SHA3), HMAC with ≥ 256-bit keys, and HKDF-SHA-256/384. AES-128 stays acceptable for short-lived session data outside CNSA scope.
**Why:** Grover's algorithm halves effective symmetric strength, so 256-bit keys keep a 128-bit post-quantum margin.
**Verify:** The central crypto config lists these; SAST is clean.
**Ref:** NIST IR 8547; CNSA 2.0; NIST SP 800-57

### PQC-TLS — Transport

#### PQC-TLS-01 · MUST
**Rule:** Enable **hybrid PQ key exchange (`X25519MLKEM768`) at every public TLS terminator** (CDN, LB, reverse proxy, or app server), with classical groups kept as a fallback (`X25519`, `P-256`). For a CNSA scope, add `SecP384r1MLKEM1024`. Configs are in §6 and §PQC-SRV.
**Why:** It protects all recorded traffic from HNDL at near-zero cost; major browsers already offer it by default.
**Verify:** `openssl s_client -connect <host>:443 -groups X25519MLKEM768 -brief </dev/null` shows `Negotiated TLS1.3 group: X25519MLKEM768`. Chrome DevTools → Security shows key exchange `X25519MLKEM768`.
**Ref:** RFC 10024; NIST IR 8547; SRV-TLS-07

#### PQC-TLS-02 · MUST
**Rule:** Internal service-to-service TLS (mesh mTLS, internal APIs, brokers) negotiates hybrid groups where both ends support them. Check the mesh's PQ support (for example Istio or Envoy built on BoringSSL or AWS-LC, Linkerd's rustls, Consul's PQ TLS docs) and enable it.
**Why:** Internal traffic captured from a compromised network segment is also exposed to HNDL.
**Verify:** Mesh config shows hybrid groups; a packet capture between pods or a proxy stats dump shows the group.
**Ref:** NIST SP 800-207; HashiCorp Consul PQ TLS docs (https://developer.hashicorp.com/consul/docs/secure/encryption/post-quantum)

#### PQC-TLS-03 · MUST
**Rule:** **Outbound** TLS clients in your backends (HTTP clients, SDKs, webhooks, DB drivers) use runtimes that offer hybrid groups by default (OpenSSL ≥ 3.5, Go ≥ 1.24, JDK ≥ 27, Node built with OpenSSL ≥ 3.5, see §6). Don't override curve or group lists with classical-only lists, and remove overrides you find: Go `CurvePreferences` / `GODEBUG=tlsmlkem=0`, Java `jdk.tls.namedGroups` / `setNamedGroups`, Node `ecdhCurve` / `tls.DEFAULT_ECDH_CURVE`, Python `set_ecdh_curve`, Rust `kx_groups` or a `ring`-only rustls provider, C `SSL_CTX_set1_curves_list`, and any remaining `X25519Kyber768Draft00` (§7b).
**Why:** Your calls to third parties are recorded too.
**Verify:** A test call to `https://pq.cloudflareresearch.com/` or another hybrid-capable endpoint, with the runtime logging the negotiated group, or a packet capture showing ClientHello `supported_groups` containing `0x11ec`.
**Ref:** NIST IR 8547

#### PQC-TLS-04 · MUST
**Rule:** Test for **middlebox and ClientHello-size issues** before enforcing: hybrid key shares push ClientHello past about 1.2 KB, so it is split across TCP packets. Broken firewalls, IDS, or old LBs may drop it. Keep classical fallback, and test from corporate networks.
**Why:** Avoids outages for some users.
**Verify:** Staged rollout metrics (error rates by network and ASN); `tldr.fail` documents known-broken middleboxes.
**Ref:** https://tldr.fail/; RFC 10024 §Security Considerations

#### PQC-TLS-05 · MUST
**Rule:** Verify the negotiated group (not only the config) for every endpoint after each change (§7), and record the evidence in the coverage matrix. Check both directions: a hybrid offer must negotiate `X25519MLKEM768` **and** a classical-only client must still connect. `scripts/check_pq_tls.sh host[:port]` does both (exit 0 = pass; `--cnsa` also requires `SecP384r1MLKEM1024`).
**Why:** OpenSSL builds that don't recognize a group name may silently drop it, or refuse to start.
**Verify:** The evidence command output is saved with the PR or the matrix.
**Ref:** NIST SP 1800-38

### PQC-SSH

#### PQC-SSH-01 · MUST
**Rule:** Configure SSH servers and clients to prefer `mlkem768x25519-sha256` (OpenSSH ≥ 9.9; default since OpenSSH 10.0, released Apr 2025), then `sntrup761x25519-sha512` (≥ 9.0), with `curve25519-sha256` as the classical fallback. The safest change is usually to **delete** a pinned `KexAlgorithms` line so the PQ default applies; keep a classical fallback unless every client is known to be OpenSSH ≥ 9.0, and validate with `sshd -t -f <file>` before anyone deploys it.
```sshconfig
# /etc/ssh/sshd_config.d/10-pq.conf  — OpenSSH >= 9.9 (10.0+ already defaults to this)
KexAlgorithms mlkem768x25519-sha256,sntrup761x25519-sha512,sntrup761x25519-sha512@openssh.com,curve25519-sha256,curve25519-sha256@libssh.org
```
OpenSSH 10.1+ clients warn when a non-PQ KEX is negotiated. Treat that warning as a finding.
**Why:** SSH sessions (admin credentials, DB dumps) are exposed to HNDL.
**Verify:** `ssh -Q kex | grep mlkem`; `ssh -v host 2>&1 | grep "kex: algorithm"` shows `mlkem768x25519-sha256`; `sshd -T | grep kexalgorithms`.
**Ref:** https://www.openssh.com/txt/release-10.0 ; https://www.openssh.com/pq.html ; SRV-SSH-03

#### PQC-SSH-02 · SHOULD
**Rule:** SSH host and user keys: where both ends run OpenSSH ≥ 10.6, add hybrid `ssh-mldsa44-ed25519` keys **alongside** the existing ones (never replace them: other SSH implementations, code hosts, and network gear may not accept the type yet), allow the type in `HostKeyAlgorithms` / `PubkeyAcceptedAlgorithms` only on 10.6+ servers, and regenerate any key made with the experimental `@openssh.com` variant from 10.4–10.5. Remove `ssh-rsa` (SHA-1) and `ssh-dss` (SRV-SSH-04). Use the 10.6 server-side `WarnWeakCrypto` log lines to find clients that still negotiate a non-PQ key exchange. Don't generate or rotate anyone's real keys; write the steps in the report.
**Why:** SSH key exchange is the urgent part (PQC-SSH-01); PQ host and user keys protect authentication long-term, and mixed fleets need a gradual rollout.
**Verify:** `ssh -Q key | grep mldsa`; `sshd -T | grep -i -E 'hostkeyalgorithms|pubkeyaccepted'`; server logs reviewed for weak-crypto warnings.
**Ref:** https://www.openssh.com/pq.html ; OpenSSH 10.6 release announcement (https://www.openwall.com/lists/oss-security/2026/10/06/2, checked 2026-12-08)

### PQC-VPN — VPNs and tunnels

#### PQC-VPN-01 · MUST · VPN
**Rule:** VPNs carry long-lived traffic and are prime harvest-now targets. IPsec/IKEv2: add an ML-KEM key exchange next to (EC)DH using RFC 9370 additional key exchanges (strongSwan ≥ 6.0, for example a proposal containing `x25519-ke1_mlkem768`), or the vendor's equivalent. WireGuard has no PQ key exchange in the protocol: use its pre-shared-key slot with a PQ-derived, regularly rotated key (for example a reviewed tool such as Rosenpass), or mark it `BLOCKED`. Commercial and cloud VPN gateways: record vendor PQ support in the CBOM.
**Why:** Recorded VPN traffic exposes everything inside the tunnel once the key exchange is broken.
**Verify:** strongSwan `swanctl --list-sas` shows the ML-KEM additional key exchange; WireGuard PSK rotation is documented; gateway PQ status is in the CBOM.
**Ref:** RFC 9370; FIPS 203; https://docs.strongswan.org/docs/latest/ (checked 2026-12-08)

### PQC-SRV — Servers, proxies, CDNs and load balancers

#### PQC-SRV-01 · MUST
**Rule:** Reverse proxies and web servers linked against a PQ-capable TLS library enable hybrid groups using the configs in §6.4. Check the linked library version first (`nginx -V`, `haproxy -vv`, `httpd -V` + `openssl version`, `caddy version`).
**Why:** The proxy is the HNDL boundary for most apps.
**Verify:** §7 commands.
**Ref:** OpenSSL 3.5 release notes; NGINX PQC blog; HAProxy PQC blog; Caddy `tls` docs

#### PQC-SRV-02 · MUST
**Rule:** Managed edges: turn on (or confirm) PQ on CDN and LB products: Cloudflare (default for visitors; automatic PQ to origins that support it), AWS CloudFront (default on all policies), AWS ALB and NLB (**opt-in** PQ security policy, e.g. `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09`, or the `-FIPS-PQ-` variant), Google Cloud application and proxy LBs (enabled by default from Oct 2026; a `DEFERRED` setting exists until Oct 2027, so don't use it unless you have a documented reason). Azure Front Door (Standard/Premium): a TLS key-exchange policy with hybrid groups (`X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`) is GA (Nov 2026) for the client-to-edge leg only; pick a policy that includes them. Azure App Service and Functions: phased rollout of `X25519MLKEM768` (Nov 2026). Azure Application Gateway: **UNVERIFIED** on 2026-12-07, so check the current docs.
**Why:** Most traffic terminates at managed edges.
**Verify:** §7 `openssl s_client` against the public hostname; the LB policy name in IaC.
**Ref:** §8 sources (Cloudflare, AWS, GCP)

#### PQC-SRV-03 · MUST
**Rule:** Use Open Quantum Safe (liboqs, oqs-provider, liboqs-python, OQS-patched builds) **only for testing and interop experiments**, never in production paths, unless a validated product embeds it and you accept the risk in writing.
**Why:** OQS itself states it isn't production-ready.
**Verify:** No `oqsprovider` in production OpenSSL configs; no `liboqs` in production dependency trees.
**Ref:** https://openquantumsafe.org/about/

### PQC-DB — Databases

#### PQC-DB-01 · SHOULD
**Rule:** Enable hybrid groups on DB TLS when **both** server and client support them: PostgreSQL ≥ 18 has an `ssl_groups` parameter (`ssl_groups = 'X25519MLKEM768:X25519:prime256v1'`) when the server links OpenSSL ≥ 3.5, and the client (libpq with OpenSSL ≥ 3.5, or JDBC on JDK ≥ 27, or Go pgx with Go ≥ 1.24) must offer the group. Managed services: check the provider (for example, RDS for PostgreSQL 18 reportedly accepts `X25519MLKEM768` in `ssl_groups` — **UNVERIFIED** in AWS docs on 2026-12-07). MySQL, MongoDB, and Redis: depends on the linked TLS library and group config — **UNVERIFIED**, so check at run time. If unsupported: status **BLOCKED (no PQ TLS in DB/driver yet)**, keep the DB on a private network (DB-NET-01), and use app-level PQ envelope encryption for long-lived sensitive fields (PQC-APP-01).
**Why:** DB connections carry the most valuable data.
**Verify:** `SHOW ssl_groups;` (PostgreSQL 18), plus a client-side packet capture showing the server's `key_share` group `0x11ec`.
**Ref:** PostgreSQL 18 docs (`ssl_groups`); DB-TLS-03

### PQC-APP — Application-level encryption

#### PQC-APP-01 · MUST (ambition ≥ c, or data lifetime ≥ 10 y)
**Rule:** Protect long-lived stored secrets with a **hybrid PQ envelope**: a fresh AES-256-GCM DEK per object or tenant, wrapped with a hybrid KEM (HPKE `MLKEM768-X25519` / X-Wing, or ML-KEM-768 + X25519 through a standardized combiner), all through a vetted library (§6). Store the envelope per PQC-AGI-02.
**Why:** Ciphertext copied today (DB dumps, backups) stays safe once a CRQC exists.
**Verify:** Envelope v2 records exist; round-trip, tamper, and wrong-key tests pass; the private KEM keys sit in a KMS, HSM, or secure keystore.
**Ref:** RFC 9180; draft-ietf-hpke-pq; FIPS 203; NIST SP 800-227

#### PQC-APP-02 · SHOULD
**Rule:** Where a cloud KMS offers PQ key types (for example Google Cloud KMS ML-KEM, AWS KMS ML-DSA for signing), prefer KMS-managed PQ keys over keys you hold yourself. Otherwise keep KMS-wrapped symmetric DEKs (still quantum-safe at rest) and use PQ TLS to the KMS endpoint (AWS KMS, ACM, and Secrets Manager endpoints support hybrid ML-KEM TLS).
**Why:** It keeps keys in HSMs while adding PQ protection.
**Verify:** KMS key specs listed in the CBOM; the SDK TLS group was checked.
**Ref:** AWS KMS ML-DSA docs; AWS "ML-KEM post-quantum TLS now supported in AWS KMS, ACM, and Secrets Manager"; Google Cloud PQC roadmap

#### PQC-APP-03 · MUST
**Rule:** Have a **re-wrap or re-encrypt plan** for existing data: read v1, write v2 (lazily on access plus a background batch), track progress, and destroy v1 KEKs only after full migration and backup expiry. The batch job is idempotent and resumable (checkpoints, batches committed one at a time), has a dry-run mode, does decrypt-old → encrypt-new → verify-read → write under optimistic locking, is rate-limited and observable, and never logs plaintext. The agent writes and tests the job but the owner runs it. Old keys are disabled, not deleted, until backups that use them expire.
**Why:** Old ciphertext stays HNDL-exposed until it is re-wrapped.
**Verify:** The migration job, its dry-run output, and a progress metric exist; a test interrupts and resumes the job without duplicates or loss.
**Ref:** NIST SP 800-57; DB-ENC-04

#### PQC-APP-04 · MUST
**Rule:** Find confidentiality that relies on classical public-key crypto outside TLS and move it: JWE with `RSA-OAEP*`, `RSA1_5`, or `ECDH-ES*`; PGP/GPG-encrypted backups, archives, and partner exports; libsodium `crypto_box` / sealed boxes and ECIES; RSA-OAEP key wrapping in code; cloud KMS **asymmetric** RSA keys used to encrypt (`ENCRYPT_DECRYPT`). Prefer symmetric KMS envelope encryption (still quantum-safe), or a hybrid KEM envelope (PQC-APP-01). For OpenPGP, use an implementation with ML-KEM composite encryption only after checking its release notes. Data keys already protected by a **symmetric** KMS key or HSM AES key wrap need no PQ change beyond AES-256 for new keys.
**Why:** These blobs are stored or sent today and can be decrypted later, exactly like recorded TLS.
**Verify:** The CBOM lists each such use with its decision; `pqc_scan.py` shows no unresolved `rsa-encryption`, `ecdh-dh`, or `pgp-encryption` findings without a CBOM row.
**Ref:** NIST IR 8547; FIPS 203; RFC 7516 (JWE); CWE-327

#### PQC-APP-05 · SHOULD
**Rule:** Store PQ keys in standard encodings (SPKI / PKCS#8, or JWK `AKP` per RFC 9964), never a custom format. Where the library supports it, store ML-KEM private keys as the 64-byte seed and ML-DSA private keys as the 32-byte seed (smaller, and avoids expanded-key format mismatches between libraries). Private keys still live in a KMS, HSM, or secret manager (XC-CRY-05).
**Why:** Custom and expanded formats break interop and migrations between libraries.
**Verify:** Key files or KMS exports parse with a second library; no custom key serialization in the crypto module.
**Ref:** FIPS 203; FIPS 204; RFC 9964

### PQC-SIG — Signatures

#### PQC-SIG-01 · MUST (if you sign code or firmware)
**Rule:** Plan the move of code and firmware signing to **ML-DSA** (or **LMS/XMSS** with strict state management) per CNSA 2.0 (exclusive by 2030 for NSS). Track the platform-store roadmaps (for example, Google Play announced ML-DSA app signing keys during the Android 17 cycle). Use the KMS or HSM for signing keys (AWS KMS supports `ML_DSA_44/65/87`).
**Why:** Devices and apps in the field must trust updates for years.
**Verify:** The signing roadmap entry; a pilot signature verifies with the target verifier.
**Ref:** CNSA 2.0; NIST SP 800-208; FIPS 204; AWS KMS ML-DSA docs; Google Android PQC blog (Mar 2026)

#### PQC-SIG-02 · MUST
**Rule:** JWTs and API tokens: stay on EdDSA or ES256 for now (short-lived, so low HNDL value), but make verification **agile** (allowed `alg` per `kid` from config, JWKS with multiple keys, API-JWT-04). ML-DSA for JOSE/COSE is now **RFC 9964** (`ML-DSA-44/65/87`, key type `AKP`), but most JWT libraries and identity providers don't support it yet: adopt it only where your library and **all** verifiers do, and check token sizes (PQC-AGI-03, §7a). `HS256`/`HS512` with a ≥ 256-bit random secret are already quantum-resistant. Tokens from external identity providers: document them, and make sure your verifier reads `kid`/JWKS dynamically. Encrypted JWE is a confidentiality issue (PQC-APP-04).
**Why:** A token signature only needs to hold during the token's lifetime, so this is lower priority, but agility avoids a big-bang migration later.
**Verify:** Verifier config lists algorithms per `kid`; size tests pass.
**Ref:** RFC 8725; RFC 9964 (https://www.rfc-editor.org/rfc/rfc9964.html, checked 2026-12-08)

#### PQC-SIG-03 · SHOULD
**Rule:** Long-term document and archive signatures (contracts, audit logs, legal records that must verify for 10+ years) use SLH-DSA or ML-DSA (or hybrid with a classical signature) through a vetted library, plus a re-timestamping strategy.
**Why:** Their validity outlives the CRQC horizon.
**Verify:** Document-signing config and verification tests.
**Ref:** FIPS 205; FIPS 204; ETSI TS 119 312

#### PQC-SIG-04 · MAY
**Rule:** Use composite or hybrid signatures (for example .NET 10 `CompositeMLDsa`, which is experimental) only in closed systems where you control every verifier, and only per the current IETF draft revision, which is still pre-RFC.
**Why:** The formats are still changing, so interop isn't guaranteed.
**Verify:** A decision record noting the draft version.
**Ref:** draft-ietf-lamps-pq-composite-sigs

#### PQC-SIG-05 · MUST
**Rule:** Each signing key has **one algorithm and one purpose**. Give every ML-DSA signature a fixed context string per purpose (for example `"myapp/license/v1"`, never changed for that purpose), or sign over `context ‖ version ‖ algorithm ID ‖ key ID ‖ message`. Migrate signatures with "verify both, sign new": publish the new public key next to the old one, deploy all verifiers, confirm they accept it, switch the signer by config, wait for the longest lifetime of anything signed with the old key, remove the old public key, then **disable (don't delete)** the old private key. Write these steps per real key in the report; don't execute them on production keys.
**Why:** Shared keys and missing context allow cross-protocol signature reuse, and switching signers before verifiers breaks every client.
**Verify:** Signing config shows one purpose per key ID and the context string; the rollout record shows verifier deploy before signer switch; rollback is a config change.
**Ref:** FIPS 204 §5.2 (context string); NIST SP 800-57 Part 1; RFC 9964

### PQC-PKI — Certificates and PKI

#### PQC-PKI-01 · MUST
**Rule:** Keep public (WebPKI) TLS certificates classical (ECDSA P-256/384 or RSA ≥ 2048) until browsers and CAs support PQ certificates. Make **pins and trust stores agile** (MOB-NET-03 backup pins, pin config deliverable remotely), so a later move to ML-DSA certificates doesn't brick clients. Track the CA/Browser Forum and browser root-program announcements.
**Why:** Key exchange (HNDL) is the urgent part; certificate authentication only matters once a CRQC exists, and the ecosystem isn't ready.
**Verify:** The PKI roadmap note; pin rotation plan.
**Ref:** CA/Browser Forum; draft-ietf-lamps-dilithium-certificates; NIST IR 8547

#### PQC-PKI-02 · SHOULD
**Rule:** For internal PKI (mTLS, device identity), pilot ML-DSA certificates in a **test** CA (OpenSSL ≥ 3.5 `openssl req -x509 -newkey ML-DSA-65 ...`, Bouncy Castle, AWS Private CA if it offers PQ — **UNVERIFIED**), and measure handshake size and latency.
**Why:** Internal PKI can move before the WebPKI.
**Verify:** Pilot results recorded.
**Ref:** FIPS 204; OpenSSL 3.5 docs

### PQC-MOB — Mobile

#### PQC-MOB-01 · MUST · iOS
**Rule:** On **iOS 26 / iPadOS 26 / macOS 26** (and tvOS and watchOS 26), `URLSession` and the Network framework **enable quantum-secure hybrid TLS 1.3 key exchange by default**. Don't override it with custom TLS stacks. For app-level PQ crypto, use **CryptoKit** (iOS 26+): ML-KEM-768 and ML-KEM-1024, ML-DSA-65 and ML-DSA-87, and HPKE with an X-Wing (ML-KEM-768 + X25519) ciphersuite. For deployment targets below iOS 26, the system TLS isn't PQ: mark it **BLOCKED** for older OS versions, keep classical TLS with pinning, and raise the minimum OS when the business allows.
**Why:** It is free PQ protection on current OS versions.
**Verify:** Server side: the negotiated group in edge logs for iOS 26 clients; in the app, guard PQ calls with `if #available(iOS 26, *)`; check the exact CryptoKit type names against Apple's docs at run time.
**Ref:** Apple Platform Security, "Quantum-secure cryptography in Apple operating systems" (https://support.apple.com/guide/security/secc7c82e533/web); Apple "Prepare your network for quantum-secure encryption in TLS" (https://support.apple.com/en-us/122756)

#### PQC-MOB-02 · MUST · Android
**Rule:** Android platform TLS (Conscrypt via `HttpsURLConnection` / OkHttp): no hybrid PQ key exchange is documented as of 2026-12-07. Android 17's announced PQC work covers ML-DSA in Keystore, Verified Boot, and app signing, not platform TLS; Chrome and WebView already negotiate hybrid groups. Re-check the Android and Conscrypt release notes. Options: (1) Cronet (Chromium network stack) — evaluate, and verify its PQ group support for your version; (2) Bouncy Castle (BCJSSE ≥ 1.81 supports ML-KEM hybrid TLS groups) — only with a security review of the bundled provider; (3) otherwise mark it **BLOCKED**. **Android 17** adds **ML-DSA** in Android Keystore (ML-DSA-65 and ML-DSA-87 through `KeyPairGenerator`), and Google Play plans ML-DSA app-signing keys. Use them for on-device signing once `minSdk` allows. For app-level ML-KEM before platform support: Bouncy Castle (≥ 1.79 has the FIPS 203/204/205 algorithms).
**Why:** Android PQ TLS depends on the OS and network stack in use.
**Verify:** Edge logs show the negotiated group for Android clients; the BC or Cronet version recorded in the CBOM.
**Ref:** Google Security Blog, "Security for the quantum era: implementing PQC in Android" (Mar 25 2026); Bouncy Castle 1.81 release notes

#### PQC-MOB-03 · MUST · Flutter / React Native
**Rule:** Flutter and React Native use whatever their HTTP stack provides. Prefer the **native platform clients** (Flutter `cupertino_http` → URLSession on iOS 26 for hybrid PQ TLS, and `cronet_http` → Cronet on Android; React Native `fetch` already uses native URLSession and OkHttp). Dart's `dart:io` `HttpClient` uses Dart's own bundled BoringSSL, so whether it offers PQ groups is **UNVERIFIED**. For app-level PQ crypto, call native CryptoKit or Bouncy Castle through platform channels or FFI, or use a maintained native-backed module (for example `react-native-quick-crypto`, whose recent releases expose ML-KEM — verify the version). **Never** use pure-JS or pure-Dart PQ implementations as a security boundary for sensitive data.
**Why:** Cross-platform layers lag behind the OS. Native bridges get platform-grade crypto.
**Verify:** Packet capture of app traffic on iOS 26 and Android showing `0x11ec` in ClientHello; dependency review.
**Ref:** Apple PQC guide; Flutter `cupertino_http` / `cronet_http` package docs; MASVS-CRYPTO-1

### PQC-WEB — Web frontend

#### PQC-WEB-01 · MUST
**Rule:** Browsers already negotiate hybrid PQ TLS when the server offers it: Chrome 131+, Edge 131+, Firefox 132+ desktop (145+ Android), Safari 26+ (per Cloudflare's PQC support page, checked 2026-12-07). The frontend's job is **server-side**: make sure the edge offers `X25519MLKEM768` (PQC-TLS-01). Nothing to change in JS.
**Why:** It gives zero-code PQ protection for web users.
**Verify:** DevTools → Security (Chrome) shows `X25519MLKEM768`; `https://pq.cloudflareresearch.com/` style checks.
**Ref:** https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/

#### PQC-WEB-02 · MUST
**Rule:** **Don't implement PQ crypto in browser JS** to "add PQ" on top of TLS (for example shipping a JS Kyber library to encrypt form fields). The WebCrypto "Modern Algorithms" API (ML-KEM, ML-DSA) is a WICG draft with **limited, experimental browser support** on 2026-12-07 (Chrome developer testing; behind compatibility flags elsewhere). If you have an end-to-end encryption product need, feature-detect it (`SubtleCrypto.supports`) and treat it as experimental, with a classical fallback and a security review.
**Why:** JS crypto served by the same origin adds no security against the server, and immature implementations add risk.
**Verify:** No PQ JS libraries in the bundle (`npm ls | grep -Ei "kyber|mlkem|dilithium|mldsa"` reviewed).
**Ref:** WICG webcrypto-modern-algos (https://wicg.github.io/webcrypto-modern-algos/); Chromium blink-dev intent threads

### PQC-BE — Backend runtimes

#### PQC-BE-01 · MUST · Node.js
**Rule:** Run Node with OpenSSL ≥ 3.5 (check `node -p process.versions.openssl`). TLS servers and clients then offer `X25519MLKEM768` with the default `ecdhCurve: 'auto'`. If you set `ecdhCurve`, include it. App-level: WebCrypto `ML-KEM-512/768/1024` and `ML-DSA-44/65/87` were added in **Node v24.7.0** (`crypto.subtle`, OpenSSL 3.5-backed). Hybrid KEM algorithm names are listed in later releases (v24.22.0 / v26.10.0 per the docs changelog — verify).
**Why:** Node is a common edge and API runtime.
**Verify:** `node -p "process.versions.openssl"` ≥ 3.5; §7 TLS check against the Node server.
**Ref:** https://nodejs.org/api/webcrypto.html ; https://nodejs.org/api/crypto.html

#### PQC-BE-02 · MUST · Python
**Rule:** Python's `ssl` module uses the linked OpenSSL's default groups. With OpenSSL ≥ 3.5 (check `python -c "import ssl;print(ssl.OPENSSL_VERSION)"`), TLS offers `X25519MLKEM768` unless code overrides the groups. If code calls `ctx.set_ecdh_curve(...)`, it pins one classical curve: delete the call, or on Python ≥ 3.15 use `ctx.set_groups("X25519MLKEM768:X25519:prime256v1")` (`get_groups()` needs OpenSSL ≥ 3.5). App-level: **pyca/cryptography ≥ 48.0.0** supports ML-KEM and ML-DSA when built against OpenSSL ≥ 3.5, and its changelog says the PQ algorithms are available to users of the official wheels (47.0.0 added them for AWS-LC and BoringSSL builds only; 49.0.0 added ML-DSA X.509 signing; checked 2026-12-08). Guard the import and fail loudly if the backend lacks them (PQC-AGI-06). SLH-DSA isn't in pyca yet. `liboqs-python` is for testing only.
**Why:** Python apps often run on distro OpenSSL that is too old for PQ.
**Verify:** Version checks above; a unit test generates an ML-KEM-768 key, encapsulates, and decapsulates.
**Ref:** https://cryptography.io/en/latest/changelog/ ; https://docs.python.org/3.15/library/ssl.html (checked 2026-12-08)

#### PQC-BE-03 · MUST · Go
**Rule:** **Go ≥ 1.24**: `crypto/tls` enables `X25519MLKEM768` by default when `Config.CurvePreferences` is nil (opt-out `GODEBUG=tlsmlkem=0`, which you must not set). `crypto/mlkem` provides ML-KEM-768 and ML-KEM-1024. **Go ≥ 1.26**: `crypto/hpke` with `MLKEM768X25519` (X-Wing) and other PQ hybrid KEMs for app-level envelopes. **Go ≥ 1.27**: `crypto/mldsa` (ML-DSA-44/65/87) and ML-DSA signature schemes in `crypto/tls` (https://pkg.go.dev/crypto/mldsa, checked 2026-12-07). If you set `CurvePreferences`, include `tls.X25519MLKEM768`. The `go` line in `go.mod` also sets GODEBUG defaults: a module that declares a `go` version older than 1.24 keeps the old TLS defaults even on a new toolchain, so raise it. Search for custom `tls.Config{` in HTTP, gRPC, and DB clients.
**Why:** Go gives first-party PQ with no external dependencies.
**Verify:** `go version`; grep for `CurvePreferences` and `tlsmlkem`; §7 TLS check.
**Ref:** https://go.dev/doc/go1.24 ; https://go.dev/doc/go1.26 ; https://pkg.go.dev/crypto/hpke ; https://pkg.go.dev/crypto/mlkem

#### PQC-BE-04 · MUST · Java/Kotlin
**Rule:** **JDK ≥ 24**: ML-KEM (JEP 496, `KEM.getInstance("ML-KEM")`) and ML-DSA (JEP 497, `Signature.getInstance("ML-DSA")`). **JDK ≥ 27**: hybrid TLS 1.3 key exchange (JEP 527) with `X25519MLKEM768` **first in the default named groups**, plus `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`, enabled without code changes. On JDK 21/25 LTS: hybrid TLS isn't in the JDK. Use Bouncy Castle BCJSSE (≥ 1.81, ML-KEM hybrid TLS) after review, or terminate TLS at a PQ-capable proxy, or mark it **BLOCKED** until you upgrade.
**Why:** Most Spring services run on LTS JDKs without hybrid TLS.
**Verify:** `java -version`; `-Djavax.net.debug=ssl:handshake` shows the named group; §7 check.
**Ref:** https://openjdk.org/jeps/496 ; https://openjdk.org/jeps/497 ; https://openjdk.org/jeps/527 ; Bouncy Castle 1.81 release notes

#### PQC-BE-05 · MUST · .NET
**Rule:** **.NET 10**: `System.Security.Cryptography.MLKem` (FIPS 203), plus `MLDsa`, `SlhDsa`, and `CompositeMLDsa`, which Microsoft marks **[Experimental]** (diagnostic SYSLIB5006). Check `MLKem.IsSupported`. The algorithms need **OpenSSL ≥ 3.5 on Linux** or Windows CNG with PQC support. TLS (`SslStream`, Kestrel) uses the OS stack: on Linux with OpenSSL ≥ 3.5, the defaults include hybrid groups; on Windows, Schannel gained hybrid ML-KEM TLS 1.3 groups (including `X25519MLKEM768`) with the July 2026 security updates on supported Windows 11 and Windows Server 2025 builds, but they are **disabled by default** and must be enabled in the TLS supported-groups configuration (Microsoft, "TLS supported groups in Windows 11 24H2 and later", checked 2026-12-07). Whether `SslStream` then negotiates them is **UNVERIFIED**: confirm with a packet capture, or terminate TLS at a PQ-capable proxy. ASP.NET Core Data Protection is symmetric, but `ProtectKeysWithCertificate` protects its key ring with RSA (harvest-now exposed, PQC-APP-04): prefer Azure Key Vault, DPAPI-NG, or a symmetric KMS key.
**Why:** .NET PQ support depends on the OS crypto provider.
**Verify:** `MLKem.IsSupported` logged at startup; §7 TLS check.
**Ref:** https://learn.microsoft.com/dotnet/core/whats-new/dotnet-10/libraries ; https://devblogs.microsoft.com/dotnet/post-quantum-cryptography-in-dotnet/

#### PQC-BE-06 · MUST · PHP / Ruby / others
**Rule:** Runtimes that link the system OpenSSL (PHP `openssl` and cURL, Ruby `openssl`, Rust `openssl` crate, nginx-unit, and others) get hybrid TLS when the system OpenSSL is ≥ 3.5 (for example Debian 13, Ubuntu 25.10+, RHEL 9.8+ / 10 — verify per distro). On older distros, terminate TLS at a PQ-capable proxy, or use container images based on distros with OpenSSL ≥ 3.5. Rust's `rustls` offers `X25519MLKEM768` by default in recent versions **with the `aws-lc-rs` crypto provider**; the `ring` provider has no ML-KEM. Check which backend is compiled in (`cargo tree -i rustls -e features`, `cargo tree | grep -E 'ring|aws-lc'`) and that `default-features` don't let `ring` win (verify the rustls version's docs).
**Why:** The OS OpenSSL version decides PQ readiness.
**Verify:** `openssl version` inside the runtime image; `php -i | grep -i "OpenSSL Library"`; §7 check.
**Ref:** OpenSSL 3.5 release notes; distro package trackers

### PQC-KMS

#### PQC-KMS-01 · MUST
**Rule:** Record the PQ readiness of every KMS or HSM in the CBOM: AWS KMS (ML-DSA signing keys GA since June 2025, FIPS 140-3 L3 HSMs; hybrid ML-KEM TLS on KMS, ACM, and Secrets Manager endpoints), Google Cloud KMS (ML-KEM, ML-DSA, and SLH-DSA per Google's PQC roadmap — verify GA per algorithm), Azure Key Vault and Managed HSM (**UNVERIFIED** on 2026-12-07), and on-prem HSMs (check vendor firmware for FIPS 203/204 support and CMVP validation status).
**Why:** Keys should stay in HSMs through the migration.
**Verify:** CBOM KMS rows include `pq_support` and the source link.
**Ref:** https://docs.aws.amazon.com/kms/latest/developerguide/mldsa.html ; https://cloud.google.com/blog/products/identity-security/pqc-in-plaintext-google-clouds-post-quantum-cryptography-roadmap

### PQC-TEST and PQC-MON

#### PQC-TEST-01 · MUST
**Rule:** Test PQ code paths with **known-answer tests (KATs)** and **interop tests**: NIST ACVP vectors (github.com/usnistgov/ACVP-Server, `gen-val/json-files` for ML-KEM, ML-DSA, and SLH-DSA), C2SP CCTV vectors (github.com/C2SP/CCTV), Go's `crypto/mlkem/mlkemtest` (Go 1.26). Interop: encrypt with library A and decrypt with library B (for example Go ↔ OpenSSL 3.5 ↔ CryptoKit for HPKE X-Wing).
**Why:** It catches encoding and parameter mistakes (seed vs. expanded keys, raw vs. prehashed signatures).
**Verify:** Test suite in CI with vector files checked in or fetched with a pinned hash.
**Ref:** NIST ACVP; C2SP CCTV

#### PQC-TEST-02 · SHOULD
**Rule:** Benchmark handshake latency, CPU, and bytes on the wire (before and after) at expected peak load, including on mobile networks.
**Why:** Capacity planning, and catching regressions.
**Verify:** Benchmark results attached to the change.
**Ref:** NIST SP 1800-38

#### PQC-TEST-03 · MUST
**Rule:** Before the first crypto change, run the project's test suite and record the baseline (including tests that already fail); if crypto code has no tests, write characterization tests first. Every crypto change adds: round trip; **backward compatibility** (a committed fixture made by the old code with a throwaway test key still decrypts or verifies); **fail closed** (unknown or disallowed algorithm ID, wrong key ID → error, no fallback); **tamper** (flip a bit in ciphertext, tag, KEM ciphertext, header/AAD, signature → fails); wrong key → fails; new outputs carry the new algorithm ID; sizes fit their column, header, or message limit. No previously passing test may fail, and tests are never weakened to pass.
**Why:** Crypto migrations fail silently: data that can't be read anymore, or a reader that accepts anything.
**Verify:** CI shows the new test cases; the PR lists baseline and after counts.
**Ref:** NIST SSDF PW.8; ASVS 5.0 V11

#### PQC-MON-01 · SHOULD
**Rule:** Monitor the share of connections negotiating hybrid groups at the edge (CDN analytics, ALB connection logs fields, Nginx `$ssl_curve` in the log format — available when built with OpenSSL ≥ 3.0), and alert on internal links that fall back to classical.
**Why:** Proves the coverage and catches regressions.
**Verify:** Dashboard; Nginx `log_format` includes `$ssl_protocol $ssl_curve`.
**Ref:** NGINX `ngx_http_ssl_module` docs; AWS ALB connection logs docs

#### PQC-MON-02 · MUST
**Rule:** Re-verify the PQ support status of every platform in scope **at least quarterly** (and before each major release), update this file's tables in your project copy with **source link and date**, and revisit every BLOCKED item.
**Why:** Support changes every few months, and BLOCKED items become fixable.
**Verify:** "Next PQC re-verification date" in the final report; calendar entry or ticket.
**Ref:** CONTRIBUTING.md (source + date requirement)

#### PQC-MON-03 · SHOULD
**Rule:** Lock the PQ baseline in: add the crypto section of `templates/project-rules-block.md` to the project's agent instructions (`CLAUDE.md` / `AGENTS.md`), and gate CI with `python3 scripts/pqc_scan.py . --fail-on high` (copy the script into the repo, for example `tools/`, so CI doesn't depend on a local skill install), with accepted exceptions in `.pqcignore`, each with a `# reason`.
**Why:** Without a guard, new code quietly reintroduces classical-only crypto and pinned curve lists.
**Verify:** The agent instruction file contains the block; a CI run shows the scan step; `.pqcignore` entries all carry reasons.
**Ref:** NIST SSDF PO.1, PW.7; CWE-1104

### PQC-CNSA and PQC-FIPS

#### PQC-CNSA-01 · MUST (ambition = d)
**Rule:** For CNSA 2.0 alignment: key establishment **ML-KEM-1024** (TLS group `SecP384r1MLKEM1024` during the transition, or pure ML-KEM-1024 where mandated), signatures **ML-DSA-87** (and LMS/XMSS for firmware), **AES-256**, **SHA-384/512**. Map each system to its CNSA category deadline (§2).
**Why:** These are national-security system requirements.
**Verify:** Config shows the CNSA parameter sets; the deadline mapping table is in the report.
**Ref:** CNSA 2.0 advisory and FAQ

#### PQC-FIPS-01 · MUST (FIPS required)
**Rule:** If FIPS-validated modules are required, use only **validated or in-process** modules and check the **CMVP certificate** for the exact version and algorithms (for example OpenSSL 3.5 FIPS provider, AWS-LC FIPS, BoringCrypto, Go's FIPS 140-3 module ≥ v1.26.0 for `crypto/mldsa`, Bouncy Castle FIPS, SymCrypt). Never use liboqs. ML-KEM, ML-DSA, and SLH-DSA are FIPS-approved algorithms, but **the module** must be validated for them.
**Why:** FIPS compliance follows the module's validation, not the algorithm name.
**Verify:** CMVP certificate numbers recorded in the CBOM (https://csrc.nist.gov/projects/cryptographic-module-validation-program).
**Ref:** FIPS 140-3; CMVP

---

## 6. Config snippets and code (each marked with the minimum version it needs)

### 6.1 Nginx — OpenSSL ≥ 3.5 linked (check `nginx -V 2>&1 | grep -i openssl`)
```nginx
# With OpenSSL >= 3.5 the DEFAULT groups already prefer X25519MLKEM768.
# If you set ssl_ecdh_curve, it REPLACES the default list, so include the hybrid group.
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ecdh_curve X25519MLKEM768:X25519:prime256v1:secp384r1;
ssl_prefer_server_ciphers off;            # TLS1.3 ciphers chosen by client; TLS1.2 list below
ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
log_format tls '$remote_addr "$request" $status $ssl_protocol $ssl_curve';
```
On a system with OpenSSL < 3.5 (for example Debian 12, which ships 3.0), nginx **fails to start** if it is given `X25519MLKEM768`. Upgrade the base OS or image, or use a build linked to OpenSSL ≥ 3.5.

### 6.2 Apache httpd — mod_ssl with OpenSSL ≥ 3.5
```apache
SSLProtocol -all +TLSv1.2 +TLSv1.3
SSLOpenSSLConfCmd Groups X25519MLKEM768:X25519:prime256v1:secp384r1
```

### 6.3 HAProxy — Community ≥ 3.3 or Enterprise ≥ 3.2 (AWS-LC builds), or any build linked to OpenSSL ≥ 3.5
```haproxy
global
    ssl-default-bind-curves X25519MLKEM768:X25519:P-256
    ssl-default-bind-options ssl-min-ver TLSv1.2
```
Check `haproxy -vv` for the TLS library line first. HAProxy notes that its PQ curves are available in its own builds (AWS-LC). Distro builds depend on the OpenSSL they link.

### 6.4 Caddy — ≥ 2.10 (Go ≥ 1.24): hybrid is the default. Only set curves to pin them.
```caddyfile
example.com {
    tls {
        curves x25519mlkem768 x25519
    }
}
```

### 6.5 Traefik — Go-based. With Go ≥ 1.24 builds, the defaults include the hybrid group if `curvePreferences` is unset. If you set it, include the hybrid group (see https://doc.traefik.io/traefik/security/tls-algorithms/ for the accepted names in your version; **verify**).

### 6.6 OpenSSH — see PQC-SSH-01.

### 6.7 Go — ≥ 1.24 (TLS), ≥ 1.26 (HPKE)
```go
// TLS: leave CurvePreferences nil to get X25519MLKEM768 by default (Go >= 1.24).
srv := &http.Server{
    Addr:              ":443",
    ReadHeaderTimeout: 5 * time.Second,
    TLSConfig:         &tls.Config{MinVersion: tls.VersionTLS12},
}
// If you must set preferences, keep the hybrid first:
// TLSConfig.CurvePreferences = []tls.CurveID{tls.X25519MLKEM768, tls.X25519, tls.CurveP256}

// App-level hybrid envelope (Go >= 1.26): crypto/hpke with the X-Wing KEM.
// kem := hpke.MLKEM768X25519()  // see https://pkg.go.dev/crypto/hpke for the exact Sender/Recipient API
```

### 6.8 Node.js — ≥ 24.7.0 with bundled OpenSSL ≥ 3.5
```js
import https from 'node:https';
// Default ecdhCurve 'auto' uses OpenSSL's defaults (hybrid first on OpenSSL >= 3.5).
// If you set it explicitly, include the hybrid group:
https.createServer({ key, cert, minVersion: 'TLSv1.2',
  ecdhCurve: 'X25519MLKEM768:X25519:P-256:P-384' }, app).listen(443);

// WebCrypto ML-KEM (Node >= 24.7.0). Check the method names against your version's docs.
const { subtle } = globalThis.crypto;
const kp = await subtle.generateKey({ name: 'ML-KEM-768' }, true, ['encapsulateBits', 'decapsulateBits']);
const { sharedKey, ciphertext } = await subtle.encapsulateBits({ name: 'ML-KEM-768' }, kp.publicKey);
const ss = await subtle.decapsulateBits({ name: 'ML-KEM-768' }, kp.privateKey, ciphertext);
// ML-KEM alone is NOT hybrid. For data at rest, prefer a hybrid KEM (newer Node: 'MLKEM768-X25519') or HPKE,
// then use the shared secret ONLY through HKDF -> AES-256-GCM in the central crypto module (PQC-HYB-02).
```

### 6.9 Python — pyca/cryptography ≥ 48.0.0 (official wheels, or a build against OpenSSL ≥ 3.5)
```python
import ssl; print(ssl.OPENSSL_VERSION)   # must be >= 3.5 for default hybrid TLS groups
# ML-KEM (see https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mlkem/ for exact names in your version)
from cryptography.hazmat.primitives.asymmetric import mlkem
priv = mlkem.MLKEM768PrivateKey.generate()
shared, ct = priv.public_key().encapsulate()
assert priv.decapsulate(ct) == shared
```

### 6.10 Java — JDK ≥ 24 (ML-KEM / ML-DSA APIs), JDK ≥ 27 (hybrid TLS by default)
```java
// ML-KEM (JEP 496)
KeyPairGenerator g = KeyPairGenerator.getInstance("ML-KEM-768");
KeyPair kp = g.generateKeyPair();
KEM kem = KEM.getInstance("ML-KEM");
KEM.Encapsulated enc = kem.newEncapsulator(kp.getPublic()).encapsulate();
SecretKey ss = kem.newDecapsulator(kp.getPrivate()).decapsulate(enc.encapsulation());
// ML-DSA (JEP 497)
KeyPair sk = KeyPairGenerator.getInstance("ML-DSA-65").generateKeyPair();
Signature s = Signature.getInstance("ML-DSA"); s.initSign(sk.getPrivate()); s.update(msg); byte[] sig = s.sign();
// TLS: JDK 27 puts X25519MLKEM768 first by default. To set it explicitly:
// -Djdk.tls.namedGroups="X25519MLKEM768,x25519,secp256r1,secp384r1"
```

### 6.11 .NET — .NET 10, OpenSSL ≥ 3.5 (Linux) or PQC-capable Windows CNG
```csharp
if (MLKem.IsSupported)
{
    using MLKem key = MLKem.GenerateKey(MLKemAlgorithm.MLKem768);
    key.Encapsulate(out byte[] ciphertext, out byte[] sharedSecret);
    byte[] ss2 = key.Decapsulate(ciphertext);
}
// MLDsa / SlhDsa / CompositeMLDsa are [Experimental] in .NET 10 (SYSLIB5006): don't use in production without review.
```

### 6.12 Swift — iOS 26+ (CryptoKit). Check the type names against Apple's docs at run time.
```swift
import CryptoKit
if #available(iOS 26, macOS 26, *) {
    let priv = try MLKEM768.PrivateKey()
    let (sharedSecret, encapsulated) = try priv.publicKey.encapsulate()
    let ss2 = try priv.decapsulate(encapsulated)
    // For app-level hybrid encryption prefer HPKE with the X-Wing (ML-KEM-768 + X25519) ciphersuite.
}
// TLS: URLSession / Network framework already use hybrid PQ key exchange on iOS 26+ (no code needed).
```

### 6.13 PostgreSQL — server ≥ 18 linked to OpenSSL ≥ 3.5; client libpq with OpenSSL ≥ 3.5
```conf
# postgresql.conf
ssl = on
ssl_min_protocol_version = 'TLSv1.2'
ssl_groups = 'X25519MLKEM768:X25519:prime256v1'
```
```bash
psql "host=db.internal dbname=app user=app sslmode=verify-full sslrootcert=/etc/ssl/db-ca.pem"
```

### 6.14 AWS — ALB/NLB opt-in (CLI)
```bash
aws elbv2 modify-listener --listener-arn "$LISTENER_ARN" \
  --ssl-policy ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09
# FIPS: ELBSecurityPolicy-TLS13-1-2-FIPS-PQ-2025-09 . List current PQ policies first:
aws elbv2 describe-ssl-policies --query "SslPolicies[?contains(Name,'PQ')].Name"
```

---

## 7. Verification: proving PQ is negotiated

| What | Command or method | Expected |
|---|---|---|
| TLS server offers hybrid | `openssl s_client -connect host:443 -servername host -groups X25519MLKEM768 -brief </dev/null` (client OpenSSL ≥ 3.5) | `Negotiated TLS1.3 group: X25519MLKEM768` (fails the handshake if the server lacks it, which is good for a negative test) |
| TLS fallback still works | `openssl s_client -connect host:443 -groups X25519 -brief </dev/null` | Handshake OK with `X25519` |
| curl | `curl -sv --curves X25519MLKEM768 https://host/ -o /dev/null` (curl built with OpenSSL ≥ 3.5) | Handshake succeeds (verbose output names the group in recent curl versions) |
| testssl.sh | `testssl.sh -f host:443` (testssl.sh ≥ 3.2 knows the hybrid group code points and lists offered groups in the forward-secrecy section) | `X25519MLKEM768` listed |
| Browser | Chrome or Edge DevTools → **Privacy and security / Security** panel → Connection | Key exchange `X25519MLKEM768` |
| Wireshark | Filter `tls.handshake.type == 1`; inspect `supported_groups` and `key_share` | Group `0x11ec` (X25519MLKEM768) in ClientHello and ServerHello `key_share` |
| SSH | `ssh -v host 2>&1 | grep "kex: algorithm"` / `ssh-audit host` | `mlkem768x25519-sha256` |
| Nginx logs | `$ssl_curve` in `log_format` | `X25519MLKEM768` for modern clients |
| PostgreSQL 18 | `SHOW ssl_groups;` + packet capture | Hybrid group configured and negotiated |
| App-level KEM | KAT vectors (ACVP, CCTV) + cross-library round trip | All vectors pass; interop round trip OK |

---

## 7a. Sizes, identifiers, and names to retire

**Sizes in bytes** (FIPS 203/204/205). Use them for size budgets (PQC-AGI-03).

| Algorithm | Public key | Private key | Ciphertext / signature |
|---|---|---|---|
| ML-KEM-512 / 768 / 1024 | 800 / 1184 / 1568 | 1632 / 2400 / 3168 (or a 64-byte seed) | ciphertext 768 / 1088 / 1568; shared secret 32 |
| ML-DSA-44 / 65 / 87 | 1312 / 1952 / 2592 | 2560 / 4032 / 4896 (or a 32-byte seed) | signature 2420 / 3309 / 4627 |
| SLH-DSA-SHA2-128s / 128f / 192s / 256s | 32 / 32 / 48 / 64 | 64 / 64 / 96 / 128 | signature 7856 / 17088 / 16224 / 29792 |
| Classical, for comparison | X25519 32 · Ed25519 32 · P-256 65 | — | Ed25519 64 · ECDSA P-256 ~72 · RSA-2048 256 |
| TLS `X25519MLKEM768` key shares | client 1216 · server 1120 | — | ClientHello usually exceeds one packet (PQC-TLS-04) |

An ML-DSA-65 JWS is about 4.4 KB of base64url signature alone, so it won't fit a 4 KB cookie. Prefer opaque session tokens for browser sessions.

**Identifiers**

| Name | Where | Code point / spec |
|---|---|---|
| `X25519MLKEM768` · `SecP256r1MLKEM768` · `SecP384r1MLKEM1024` | TLS 1.3 groups | `0x11EC` · `0x11EB` · `0x11ED` (RFC 10024) |
| `X25519Kyber768Draft00` | TLS group, **obsolete** pre-standard Kyber | `0x6399`. Remove it (PQC-HYB-04) |
| `mlkem768x25519-sha256` | SSH key exchange | OpenSSH ≥ 9.9; default since 10.0 |
| `sntrup761x25519-sha512` | SSH key exchange | OpenSSH ≥ 8.5; default in 9.0–9.9 |
| `ssh-mldsa44-ed25519` | SSH hybrid signature key type | Enabled by default in OpenSSH 10.6 (Oct 2026); the experimental `@openssh.com` variant from 10.4–10.5 must be regenerated (PQC-SSH-02) |
| `ML-DSA-44/65/87`, key type `AKP` | JOSE / COSE | RFC 9964 |

**Pre-standard names to retire** (not interoperable with the FIPS versions: different encodings and domain separation): `Kyber`, `Kyber512/768/1024`, `X25519Kyber768Draft00`, `Dilithium2/3/5`, `SPHINCS+`, `Falcon` (before FIPS 206 is final). See PQC-HYB-04.

## 7b. Grep hints for the inventory (use with `scripts/pqc_scan.py`)

The scanner finds most of these automatically. Use the hints when you review a language by hand.

| Stack | Quantum-vulnerable or legacy APIs to look for | PQ-blocking overrides |
|---|---|---|
| Go | `rsa.EncryptOAEP`, `rsa.SignPKCS1v15`, `rsa.SignPSS`, `ecdsa.Sign`, `ed25519.Sign`, `ecdh.X25519()`, `ecdh.P256()`, `nacl/box`, `x509.CreateCertificate`, `jwt.SigningMethodRS256` | `CurvePreferences`, `GODEBUG=tlsmlkem=0`, `//go:debug tlsmlkem=0`, an old `go` line in `go.mod` |
| Python | `rsa.generate_private_key`, `padding.OAEP`, `ec.generate_private_key`, `ec.ECDH`, `X25519PrivateKey`, `Ed25519PrivateKey`, `nacl.public.Box`, `SealedBox`, `from Crypto.PublicKey import RSA`, `jwt.encode(..., algorithm="RS256")` | `ctx.set_ecdh_curve(...)` (pins one classical curve) |
| Node / TS | `publicEncrypt`, `privateDecrypt`, `generateKeyPair('rsa'\|'ec'\|'ed25519'\|'x25519')`, `createECDH`, `createDiffieHellman`, `{ name: 'RSA-OAEP' }`, `{ name: 'ECDH' }`, `tweetnacl` `box`, `crypto_box_seal`, `algorithm: 'RS256'` | `ecdhCurve`, `tls.DEFAULT_ECDH_CURVE`, `NODE_OPTIONS=--tls-*` |
| Java / Kotlin | `KeyPairGenerator.getInstance("RSA"\|"EC"\|"X25519"\|"XDH")`, `KeyAgreement.getInstance("ECDH")`, `Cipher.getInstance("RSA/...")`, `SHA256withRSA`, `SHA256withECDSA`, `SignatureAlgorithm.RS256`, `JWSAlgorithm.ES256` | `jdk.tls.namedGroups`, `SSLParameters.setNamedGroups`, Tomcat/Netty/Spring `server.ssl.*` curve pins |
| .NET | `RSA.Create`, `RSAEncryptionPadding`, `ECDsa.Create`, `ECDiffieHellman`, `SecurityAlgorithms.RsaSha256`, `EcdsaSha256`, `ProtectKeysWithCertificate` | `CipherSuitesPolicy`, OpenSSL config overrides |
| Rust | `RsaPrivateKey`, `Oaep::new`, `x25519_dalek`, `ed25519_dalek`, `ring::agreement`, `p256::ecdh`, `crypto_box`, `jsonwebtoken::Algorithm::RS256` | explicit `kx_groups`, `ring` chosen as the rustls provider |
| PHP / Ruby | `openssl_public_encrypt`, `openssl_pkey_new` (RSA/EC), `sodium_crypto_box`, `phpseclib` RSA, `OpenSSL::PKey::RSA`, `OpenSSL::PKey::EC`, `RbNaCl::Box`, `JWT.encode(..., 'RS256')` | stream `ecdh_curve`, `ctx.ecdh_curves=` |
| C / C++ | `RSA_public_encrypt`, `EVP_PKEY_RSA`, `EVP_PKEY_EC`, `EVP_PKEY_X25519`, `ECDH_compute_key`, `DH_compute_key` | `SSL_CTX_set1_curves_list`, `SSL_CTX_set1_groups_list` without an ML-KEM group |
| Config / IaC | `ssl_ecdh_curve`, `SSLOpenSSLConfCmd Groups`, `ssl-default-bind-curves`, `KexAlgorithms`, `HostKeyAlgorithms ssh-rsa`, Terraform `customer_master_key_spec = "RSA_*"`, `ssl_policy` without `-PQ-` | — |

Also review by hand what text search can't see: crypto done by frameworks (session cookies, CSRF, OAuth libraries, encrypted ORM fields, ASP.NET Core Data Protection key rings), algorithms chosen by environment variables, signed URLs (CDN key pairs, storage V4 signatures), WebAuthn and SAML (IdP- or authenticator-controlled), and systems outside the repo (CDN, load balancer, managed DB, KMS, identity provider, VPN, partners).

## 8. Sources (checked 2026-12-07)

- NIST FIPS 203/204/205: https://csrc.nist.gov/pubs/fips/203/final · https://csrc.nist.gov/pubs/fips/204/final · https://csrc.nist.gov/pubs/fips/205/final
- NIST PQC project (FIPS 206 / HQC status): https://csrc.nist.gov/projects/post-quantum-cryptography · https://csrc.nist.gov/presentations/2025/fips-206-fn-dsa-falcon
- NIST HQC selection: https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption
- NIST IR 8547 (final, 2026): https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf
- NIST SP 800-208: https://csrc.nist.gov/pubs/sp/800/208/final · NIST SP 800-227: https://csrc.nist.gov/pubs/sp/800/227/final
- NSA CNSA 2.0: https://media.defense.gov/2022/Sep/07/2003071834/-1/-1/0/CSA_CNSA_2.0_ALGORITHMS_.PDF
- IETF hybrid ECDHE-MLKEM for TLS, RFC 10024: https://www.rfc-editor.org/rfc/rfc10024.html (draft history: https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/)
- IETF HPKE PQ: https://datatracker.ietf.org/doc/draft-ietf-hpke-pq/ · Composite ML-DSA: https://datatracker.ietf.org/doc/draft-ietf-lamps-pq-composite-sigs/
- OpenSSL 3.5 release notes: https://openssl-library.org/news/openssl-3.5-notes
- OpenSSH 10.0 release notes / PQ page: https://www.openssh.com/txt/release-10.0 · https://www.openssh.com/pq.html
- pyca/cryptography changelog: https://cryptography.io/en/latest/changelog/ (checked 2026-12-08)
- RFC 9964 (ML-DSA in JOSE/COSE): https://www.rfc-editor.org/rfc/rfc9964.html · RFC 9370 (IKEv2 multiple key exchanges): https://www.rfc-editor.org/rfc/rfc9370.html
- OpenSSH 10.6 release: https://www.openwall.com/lists/oss-security/2026/10/06/2
- EU PQC roadmap: https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography
- Go: https://go.dev/doc/go1.24 · https://go.dev/doc/go1.26 · https://pkg.go.dev/crypto/hpke · https://pkg.go.dev/crypto/mlkem · https://pkg.go.dev/crypto/mldsa
- OpenJDK JEP 496 / 497 / 527: https://openjdk.org/jeps/496 · https://openjdk.org/jeps/497 · https://openjdk.org/jeps/527
- .NET 10 PQC: https://learn.microsoft.com/dotnet/core/whats-new/dotnet-10/libraries · https://devblogs.microsoft.com/dotnet/post-quantum-cryptography-in-dotnet/
- Node.js WebCrypto: https://nodejs.org/api/webcrypto.html
- pyca/cryptography changelog: https://cryptography.io/en/latest/changelog/
- Bouncy Castle 1.81: https://www.bouncycastle.org/resources/bouncy-castle-releases-java-1-81-and-c-net-2-6-1/
- Apple: https://support.apple.com/guide/security/secc7c82e533/web · https://support.apple.com/en-us/122756
- Android PQC (Mar 2026): https://blog.google/security/security-for-the-quantum-era-implementing-post-quantum-cryptography-in-android/
- Cloudflare PQC support matrix: https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/ · origins: https://blog.cloudflare.com/automatic-key-exchange-for-origins/
- AWS ALB/NLB PQ: https://aws.amazon.com/about-aws/whats-new/2025/11/network-load-balancers-post-quantum-key-exchange-tls · https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html
- AWS CloudFront PQ: https://aws.amazon.com/about-aws/whats-new/2025/09/amazon-cloudfront-TLS-policy-post-quantum-support
- AWS KMS ML-DSA: https://docs.aws.amazon.com/kms/latest/developerguide/mldsa.html · AWS KMS/ACM/Secrets Manager ML-KEM TLS: https://aws.amazon.com/blogs/security/ml-kem-post-quantum-tls-now-supported-in-aws-kms-acm-and-secrets-manager
- Azure Front Door TLS key exchange policy: https://learn.microsoft.com/azure/frontdoor/tls-key-exchange-policy · Azure App Service PQ TLS: https://azure.github.io/AppService/2026/11/09/post-quantum-tls-app-service-azure-functions.html
- Windows TLS supported groups (Schannel ML-KEM): https://learn.microsoft.com/windows/win32/secauthn/tls-supported-groups-in-windows-11-24h2-and-later
- Google Cloud LB PQ TLS: https://docs.cloud.google.com/load-balancing/docs/post-quantum-tls · Google Cloud PQC roadmap: https://cloud.google.com/blog/products/identity-security/pqc-in-plaintext-google-clouds-post-quantum-cryptography-roadmap
- NGINX PQC: https://blog.nginx.org/blog/pqc-nginx · HAProxy PQC: https://www.haproxy.com/blog/how-to-enable-post-quantum-cryptography-and-tls-termination-with-haproxy · Caddy tls: https://caddyserver.com/docs/caddyfile/directives/tls
- PostgreSQL `ssl_groups`: https://www.postgresql.org/docs/18/runtime-config-connection.html
- Open Quantum Safe: https://openquantumsafe.org/about/
- WICG WebCrypto modern algorithms: https://wicg.github.io/webcrypto-modern-algos/
- CycloneDX CBOM: https://cyclonedx.org/capabilities/cbom/
- Middlebox issues: https://tldr.fail/
