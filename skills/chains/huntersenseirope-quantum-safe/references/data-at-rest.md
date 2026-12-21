# Data at rest, envelope encryption and KMS

## Contents
- What's actually vulnerable
- Target design
- KMS notes
- Re-encryption job (for the user to run)
- Backups, exports, logs

## What's actually vulnerable

Data encrypted with **AES** is not the problem. The problem is how the **AES key** is protected:

| Key protection | Quantum status |
|---|---|
| Symmetric KMS key (AWS KMS `SYMMETRIC_DEFAULT`, GCP `GOOGLE_SYMMETRIC_ENCRYPTION`, Azure Key Vault AES/`oct-HSM`), HSM AES key wrap | Safe. Keep it. |
| Key derived from a password with argon2id/scrypt/PBKDF2 | Safe (password strength is the limit) |
| Wrapped with RSA-OAEP / RSA-PKCS1 (in code or KMS asymmetric `RSA_*` encrypt) | **Vulnerable** |
| Derived via ECDH / X25519 / ECIES / libsodium `crypto_box` / sealed boxes / PGP | **Vulnerable** |
| AES-128 data key | Fine today; move to AES-256 for new writes and long-lived data |
| Key in env var / config in plaintext | Not a quantum issue, but report it (don't print it) |

So: if an app already uses symmetric KMS envelope encryption, at-rest data may need **no change** beyond AES-256 for new keys. Say so rather than inventing work.

## Target design

```
DEK  = randomBytes(32)                                    # AES-256 data key, one per record/file/tenant
blob = qs1 | alg=aes256gcm | key_id | nonce | AES-256-GCM(DEK, plaintext, aad=header||record_id)
wrapped_DEK =
   symmetric KMS Encrypt(DEK)                             # preferred when a KMS is available
   or hybrid KEM seal(DEK, recipient_pk)  (mlkem768x25519) # when the recipient holds a private key
```

- Bind the record identity (table, row ID, field) into AAD so ciphertexts can't be moved between records.
- Store `alg`, `key_id` and `version` with each record (column or header).
- Readers support old and new formats; writers use the new one.

## KMS notes (check current provider docs; this moves fast)

- **AWS KMS:** symmetric keys are fine. ML-DSA signing keys (`ML_DSA_44/65/87`) are available for signing. Asymmetric `RSA_*` keys used with `Encrypt`/`Decrypt` are quantum-vulnerable; replace with symmetric envelope encryption. KMS, ACM and Secrets Manager API endpoints support hybrid ML-KEM TLS; recent AWS SDKs (AWS-LC/s2n based, e.g. Java v2 with the CRT client, Rust, Go) can negotiate it, so upgrade SDKs.
- **Google Cloud KMS:** symmetric keys are fine; check the current docs for PQ signing (ML-DSA, SLH-DSA) and ML-KEM key availability and launch stage before relying on them.
- **Azure Key Vault / Managed HSM:** symmetric keys are fine; check current docs for PQ key types.
- **HashiCorp Vault Transit:** `aes256-gcm96` / `chacha20-poly1305` keys are fine; RSA/ECDSA transit keys are vulnerable. Check the installed version for PQ key types.
- In-repo IaC (Terraform `aws_kms_key` `customer_master_key_spec`/`key_spec`, `key_usage`): you may change it only if the user asked you to modify infrastructure; otherwise document the change in the report. Creating a new key is safe to propose; **never schedule deletion of an existing key**.

## Re-encryption job (for the user to run)

Don't run data migrations yourself. Write the job, test it, and document how to run it:

- **Idempotent and resumable:** select records whose `alg`/`version` is old, process in batches, commit per batch, record a checkpoint.
- **Decrypt-with-old → encrypt-with-new → verify-read → write**, inside a transaction or with optimistic locking so concurrent app writes aren't lost.
- **Dry-run mode** that counts and samples without writing.
- **Rate limited**, observable (progress logs, error counts), and safe to stop at any time.
- **No plaintext in logs.**
- Old keys are disabled (not deleted) only after the job reports zero old records and backups that use them have aged out. Document key retirement as a separate, later step.

## Backups, exports, logs

- Backups encrypted with RSA/PGP public keys are recorded-today, decrypted-later targets. List them in the report with the steps to move backup encryption to symmetric KMS keys or a PQ/hybrid tool.
- Data exports to partners: who encrypts, with what? Usually outside the repo; document.
- Search logs/analytics for sensitive data before worrying about their encryption algorithm.


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
