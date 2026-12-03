# Post-quantum (and "post-AI") cryptography — reference

**Valid as of 2026-12-03.** This field moves weekly. SKILL.md step 0 re-checks the news before every
use; if something here is contradicted by a newer primary source, the newer source wins and this file
should be updated (date + source).

Labels: **[verified]** = read in the primary source on the date above; **[secondary]** = from reputable
reporting that quotes the primary source; **[unverified]** = could not be confirmed — say so when used.

---

## 1. What happened (Nov 30 – Dec 3, 2026)

| Date | Event | Status |
|---|---|---|
| 2026-11-30 | Anthropic published four papers: a new quantum algorithm for certain module-lattice problems — the maths under ML-KEM and ML-DSA. Anthropic: no practical effect on today's systems, but "somewhat less confident in the math behind the two standards over the long run". The independent Cryptography Incident Review Group (results received 2026-11-16) called the required resources "galactic". Cloudflare and UK NCSC: no impact on deployed cryptosystems. | [secondary] CyberScoop, The Hacker News |
| 2026-12-02 | **NSA advisory** "Immediate Actions to Push Toward Post-Quantum" for National Security Systems (NSS): frontier AI companies privately disclosed discoveries affecting some cryptography in use. Actions: make CNSA 2.0 the priority and an acquisition requirement; inventory public-key crypto, signatures and firmware validation; TLS 1.3 with PQ settings; PQ-capable CAs and roots, reissue certificates; vendor updates; isolate what cannot be upgraded and watch live traffic for weak crypto; CNSA 1.0 as an interim option. Scope: NSS only. Page 1 (seen 2026-12-03 as a third-party screenshot): step 1 inventories TLS, IPsec, SSH, PKI/certificates, code signing, Wi-Fi and identity credentials, recording the algorithm used for key establishment, signatures and certificates, and flags anything not approved in CNSA 2.0 or CNSA 1.0 — naming DSA, elliptic curves other than P-384/P-521 for ECDH or ECDSA, EdDSA, deprecated Diffie-Hellman groups and pairing-based cryptography (see §6b). | [secondary] CyberScoop, The Hacker News; page 1 via screenshot; nsa.gov refused automated fetch, primary PDF not located |
| 2026-12-02 | Joint statement NSA + CISA + ONCD: the advances "do not present an immediate and widespread threat" to cryptography in use; still asks industry to upgrade quickly. | [secondary] |
| 2026-12-02/03 | **Joint industry statement** — Amazon, Anthropic, Apple, Cloudflare, Google, Microsoft, OpenAI, Oracle: two sentences backing the US guidance to move to the NIST PQC standards and to accelerate the migration as soon as possible. No deadline, no reason given. | [secondary] text quoted identically by several outlets |
| 2026-12-03 | Matthew Prince (Cloudflare CEO): briefed on something, "a big deal", details not shareable; calls it "post-AI" cryptography; asked which systems: anything using RSA or elliptic-curve cryptography; asked about RSA-2048: "There are things worse than that." | [secondary] |
| 2026-12-03 | Crypto-asset reactions. The NSA advisory names neither Bitcoin nor Ethereum; agencies: no public evidence the findings allow theft of BTC/ETH funds. **Adam Back** (Blockstream): the advisory reuses a 2016 elliptic-curve list, nothing new for Bitcoin. **Filippo Valsorda**: reads it as a sign that widely used 256-bit elliptic-curve systems may be broken or much weaker than expected. Neither view is confirmed; the advisory does not establish that secp256k1 is compromised. "$521 bn at risk" headlines = third-party estimates of coins under exposed public keys, not from the NSA. | [secondary] CoinDesk, BeInCrypto |

**What is NOT known:** which algorithms are affected, which lab disclosed what, and whether it is the
lattice papers. Anything beyond "RSA/ECC should be treated as at risk, migrate faster" is
**speculation** and must be labelled so. Two consequences for advice:
1. RSA/ECC (incl. X25519, P-256, Ed25519, secp256k1) → treat as the thing to migrate away from.
2. Lattice schemes (ML-KEM, ML-DSA) carry slightly more long-run doubt than before → prefer **hybrid**
   (PQ + classical) for key exchange, keep **crypto-agility**, and consider hash-based SLH-DSA where a
   conservative signature is needed.

## 2. Threat model — classify by TYPE, not by "it contains RSA"

| Type | Examples | Attack | Urgency |
|---|---|---|---|
| **KEX** key exchange / key transport | TLS key share (X25519, P-256 ECDHE, RSA key transport), SSH KEX, WireGuard/Tailscale, VPNs, encrypted e-mail (S/MIME, PGP) | **Store now, decrypt later (HNDL)**: traffic recorded today is decrypted once the break exists. | **Now.** A later switch cannot protect copies already taken. |
| **SIG** signatures / authentication | X.509 certificates (sha256WithRSA, ecdsa-with-SHA256), JWT/OIDC (RS256, ES256), SSH host and user keys (ed25519, RSA), code/firmware signing, bitcoin/ethereum (secp256k1) | Forgery — possible only once the break exists; no retroactive harm to past traffic. OpenSSH: "there is no analogous store now, decrypt later". | Medium. Usually the **issuer/vendor** migrates (CA, Google, OpenSSH). Firmware roots of trust and long-lived signed artefacts are the exception — hard to change later. |
| **SYM** symmetric ciphers, MACs | AES, ChaCha20, HMAC, session-cookie signing | Grover's search needs ~2^(k/2) cipher evaluations instead of 2^k, but it runs serially and parallelises badly (P machines gain only √P), so it does NOT simply halve security in practice. | Low. AES-128 = NIST security category 1 (acceptable); ChaCha20 has a 256-bit key; AES-256 = category 5 for long-lived secrets and CNSA 2.0. [verified NIST IR 8547 Table 1/6] |
| **HASH** | SHA-2/3, MD5, SHA-1 | Collision/preimage; PQC changes little. | SHA-256+ fine. SHA-1 deprecated for all remaining technical uses, disallowed in FIPS modules after 2030 [verified IR 8547]. **MD5/SHA-1 as an ID, cache key, dedup key or vendor checksum is NOT a vulnerability.** |

**Mosca's inequality** sets urgency: if *x* (years the data must stay secret) + *y* (years to migrate)
> *z* (years until a cryptographically relevant break), you are already late. A credential, a tax
record or a private key has a large *x*; a public market price has *x* ≈ 0.

**Certificate chains — authentication is only as strong as the client's whole trust store.**
1. A post-quantum key exchange protects against *passive* recording only. Whoever can forge a
   certificate the client accepts can sit in the middle and run the PQ key exchange with the client
   themselves. Authentication protects the key exchange — but only from the day of a break onward,
   only actively, in real time, and never retroactively. That is why KEX comes first and SIG second.
2. Every key in the path counts: a P-256 leaf under an RSA-2048 intermediate under an RSA-2048 root
   (a common DigiCert path) is broken when the weakest of them is. Measure the whole path
   (`probe_tls.sh` column `CHAIN`), not just the leaf.
3. **The chain a server sends is not what decides it.** A browser accepts a certificate for the name
   from *any* CA in its trust store; an attacker with a break forges with whichever root or
   intermediate is easiest, not with the one the site chose. Certificate Transparency does not stop
   this either: logs sign their timestamps with ECDSA P-256 or RSA (RFC 6962 §2.1.4), so they are
   forgeable the same way. Measured 2026-12-03: the Homebrew `ca-certificates` bundle holds 180 roots
   — 122 RSA, 58 EC, **0 post-quantum**. Switching one site to a PQ chain therefore buys nothing until
   clients drop the classical roots: that is the browsers' and CAs' migration (owner VENDOR).
4. What a site operator controls: (a) WebPKI — automated issuance (ACME, short lifetimes) so moving
   to a PQ chain is a config change the day CAs offer one, and no pinned key without a rotation plan.
   A public CA's intermediate that expires after 2030 is the CA's to replace (ACME follows it
   automatically) — not a finding unless it is pinned; (b) **channels where it owns both ends** — its own mobile
   or desktop apps, devices, SIP phones, SDKs, server-to-server and mTLS integrations. There it can
   pin or run a private PKI and move to hybrid/PQ signatures (§3) without waiting for the WebPKI.

## 3. What to use (the target state)

| Use | Use this | Notes |
|---|---|---|
| TLS key exchange | **TLS 1.3 + X25519MLKEM768** (hybrid) | IANA/IETF draft-ietf-tls-ecdhe-mlkem. FIPS/NIST-curve contexts: SecP256r1MLKEM768, SecP384r1MLKEM1024. Pure MLKEM1024 for CNSA 2.0 [unverified exact profile]; outside CNSA prefer hybrid (§1: slightly more long-run doubt about lattices), but a negotiated pure ML-KEM group still counts as post-quantum (🟢). TLS 1.2 cannot carry PQ groups — a TLS 1.2-only server is classical by construction. |
| SSH key exchange | **mlkem768x25519-sha256** (OpenSSH ≥ 9.9, default ≥ 10.0); sntrup761x25519-sha512 — named `sntrup761x25519-sha512@openssh.com` since 8.5 (default 9.0), the unsuffixed alias only since 9.9 | [verified openssh.com/pq.html; the 8.5/9.9 naming confirmed live 2026-12-03 on an OpenSSH 8.9 server]. Ubuntu 22.04/24.04 and Debian 12 servers offer only the `@openssh.com` name. OpenSSH ≥ 10.1 warns on non-PQ KEX (`WarnWeakCrypto`). SSH picks the FIRST client algorithm the server also supports. |
| Key encapsulation (apps) | **ML-KEM** (FIPS 203), ML-KEM-768 general, ML-KEM-1024 for CNSA 2.0 | Prefer hybrid combiners (NIST SP 800-56C composite allowed [verified IR 8547 §3.2.1]). |
| Signatures | **ML-DSA** (FIPS 204); **SLH-DSA** (FIPS 205, hash-based — conservative hedge against lattice doubt); LMS/HSS, XMSS (SP 800-208) for firmware | WebPKI PQ certificates are not broadly deployed yet [unverified status]; you mostly wait for the CA/vendor and keep agility. NIST will accept dual (hybrid) signatures in FIPS 140 validation [verified IR 8547 §3.2.2]. |
| Symmetric | AES-256-GCM, ChaCha20-Poly1305 (XChaCha20-Poly1305 when nonces are random at high volume); HMAC-SHA-256 with ≥ 256-bit keys | AEAD only. A nonce never repeats under one key: random 96-bit GCM nonces only up to 2^32 messages per key (NIST SP 800-38D §8.3) — above that a counter or XChaCha20 [secondary, SP 800-38D not re-read]. DES, 3DES, RC4, Blowfish, ECB, unauthenticated CBC = broken today, not a PQ question. |
| Hash | SHA-256/384/512, SHA-3 | |
| Password storage | **Argon2id** m = 19 MiB (19456 KiB), t = 2, p = 1 minimum — equivalent OWASP pairs: m = 46 MiB/t = 1, 12 MiB/t = 3, 9 MiB/t = 4, 7 MiB/t = 5 (p = 1); else scrypt N = 2^17, r = 8, p = 1; bcrypt cost ≥ 10 only for legacy (72-byte input limit); PBKDF2-HMAC-SHA256 600 000 iterations (SHA-512: 220 000) only where FIPS-140 is required | Not a quantum question (slow hash, symmetric). Optional pepper kept in a vault/Keychain, never beside the hash. [verified OWASP Password Storage Cheat Sheet, 2026-12-03] |
| Key derivation | From a password: the password-storage functions above. From a high-entropy secret: HKDF-SHA-256 (RFC 5869) with a distinct `info` per purpose | One key, one purpose. |
| Randomness | OS CSPRNG only: Python `secrets` / `os.urandom`, JS `crypto.getRandomValues`, Apple `SecRandomCopyBytes`; tokens ≥ 256 bits | Never `random`, `Math.random`, time or `uuid1` for anything an attacker could guess. |
| Czech regulated context | NÚKIB *Minimální požadavky na kryptografické algoritmy* v4.1 (2026-03-04), chapter 4: standalone PQ KEM, hybrid KEM, standalone PQ signature; reportedly approves ML-KEM/ML-DSA only at security level 5 | [secondary, unverified detail] Binding for obligated entities via §26 d) vyhl. 82/2018 Sb. |

## 4. Deadlines (what regulators actually say)

| Who | Rule | Status |
|---|---|---|
| NIST IR 8547 (final, 2026-10-27) | RSA, ECDSA (≥112-bit), EdDSA (≥128-bit) signatures; finite-field DH/MQV, EC DH/MQV, RSA key establishment (≥112-bit): **deprecated after 2030, disallowed after 2035**. "Legacy use" = only decrypt/verify already-protected data. Hybrids accommodated. | [verified PDF, Tables 2 and 4, §3.2] |
| EO 14412 (2026-06-22) | US federal high-value/high-impact systems: PQ **key establishment by 2030-12-31**, PQ **signatures by 2031-12-31**; FAR rule: covered contractors comply with PQ FIPS by 2030-12-31. | [verified Federal Register text] |
| NSA CNSA 2.0 | New National Security System acquisitions must be quantum-resistant from **2027-01-01**; legacy phased out by 2030. | [secondary] |
| EU Coordinated Implementation Roadmap (June 2025) | Member states start by end-2026; high-risk use cases / critical infrastructure by end-2030; medium-risk by 2035. | [secondary; Commission page] |
| UK NCSC | Discovery and planning by 2028, highest-priority migration by 2031, full by 2035. | [secondary] |
| Industry | Cloudflare and Google: full PQ (incl. authentication) by 2029. Cloudflare: 73 % of human traffic PQ-encrypted (Dec 2026). | [secondary] |

## 5. Platform facts and traps (measure — these are why "the library supports it" is not enough)

| Component | Fact | How to check |
|---|---|---|
| OpenSSL ≥ 3.5 | Default groups prefer hybrid PQ; default key shares X25519MLKEM768 + X25519 [verified 3.5 release notes]. CVE-2026-2673: a TLS 1.3 server using the `DEFAULT` keyword may pick an unexpected group and miss PQ — fixed in 3.5.6+ [secondary]. | `openssl version`; `python -c "import ssl;print(ssl.OPENSSL_VERSION)"` |
| Python | Uses the OpenSSL it was built against — each interpreter/venv can differ. With OpenSSL ≥ 3.5, `ssl`, requests, httpx, aiohttp negotiate X25519MLKEM768 with no code change (measured 2026-12-03, Python 3.13 + OpenSSL 3.6.4; 3.14 + 3.5.8). | `scripts/client_kex.py` with the project's interpreter |
| **macOS `/usr/bin/curl`** | SecureTransport + **LibreSSL 3.3.6: no ML-KEM** → X25519 only, even to PQ servers. Any project shelling out to `curl` is classical. Homebrew curl (OpenSSL 3) — measure. | `client_kex.py` lists every curl |
| macOS `/usr/bin/openssl` | LibreSSL — cannot probe PQ. Use Homebrew OpenSSL ≥ 3.5. | `probe_tls.sh` picks one automatically |
| **macOS SSH client** | `/etc/ssh/crypto.conf` sets `KexAlgorithms ^ecdh-sha2-nistp256` → classical P-256 is offered FIRST, so OpenSSH 10.x negotiates classical KEX even with PQ-capable servers (measured: github.com supports mlkem768x25519 but negotiates ecdh-sha2-nistp256). **Fix:** in `~/.ssh/config` under `Host *`: `KexAlgorithms ^mlkem768x25519-sha256,sntrup761x25519-sha512,sntrup761x25519-sha512@openssh.com` (keeps classical fallback for old servers; first obtained value wins over the system file — verified with `ssh -G`). The list names algorithms only OpenSSH ≥ 9.9 knows: an older client rejects the whole line, so do not copy this config to such a machine (`ssh -Q kex` lists what it knows). | `scripts/probe_ssh.sh host` → `FIXABLE-CLIENT` |
| Apple iOS/iPadOS/macOS 26 | URLSession and Network.framework advertise X25519MLKEM768 by default [verified Apple support 122756 via search]. Older OS = classical. | OS floor of the app |
| Browsers, Go, Java | Chrome/Edge/Firefox PQ by default; Go ≥ 1.24 default X25519MLKEM768; Java default from JDK 27 (JEP 527) [secondary: Cloudflare pqc-support page — re-check]. | developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support |
| WireGuard / Tailscale | Classical Curve25519 key exchange; WireGuard's optional pre-shared key is the only PQ hedge. Tailscale PQ status [unverified]. | — |
| CDN-fronted sites | PQ to the edge (Cloudflare, Google) says nothing about the edge→origin leg. | — |
| Bitcoin / Ethereum | secp256k1 ECDSA/Schnorr signatures — exactly "elliptic curve". Owner NOBODY (protocol); risk is to the asset. **Exposure = public key on chain** ("harvest now, forge later"): BTC P2PK outputs (incl. ~1M BTC attributed to Satoshi), reused addresses, **every Taproot (P2TR) output** (key visible by design); never-spent P2PKH/P2WPKH hide the key behind a hash until spent (then a short mempool window). Estimates 4–7M BTC exposed [secondary, unverified]. ETH: the key is recoverable from any signature → every account that ever sent a transaction is exposed; consensus also uses BLS signatures and KZG commitments (both elliptic-curve). SHA-256 mining is not at risk. **Migration state:** BIP-360 (renamed P2QRH → P2TSH → **P2MR**, Pay-to-Merkle-Root) merged as Draft Feb 2026, testnet only (BTQ v0.3.0, 2026-03-19), no mainnet activation; Blockstream plans a PQ-signature proposal in 2027; even after a soft fork every holder must move coins, and lost coins raise an unresolved freeze-or-allow-theft question. Ethereum: EF PQ team since Jan 2026 (pq.ethereum.org), core PQ infrastructure targeted ~2029 (a target, not a commitment); 2024 emergency-hard-fork contingency (roll back, recover via proof of seed). | investment question, not a code fix — opsec only: no address reuse, cold BTC on never-spent non-Taproot addresses |

## 6. Severity rules (deterministic — apply, do not re-judge)

Owner: **US** (our code/config/server), **VENDOR** (counterparty server, library, OS, CA, IdP), **NOBODY** (protocol).

| Severity | Rule |
|---|---|
| **HIGH** | Classical or no KEX (TLS 1.2-only included) on a channel **we control** carrying long-lived secrets (credentials, keys, personal/financial records); certificate verification disabled; a server we operate accepting TLS < 1.2; plaintext HTTP carrying secrets or credentials; private key committed to git; a literal secret in code (`HARDCODED-SECRET`); a non-cryptographic RNG producing a token, key, nonce or salt (`WEAK-RANDOM`, confirmed on opening); passwords through a fast hash (`PASSWORD-FAST-HASH`); JWT verification weakened (`JWT-UNSAFE`); a broken cipher or a constant nonce protecting real data (`CIPHER-BROKEN`, `STATIC-NONCE`); MD5/SHA-1 in a security role (`WEAK-HASH-SECURITY`). |
| **MEDIUM** | Client config forcing classical KEX where the server supports PQ (`FIXABLE-CLIENT`, e.g. macOS SSH); classical KEX at a **VENDOR** endpoint that carries **our credentials/API keys/personal data** (we cannot fix — mitigate: rotate the key, shorten its life, prefer another channel, ask the vendor); our own RSA/EC keys protecting long-lived data; TLS 1.2-only servers we operate that carry no long-lived secrets (with secrets: HIGH); a **VENDOR** server that still accepts TLS 1.0/1.1 next to TLS 1.2+ on a channel carrying our credentials (modern clients refuse to go below 1.2, so the risk is to old or downgraded clients; a server WE operate doing this is HIGH); a binary we call (curl) that cannot do PQ while the server can; password-hash parameters below §3 (`PASSWORD-KDF-WEAK`); a secret or MAC compared with `==` on a network-facing check (`TIMING-COMPARE`, confirmed on opening); an unauthenticated cipher mode with no MAC in sight (`CIPHER-UNAUTH`, confirmed on opening); a classical certificate chain on a channel where **we control both ends** (our own app/device trust store, pinned keys, private PKI, mTLS) whose CA or pinned key stays valid past 2030 — NIST IR 8547 deprecates RSA/ECDSA signatures after 2030 and here we can migrate without waiting for the WebPKI (§2 certificate chains, point 4b). |
| **LOW** | Signatures we only verify (JWT/OIDC from an IdP, server certificates, SSH host keys) — track the vendor; a classical **WebPKI** certificate chain on a server we operate (owner US for the CA choice, but a PQ chain buys nothing until browsers and CAs migrate, §2 certificate chains) — the fix is agility: automated issuance, no long-lived pins; classical KEX to endpoints serving only public data; Tailscale/WireGuard on a home LAN. |
| **INFO** | MD5/SHA-1 as identifiers or vendor checksums; HMAC/session signing; AES-128 for short-lived data; password hashing at or above §3 (`PASSWORD-KDF`); anything already PQ. |

Scanner hits in the context-based categories (`WEAK-RANDOM`, `TIMING-COMPARE`, `CIPHER-UNAUTH`, `STATIC-NONCE`) are lines to OPEN, not findings: a random pick in a test-data generator, a DOM render signature or a file-integrity digest compare is not a vulnerability — drop it, the way `HASH-ID` is dropped.

Classical (non-PQ) failures — expired certificate, hostname mismatch, TLS < 1.2, verification off — are
reported too, and outrank PQ findings: they are exploitable today. Severity says what is at stake, the
§6a label says what kind of weakness it is; inside one severity, ⚫ and ⛔ rows come before 🔴 and 🟠.
Apply the rows top-down — the first row that matches decides, so each finding gets exactly one severity.

## 6a. Status labels — what the reader sees first (plain English, fixed vocabulary)

A reader who does not know that "TLS 1.2, ECDHE P-256" is classical must still see at a glance that it
is breakable. Every report row therefore leads with ONE short label from this table — never a bare
algorithm name — and the report prints, once under the table, the legend sentence of each label it
used. The algorithm follows as evidence. This table is the only place that maps measurements to
labels; do not invent variants. A row's label is its WORST part (a 🔴 key exchange with a 🟠
certificate is 🔴) — with ONE exception: a classical **WebPKI** certificate chain never demotes a
post-quantum key-exchange row, because every public chain is classical today (§2 certificate chains;
0 of 180 trust-store roots are PQ). So: Mode B reports **key exchange** and **certificate chain** as two
rows (e.g. 🟢 OK + 🟠 SIGNATURE · LOW); Mode A lists such hosts under 🟢 and adds one line under the
table: "🟠 N public certificate chains are classical (ecosystem-wide, LOW)". A chain on a channel we
control both ends of (private PKI, pinning, mTLS) keeps its own 🟠 row. A label is not a severity:
"🔴 VULNERABLE · LOW" is normal for a public page whose data is worthless to a recorder.

`probe_tls.sh` verdicts map as: PQ → 🟢; PQ-CAPABLE → 🔴 (a normal client gets the classical group);
CLASSICAL → 🔴; LEGACY-TLS → ⛔; UNREACHABLE → ⚪ — and **any `CERT_VERIFY` other than `0 (ok)`, or
any `LEGACY_ACCEPTED` other than `no`, overrides the row to ⛔ BROKEN NOW**, whatever the key exchange (a PQ handshake with an expired or
mismatched certificate is broken today). `probe_ssh.sh`: PQ → 🟢; FIXABLE-CLIENT and
CLASSICAL-SERVER → 🔴; INCOMPLETE and UNREACHABLE → ⚪.

| Table label (verbatim) | Legend sentence under the table (verbatim) | Measured as (any of) |
|---|---|---|
| 🔴 **VULNERABLE** | Classical key exchange: traffic recorded today can be decrypted once RSA and elliptic curves are broken ("harvest now, decrypt later"). | TLS key share X25519, X448, P-256/P-384/P-521 (ECDHE, "prime256v1", "secp384r1"), finite-field DHE, RSA key transport; **any TLS 1.2 connection** (cannot carry PQ, §3); SSH `curve25519-sha256`, `ecdh-sha2-nistp*`, `diffie-hellman-group*`; WireGuard/Tailscale without PSK. Also a server that *supports* PQ but **picks the classical group by default** (`PQ_OFFER` set, `DEFAULT_GROUP` classical) — normal browsers get the classical one. |
| 🟠 **SIGNATURE** | Classical signature/certificate: past traffic is safe; it can be forged only after a break; the issuer replaces it. | Certificate `sha256WithRSAEncryption`, `ecdsa-with-SHA256/384`, RSA/EC key — anywhere in the `CHAIN` column (leaf, intermediate or trust anchor; `CHAIN_PQ` = `no`); JWT RS256/ES256; SSH host/user keys ed25519, ecdsa, rsa; secp256k1. |
| 🟢 **OK** | Post-quantum key exchange (hybrid or pure ML-KEM), negotiated by default. | TLS `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`, `MLKEM768`, `MLKEM1024`; SSH `mlkem768x25519-sha256`, `sntrup761x25519-sha512` (also `@openssh.com`). |
| ⚫ **UNENCRYPTED** | Anyone on the network path can read it today — worse than everything above. | Plain HTTP, a non-TLS port carrying data (only when non-TLS is established, e.g. the server answers in clear or the vendor documents it). Loopback-only (127.0.0.1) traffic is not this — say "local only (loopback)". |
| ⛔ **BROKEN NOW** | Exploitable today with ordinary tools, no quantum computer needed — fix this before any post-quantum item. | Certificate verification off, expired certificate, hostname mismatch, TLS < 1.2 (`LEGACY-TLS`, or still accepted next to TLS 1.2/1.3: `LEGACY_ACCEPTED` ≠ no), an incomplete or untrusted chain (`CERT_VERIFY` ≠ `0 (ok)`, e.g. 20/21 = server omits an intermediate, 18/19 = self-signed); a confirmed hit in `HARDCODED-SECRET`, `WEAK-RANDOM`, `PASSWORD-FAST-HASH`, `PASSWORD-KDF-WEAK`, `JWT-UNSAFE`, `TIMING-COMPARE`, `CIPHER-BROKEN`, `CIPHER-UNAUTH`, `STATIC-NONCE`, `WEAK-HASH-SECURITY`. |
| ⚪ **NOT MEASURED** | Could not be measured (proprietary protocol, unreachable); no guess either way. | Connection refused/reset to a TLS handshake on a proprietary port, unreachable host, an edge→origin leg. |

Plain names for the technical types: KEX → "key exchange", SIG → "signature / certificate",
SYM → "data cipher", HASH → "hash". AES-128/256, ChaCha20, SHA-256 are **not** a quantum problem — when
they appear in a measurement (e.g. "AES-256-GCM"), leave them out of the label or add "(data cipher
fine)" so the reader does not mistake a strong cipher for the weak part.

## 6b. Optional CNSA lens (US National Security Systems, or a client that requires CNSA)

Use only when asked, or when the system is a US National Security System. It adds a "CNSA" note to a
row; it never changes the §6 severity or the §6a label.

| Suite | Approved | Status |
|---|---|---|
| **CNSA 2.0** (target) | ML-KEM-1024 key establishment; ML-DSA-87 signatures; LMS / XMSS for firmware and software signing; AES-256; SHA-384 / SHA-512 | [secondary — NSA CNSA 2.0 advisory (2022), not re-read] |
| **CNSA 1.0** (interim, per the 2026-12-02 advisory) | ECDH and ECDSA on **P-384** (P-521 also named in the advisory); RSA ≥ 3072; DH ≥ 3072; AES-256; SHA-384 | [secondary — CNSSP-15 values from memory, not re-read] |
| **Flagged by the advisory** (in neither suite) | DSA; elliptic curves other than P-384/P-521 for ECDH or ECDSA — so **X25519, P-256 and Ed25519/EdDSA**; deprecated Diffie-Hellman groups; pairing-based cryptography | [secondary — advisory page 1, screenshot 2026-12-03] |

Consequences under this lens: X25519MLKEM768 is not CNSA 2.0 (CNSA wants ML-KEM-1024; whether a
hybrid with P-384 is accepted is [unverified]); RSA-2048 anywhere (e.g. a common WebPKI intermediate) and
every P-256 leaf are flagged; the WebPKI cannot satisfy CNSA today, so CNSA systems use a private PKI.
Adam Back's remark (§1) that the advisory reuses a 2016 curve list is consistent with this table.

## 7. Sources

- NIST IR 8547 final — https://csrc.nist.gov/pubs/ir/8547/final (PDF https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf) [verified]
- OWASP Password Storage Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html [verified 2026-12-03]
- FIPS 203 / 204 / 205 — https://csrc.nist.gov/pubs/fips/203/final , /204/final , /205/final
- EO 14412 — https://www.federalregister.gov/documents/2026/06/25/2026-12909/securing-the-nation-against-advanced-cryptographic-attacks [verified]
- NSA press release (2026-12-02) — https://www.nsa.gov/Press-Room/Press-Releases-Statements/Press-Release-View/Article/4662430/ [fetch refused; content via CyberScoop https://cyberscoop.com/nsa-post-quantum-cryptography-advisory/ and The Hacker News https://thehackernews.com/2026/12/nsa-urges-immediate-post-quantum.html]
- Joint industry statement — https://x.com/AnthropicAI/status/2128328091781226844 (anthropic.com page not located)
- OpenSSH PQ — https://www.openssh.com/pq.html [verified]; release notes https://www.openssh.com/txt/release-10.0 , /release-10.1
- OpenSSL 3.5 notes — https://openssl-library.org/news/openssl-3.5-notes [verified]
- IETF hybrid TLS — https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/
- Certificate Transparency log signatures (ECDSA P-256 or RSA) — RFC 6962 §2.1.4, https://www.rfc-editor.org/rfc/rfc6962#section-2.1.4
- Apple — https://support.apple.com/en-gb/122756
- Cloudflare client/server support matrix — https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/
- EU roadmap — https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography
- BTC/ETH reactions — https://www.coindesk.com/tech/2026/12/03/u-s-says-ai-discoveries-affect-cryptography-in-use-is-bitcoin-s-math-at-risk , https://beincrypto.com/adam-back-nsa-advisory-bitcoin-quantum/ [secondary]
- BIP-360 / P2MR — https://cointelegraph.com/features/bitcoin-s-quantum-upgrade-path-what-bip-360-changes-and-what-it-does-not , https://quantumcomputingreport.com/btq-technologies-deploys-bip-360-on-bitcoin-quantum-testnet-v0-3-0/ [secondary; BIP repo not read]
- Ethereum PQ roadmap — https://ethereum.org/en/roadmap/future-proofing/ , https://pq.ethereum.org [not read directly]
- NÚKIB v4.1 — https://portal.nukib.gov.cz/storage/uploads/2026/03/04/doporuceni-kryptograficka-bezpecnost-v4-1_uid_69a8216e3deb1.pdf [not read]
