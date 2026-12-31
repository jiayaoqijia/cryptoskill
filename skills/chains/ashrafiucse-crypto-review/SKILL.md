---
name: crypto-review
description: Finds cryptographic weaknesses in code — weak ciphers (DES, RC4, ECB mode), weak hashes (MD5, SHA-1) used for security purposes, hardcoded keys/IVs/salts, predictable randomness (Math.random, random, time-based tokens), disabled certificate verification, and undersized key lengths. Also triages encoded/encrypted blobs: recursively decodes encoding layers (base64/hex/gzip/…), brute-forces classical ciphers, decodes JWT payloads, identifies one-way hashes and keyed envelope formats, and flags ciphertext+hardcoded-key chains. Use when auditing anything involving encryption, hashing, tokens, certificates, random number generation, or encoded blobs.
license: MIT
---

# Cryptography Review

## 1 — Quick sweep

```bash
rg -n -i "md5|sha1|des\b|rc4|ecb|cbc\(|blowfish|math\.random\(\)|random\.random\(\)|srand\(|new date\(\)\.gettime\(\)|nanoid\(|uuid\.v1\(" -g '!*.md' -g '!*.lock' -g '!*-lock.yaml' -g '!*.sum' -g '!*.snap'
rg -n -i "rejectunauthorized\s*:\s*false|insecureskipverify\s*:\s*true|verify\s*=\s*false|ssl_verify|checkhostname|node_tls_reject_unauthorized" -g '!*.md' -g '!*.lock' -g '!*.sum'
rg -n -i "aes\.|createcipheriv|crypto\.randombytes|secrets\.|urandom|crypto/rand|rand\.read"
rg -n -i "(key|iv|salt|secret|passphrase)\s*[:=]\s*[\"'][a-z0-9]{8,}[\"']"
rg -n -i "generate_private_key|keypairgenerator|rsa\.generatekey|openssl::pkey::rsa|generatemultiprimekey" -g '!*.md' -g '!*.lock' -g '!*.sum'
rg -n -i "key_size\s*=\s*(512|768|1024|1536)|initialize\s*\(\s*(512|768|1024|1536)\s*\)|pkey::rsa\.new\s*\(\s*(512|768|1024|1536)|generatekey\s*\([^,]+,\s*(512|768|1024|1536)" -g '!*.md' -g '!*.lock'
rg -n -i "protocol_sslv|protocol_tlsv1\b|protocol_tlsv1_1\b|tlsv1\.1|sslv3" -g '!*.md' -g '!*.lock'
rg -n "SECP192R1|SECP224R1|SECT163K1|SECT163R2|secp192k1|prime192v1" -g '!*.md' -g '!*.lock'
```

The last four greps are the key-generation sweep (community-rule watch
#194, 2026-12): the census line (5th) intentionally fires on SAFE
generation sites too — it is the "where to look" list; the weak-size line
(6th) is the finding. `PROTOCOL_TLSv1_2` and `PROTOCOL_TLS_SERVER/CLIENT`
are safe (minimum pinned / negotiated); only TLSv1, TLSv1_1, and the
SSL-family constants are findings. `initialize(keyBits)` with a variable
needs a manual size check (§3 Length).

## 1.5 — Crypto inventory sweep (CBOM discipline)

The greps above only fire on primitives already known to be weak. Before
judging hits, build the inventory: EVERY crypto call site, including
strong and classical ones — crypto the sweep never sees (hand-rolled
helpers, shadow constructs) is invisible to every known-bad grep. ToB
Cryptogrep (2026-12): a point-in-time crypto bill of materials is the
precondition for any disposition decision (post-quantum policy, key
rotation, algorithm review). Census greps fire on SAFE library use BY
DESIGN — they are the where-to-look list, not findings:

```bash
rg -n -i "from cryptography|import cryptography|Crypto\.|Cryptodome|javax\.crypto|java\.security|bouncycastle|crypto/rand|golang\.org/x/crypto|require\(['\"]crypto['\"]\)|require\(['\"]node:crypto['\"]\)|crypto\.subtle|CryptoKit|CommonCrypto|openssl|mbedtls|libsodium|tink|RustCrypto|System\.Security\.Cryptography" -g '!*.md' -g '!*.lock' -g '!*.sum' -g '!gradle.lockfile'
rg -n -i "def\s+\w*(encrypt|decrypt|cipher|crypt)|function\s+\w*(encrypt|decrypt|cipher)" -g '!*.md'
# find greps: hand-rolled XOR assembly with no library behind it (unknown-algorithm shapes);
# bit-math noise (checksums, twiddling) is dispositioned by the finding gate below, not by the grep
rg -n "\.append\(\s*\w+\s*\^" -g '*.py' -g '!*.md'
rg -n "charCodeAt\([^)]*\)\s*\^" -g '{**/*.js,**/*.ts}' -g '!*.md'
```

Classify every hit: algorithm, operation, key source, purpose (§2 table).
A census hit with NO library call behind it is an UNKNOWN-ALGORITHM
finding: hand-rolled ciphers (XOR assembly loops — `append(ch ^ ...)` /
`charCodeAt` arithmetic — bespoke "obfuscation", homebrew constructions)
protecting real data are §3 custom crypto — HIGH by default even when no
weak-primitive name matches. Post-quantum policy: classical asymmetric
crypto (X25519, ECDH P-256, RSA-2048) is quantum-vulnerable BY POLICY —
inventory rows get a PQ-radar note, never a severity finding on its own.
The report's crypto section (§4) opens with this inventory table before
any weakness rows.

## 2 — Judge each hit by purpose

Context decides severity. The same MD5 is noise in a cache key and CRITICAL in a password hash.

| Purpose | Weak (flag) | Strong (OK) |
|---|---|---|
| Password storage | MD5/SHA1/SHA-256, unsalted | bcrypt, argon2id, scrypt, pbkdf2(≥100k iters) |
| Integrity/MAC | MD5, SHA-1, homemade "XOR obfuscation" | HMAC-SHA256+; AES-GCM/ChaCha20-Poly1305 for AEAD |
| Encryption at rest | ECB mode, static IV, DES/RC4, key==password | AES-256-GCM / ChaCha20-Poly1305, random IV per message, authenticated |
| Tokens/secrets/IDs | `Math.random()`, `random.random()`, timestamp-based, `uuid.v1()` | CSPRNG: `crypto.randomBytes`, `secrets`, `/dev/urandom`, `uuid.v4` (v5 for names) |
| TLS | `rejectUnauthorized: false`, `InsecureSkipVerify`, `NODE_TLS_REJECT_UNAUTHORIZED=0` in prod code | verification on + pinned CAs |

## 3 — Deep checks

- **Static vs per-message IVs**: `createCipheriv('aes-256-cbc', key, FIXED_IV)` or IV derived from deterministic data → HIGH (breaks semantic security; CBC+fixed IV leaks prefixes)
- **Hardcoded keys**: any literal key/PEM in source → CRITICAL (see `../secrets-detection/SKILL.md`); keys should come from env/secret manager, and rotate-by-commit means history keeps them
- **Key derivation**: password used directly as AES key instead of KDF (PBKDF2/HKDF/scrypt) → HIGH
- **Nonce reuse contexts**: counters resetting per restart, random nonces >2^32 messages (GCM) — flag as note, usually theoretical
- **Comparisons**: token/password hash compared with `==` instead of constant-time (`timingSafeEqual`, `hmac.compare_digest`) → LOW/MEDIUM (timing oracle)
- **Length at generation sites (per language)**: RSA < 2048, ECC < 224/256-bit curves, HMAC-SHA1 legacy — MEDIUM hygiene (RSA ≤ 1024 in new code = HIGH; any new DSA usage = flag for removal, deprecated family). Generation call sites: python `rsa.generate_private_key(key_size=…)` / `ec.generate_private_key(curve)`; java/kotlin `KeyPairGenerator.getInstance("RSA")` + `initialize(bits)`; go `rsa.GenerateKey(rand.Reader, bits)`; ruby `OpenSSL::PKey::RSA.new(bits)`. Community direction (semgrep registry 2026-12 commit #4181): RSA-3072 / P-384+ / no DSA / TLS 1.3 — flag-and-note, don't block; our floor stays NIST SP 800-57. Variable bit-sizes (`initialize(keyBits)`) need a manual size check — semgrep compares metavariables, greps cannot (judgment row). TLS versions: python `ssl.PROTOCOL_TLSv1*` legacy constants; java `SSLContext.getInstance("TLSv1.1"/"SSLv3")` are findings, generic `"TLS"/"Default"` = MEDIUM note (negotiated — inspect the floor); nginx `ssl_protocols` is config-hardening's row. Weak curves by name: SECP192R1/P-192, prime192v1, secp192k1, SECT163*. Registry lineage: bandit weak_cryptographic_key, find-sec-bugs RSA_KEY_SIZE/SSL_CONTEXT, gosec rsa.go
- **Custom crypto**: any hand-rolled cipher/XOR/"custom encoding" protecting real data → HIGH by default (rate as if broken)
- **Multihashing / structured hashing with ambiguous encoding**: hashing
  MULTIPLE fields by raw concatenation — `hashlib.sha256(user + "|" +
  role + expiry)`, `sha256(f"{a}:{b}")`, chained
  `createHash('sha256').update(a).update(b)` — has two failure modes:
  (1) AMBIGUOUS ENCODING: field values containing the separator (or empty
  fields) make distinct logical tuples hash identically — attacker-
  influenced fields then forge inputs to capability tokens, cache keys,
  dedup/commitment digests; (2) LENGTH-EXTENSION: secret-PREFIX
  concatenation with a Merkle–Damgård hash (MD/SHA-1/SHA-2) lets attackers
  append suffixes to the authenticated blob. Class writeup: ToB
  SequenceHash/SequenceMAC (2026-10, C2SP) — the constructions exist
  precisely because naive multihashing keeps biting. High when any input
  is attacker-influenced AND the digest commits/authenticates; Medium for
  internal non-adversarial use. Safe shape: unambiguous length-prefixed (or
  fixed-width) encoding + a domain/customization string — NIST TupleHash,
  ToB SequenceHash, or manual length-prefix; HMAC/SequenceMAC for keyed
  use; NEVER separator concatenation:
```bash
rg -n "hashlib\.(sha256|sha512|sha384|blake2b)\(\s*[^)\n]*\+" src/ app/ -g '*.py'
rg -n "hashlib\.(sha256|sha512)\(\s*f[\"']" src/ app/ -g '*.py'
rg -n "\.update\([^)]*\)\s*\.update\(" src/ app/ -g '*.js' -g '*.ts' -g '*.py'
```
- **MPC / threshold-crypto inside TEEs**: single-use secrets (nonces, pre-signatures) must be consumed with rollback protection — delete-after-use alone fails because the untrusted TEE host can roll back the filesystem, forcing nonce-share reuse → private-key-share disclosure (ToB, 2026-09-25). Safe shape: monotonic counter / freshness bound in trusted storage before use. Attestation verification must cover quote signature + certificate chain to the vendor root + measurements vs known-good values (reproducible builds / binary transparency) — a "valid" quote over incomplete measurements (runtime-fetched code, unmeasured configs, `LD_PRELOAD`-injectable libs) is false assurance. Constant-time discipline still applies inside the enclave — the host controls timing
- **Signature validity ≠ authorization scope — check what a signature can STANDING-authorize** (ToB "After Binance…", 2026-11-06): a correctly-signed artifact can grant persistent authority (EIP-7702 delegations "use this code when my account is called", session keys, recovery paths, Safe/ERC-4337 modules) that keeps acting WITHOUT further signatures. For any signing/approval surface in the repo, verify (1) the inventory of what each signing API can approve (transfers, delegations, arbitrary digests), (2) that authority-CHANGING requests are treated as admin-grade (rejected/rate-limited/alerted, not signed like ordinary payloads), (3) monitoring alarms on authority-scope changes — not only on asset moves/ownership. Same shape beyond wallets: webhook-signing secrets that approve standing webhooks, JWT act-as/delegation claims, CI OIDC trust with unrestricted `aud`. The Binance incident: valid signatures, no key leak, standing delegation drained deposits repeatedly
- **Post-quantum migration readiness / cryptographic agility** (ToB lattice-crypto Q&A, 2026-12-01, feed #184): inventory where the repo relies on classical public-key crypto (RSA/ECC) for data with a long confidentiality horizon — the PQC transition is direction-of-travel, NOT an action item (no practical attack on deployed ML-KEM/ML-DSA parameters; the Anthropic lattice result breaks nothing at deployed degrees, and non-lattice crypto — RSA/ECC/AES/SHA-2 — is unaffected). What the audit checks is AGILITY, not algorithms: algorithm/key-size/key-rotation must be swappable — no hardcoded algorithm or curve constants duplicated across call sites, versioned KEM suites, config-driven cipher selection — because the bigger risk is rushing rotation and making a mistake. Treat "quantum-safe" marketing claims with the same skepticism as custom crypto (§2). Judgment-level class, no grep: record an inventory table + agility assessment in prose

## 3.5 — Encoded/encrypted blob triage (decode what can be decoded; identify the rest)

```bash
python3 scripts/decode_blob.py "<blob>"        # layered decode tree
python3 scripts/decode_blob.py --scan <file>   # extract + decode candidate blobs
python3 scripts/decode_blob.py --selftest      # CI vectors
```

Decision tree for any suspicious blob found in code/config/logs:
1. **Encoding ≠ encryption.** base16/32/58/64/85, URL-encoding, unicode escapes, quoted-printable, gzip/zlib/bz2/lzma layers — recursively decoded by the tool. Decoded layers that reveal credentials feed the secrets-detection patterns (encoded secrets hidden from raw greps = the point).
2. **JWTs** — header+payload decode (never treat as "decrypted": signature verification is separate, §3).
3. **Wrapper formats** — Ansible Vault, OpenSSL/CryptoJS `Salted__`, PEM, age: the tool IDENTIFIES and prints the exact decrypt command (openssl -pbkdf2 / -md md5 legacy for CryptoJS). **Ciphertext + hardcoded key in the same repo = CRITICAL finding chain** (key: secrets-detection §1; blob: this section) — decrypt to confirm impact, note both file:line.
4. **One-way hashes** (bcrypt/argon2/MD5/SHA hex) — identified, never "decoded"; judge by §2 purpose rules. Claims of "decrypting" hashes are wordlist lookups.
5. **Classical ciphers** (Caesar/ROT-n, single-byte XOR) — brute-forced with chi-square scoring; only letter-rich, non-English input is eligible (short strings are statistically ambiguous — verify plausibility before reporting).
6. **Modern crypto without a key is not decodable — by anyone.** If no key exists in the repo, the finding is the encryption's PURPOSE and CONFIG (mode, IV, key source), not the plaintext.

## 4 — Reporting


Per finding: purpose ("password hashing"), current construction, why it fails (one sentence), the drop-in replacement with correct usage example (e.g. `crypto.createCipheriv('aes-256-gcm', key, crypto.randomBytes(12))`), and severity per the table. Note positives: libsodium/argon2/CSPRNG usage done right.
