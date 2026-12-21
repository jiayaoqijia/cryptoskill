# The crypto module: one place, algorithm IDs, swap by config

## Contents
- Why
- Module shape
- Algorithm IDs and wire format
- Config and allow-lists
- Migrating callers safely
- Hybrid KEM without a library hybrid
- Anti-patterns

## Why

The PQ migration won't be the last one. Draft formats (composite signatures, HPKE PQ suites) will change, and a parameter set may need to be raised. If every call site picks its own algorithm, every future change is a code hunt. If every stored blob says what algorithm produced it, you can change the writer by config and keep reading old data forever.

## Module shape

One module (`crypto/`, `app/security/crypto.py`, `src/lib/crypto/`, `Crypto` namespace) that:

- is the **only** place importing primitives (`crypto`, `cryptography`, `javax.crypto`, `System.Security.Cryptography`, `golang.org/x/crypto`, `jose`, etc.). Lint rule or a test that greps for direct imports elsewhere is a cheap guard.
- exposes **intent-level** functions; callers never pass algorithm names:

| Function | Purpose |
|---|---|
| `seal(plaintext, aad, recipient)` / `open(blob, aad, keyring)` | encrypt to a recipient public key (hybrid KEM + AEAD) |
| `encrypt(plaintext, aad, keyId)` / `decrypt(blob, aad, keyring)` | symmetric data encryption under a managed key |
| `wrapKey(dek, kek)` / `unwrapKey(blob, keyring)` | envelope encryption |
| `sign(message, purpose)` / `verify(message, sig, purpose, trustedKeys)` | signatures, with a per-purpose context string |
| `hash(data)`, `mac(key, data)`, `randomBytes(n)`, `hashPassword` / `verifyPassword` | the rest |

- returns **self-describing** outputs (see wire format), and takes keys by **key ID** from a keyring, not raw bytes passed around the app.
- delegates everything to vetted libraries. The module is glue and policy, never an implementation.

## Algorithm IDs and wire format

Every ciphertext, wrapped key, signature and stored public key carries:

1. a **format version** (so the envelope layout itself can change), and
2. an **algorithm ID** from a registry you own, and
3. a **key ID** (which key, so rotation works).

Use stable, explicit, lowercase IDs. Suggested registry:

| ID | Meaning |
|---|---|
| `aes256gcm` | AES-256-GCM, 96-bit random nonce, 128-bit tag |
| `chacha20poly1305` | ChaCha20-Poly1305 (IETF) |
| `mlkem768x25519` | Hybrid KEM ML-KEM-768 + X25519 (state which construction: `xwing`, `hpke-<suite>`, or `app-combiner-v1`) |
| `mlkem1024p384` | Hybrid KEM ML-KEM-1024 + P-384 |
| `rsaoaep256` | RSA-OAEP-SHA-256 (legacy, read-only) |
| `mldsa65`, `mldsa87` | ML-DSA |
| `slhdsa-sha2-128s` | SLH-DSA |
| `ed25519`, `es256`, `rs256` | classical (legacy, verify-only after migration) |
| `mldsa65+ed25519` | dual signature, both must verify |

Binary layout example (all integers big-endian):

```
magic(2) "QS" | version(1) | alg_id_len(1) | alg_id | key_id_len(1) | key_id | params... | ciphertext
```

Text layout example (fits DB text columns, headers, JSON):

```
qs1.mlkem768x25519+aes256gcm.k2024-11.<b64url(kem_ct)>.<b64url(nonce)>.<b64url(ct||tag)>
```

Rules:
- **Authenticate the header.** Pass the version, algorithm ID and key ID as AEAD associated data so they can't be swapped.
- **Never guess the algorithm** from length, field name or context. Unknown → fail closed with a clear error.
- **Legacy data without a header** gets an implicit ID by explicit rule in one place (e.g. "column `secret_v1` is always `rsaoaep256`"), not scattered heuristics.
- Signatures: sign over `context || version || alg_id || key_id || message` (or use the ML-DSA context parameter for the purpose string), so a signature can't be replayed under another algorithm or purpose.

## Config and allow-lists

```yaml
crypto:
  write:
    seal: mlkem768x25519+aes256gcm
    sign: mldsa65
    encrypt: aes256gcm
  read_allow:            # what we still accept
    seal: [mlkem768x25519+aes256gcm, rsaoaep256+aes256gcm]
    sign: [mldsa65, mldsa65+ed25519, ed25519]
  min_rsa_bits: 3072     # for anything legacy still accepted
```

- The write algorithm is a single value; read is an allow-list. Removing a legacy algorithm from `read_allow` is a separate, later, deliberate change after data is migrated.
- Ship new algorithms in `read_allow` **before** turning them on in `write` across a fleet (deploy readers first, then writers), so a rolling deploy never produces data an old instance can't read.
- Defaults live in code; config can only choose among implemented, allowed IDs.

## Migrating callers safely

1. Write characterization tests for current behavior (round trips and decrypting a fixture made by the current code).
2. Move call sites behind the module with **the same algorithms** as today. Tests must pass unchanged.
3. Add the new algorithm IDs to readers; tests prove both old fixtures and new outputs work.
4. Switch the writer by config. Tests prove new writes use the new ID.
5. Leave re-encryption/re-signing of old data to a separate job (`data-at-rest.md`).

## Hybrid KEM without a library hybrid

Prefer, in order: a library hybrid KEM (HPKE with an ML-KEM hybrid suite, X-Wing, `MLKEM768-X25519` in Node WebCrypto, Go `crypto/hpke`, BoringSSL/AWS-LC hybrid APIs) → pure ML-KEM-768 from a vetted library if a policy allows → the construction below.

If you must combine ML-KEM and X25519 yourself, do only this, using library primitives, and **mark it for human crypto review** in code (`// SECURITY-REVIEW(pqc): hybrid KEM combiner`) and in the report:

```
(ss_pq, ct_pq)  = MLKEM768.Encapsulate(pk_pq)                 # library
(eph_sk, eph_pk) = X25519.GenerateKey()                         # library
ss_ec           = X25519(eph_sk, pk_ec)                         # library; reject all-zero output
ss = HKDF-SHA-384(                                              # library
       ikm  = ss_pq || ss_ec,
       salt = "",
       info = "myapp/hybrid-kem/mlkem768x25519/v1" || ct_pq || eph_pk || pk_pq || pk_ec,
       len  = 32)
send ct_pq || eph_pk
```

- Bind both ciphertexts and both public keys into the KDF (the X-Wing combiner shape; including the ML-KEM values too costs nothing and avoids relying on subtle ML-KEM properties).
- Fixed-length inputs per algorithm ID make concatenation unambiguous; if any input is variable-length, length-prefix it.
- Use the result only as a key for an AEAD (AES-256-GCM) or as HKDF input for further keys. Never use it directly as a nonce or IV.
- Add tests: round trip, tampered `ct_pq` fails, tampered `eph_pk` fails, wrong recipient fails.

## Anti-patterns

- Implementing any primitive, padding, KDF or constant-time compare yourself.
- `if (sig.length > 1000) useMLDSA()`: algorithm inference by size.
- Global "crypto mode" flags that switch reading and writing together.
- Reusing one key across algorithms or purposes (same seed for ML-DSA and Ed25519, same key for encryption and MAC).
- Deterministic nonces with AES-GCM except via a proven counter scheme; random 96-bit nonces are fine up to ~2^32 messages per key, then rotate keys or use XChaCha20-Poly1305 / AES-GCM-SIV.
- Catching decryption/verification errors and continuing ("best effort").


---

📡 free trading signals — daily picks → [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
