# The four practice areas

The advisory says what to change. These four areas describe the engineering habits that decide
whether the change can be found, made safely, and made again. Every report states where the
repo stands on each. They are a second way to read the same inventory, not a second inventory:
the counts and ids come from `practice_areas` in `inventory.json`, and the scanner prints a
four-line summary under "Practice areas".

| Area | The question | Serves advisory action | In `practice_areas` |
|---|---|---|---|
| Inventory | Can we find every use of cryptography, and say what we could not see? | 1 | `inventory` |
| Vaults and libraries | Where do keys live, and who wrote the math? | 3, 4, 5 | `vaults_and_libraries` |
| Hybrid | Which channels already combine a classical and a post-quantum key exchange, and which could today? | 2 (and SSH, IPsec under 5) | `hybrid` |
| Crypto agility | When the algorithm changes again, is it a configuration change or a rewrite? | 4, 5, 6 | `agility` |

Findings in these areas carry a `practice` field (`custody`, `implementation`, `agility`). A key in
the wrong place is `fix-now`. The others have status `practice`: not a verdict on an algorithm
but a habit that weakens the system or slows the transition.

## Contents

1. Inventory
2. Vaults and libraries
3. Hybrid
4. Crypto agility (with the size table)
5. How these change the report, the plan, and implement mode

## 1. Inventory

The whole skill is this area, so the question here is completeness, not count. Report:

- How many findings still have status `unknown`, and which of them a person could resolve.
- What was not opened or not visible (env files, vendored trees, deployed certificates,
  provider-side TLS).
- Whether the inventory is repeatable: is the scan wired into CI, or was this a one-off?
  `pqc-scan --gate` in CI is the cheapest way to keep it true: it fails only on fix-now
  findings that are new since the base branch, so it fits a repo that still has P1 debt.

An inventory that covers the repo and names its blind spots is "partly". Do not call it done.

## 2. Vaults and libraries

Two separate questions. Keep them separate in the report.

### Where keys live

The scanner gives you:

- `keys_in_repo`: private keys found by PEM header, private keys base64-encoded inside
  manifests, WireGuard keys in a committed tunnel config, and symmetric or signing secrets
  written as literals in code. All are `fix-now` at P1 in product code, whatever the
  algorithm: the key is known to everyone with read access. The scanner holds these values in
  memory only to check that nothing it or you wrote to the output directory repeats one (exit
  4 when a file does).
- `keys_in_managed_service`: key specs declared for a KMS in infrastructure code.
- `managed_custody_seen`: files that reference a KMS, an HSM or PKCS#11, a TPM or secure
  element, HashiCorp Vault, a secret manager, or a Kubernetes Secret.
- `key_files_referenced`: paths such as `/certs/edge.key` that code or config loads a key
  from, with whether that file is committed.

How to judge:

- **Tie every signing and TLS key in the inventory to a custody answer**: in the repo, a file
  on the host, a secret manager, a KMS, an HSM, or unknown. A reference to a KMS somewhere in
  the repo is evidence of the habit, not proof that a given key is held there.
- **A key loaded from a path that is not in the repo is a question, not a pass.** Who writes
  that file: a secret mount, a vault agent, an image build (`COPY *.key`), a person with scp?
  Read the Dockerfiles, compose volumes, and Kubernetes mounts before asking.
- **Removing a committed key is not the fix.** It stays in history and in every clone. The fix
  is rotation (tier C) plus a new home for the replacement.
- **Why this matters for the transition specifically.** Migrating means generating a new key
  for nearly every identity. A team whose keys sit in a KMS or HSM changes a key spec and a
  policy; a team whose keys are files repeats a manual ceremony per key and will do it again
  for the next algorithm. The KMS or HSM must also offer the new key type: which services and
  firmware versions support ML-DSA or ML-KEM keys moved through 2025 and 2026, so check the
  provider's documentation for the exact service and put it in the vendor questions.
- **Scope.** This area is about cryptographic keys. Passwords, API tokens, and connection
  strings are a secret scanner's job (gitleaks, trufflehog, or the platform's own). Say that in
  the report in one line and do not open `.env` files to look.

### Who wrote the math

`handrolled_candidates` are low-confidence hits: a function named like a cipher or primitive,
a constant table that belongs to AES, SHA, or MD5, or raw modular exponentiation next to
encryption or signing code. Read each one.

- A wrapper that calls a maintained library is fine. Dismiss it with the line that shows the
  call.
- An implementation of the algorithm is a finding even when it is correct: nobody reviews it,
  it has no side-channel hardening, and it has no path to post-quantum algorithms.
- Constructions count as much as primitives: a homemade combiner for two key exchanges, a
  homemade key derivation, XOR "encryption", an unauthenticated mode wrapped in custom framing.
- A reference implementation copied into the tree (including post-quantum reference code) is
  unmaintained code with a license header. Experimental post-quantum libraries often say in
  their own README that they are not for production; quote the README when one does.
- Also read `crypto_libraries` against `components.csv`: a maintained library that is years
  behind is the same problem in slow motion.

Replacing homemade encryption usually means data already stored under it must be decrypted
and re-protected. That is its own work item, never a side effect of the code change.

## 3. Hybrid

A hybrid key exchange runs a classical algorithm and a post-quantum one together, so the
session stays safe if either holds. It answers harvest-now-decrypt-later today without
betting everything on a new algorithm or a new implementation. In TLS 1.3 the groups are
X25519MLKEM768, SecP256r1MLKEM768, and SecP384r1MLKEM1024 (RFC 10024); in SSH,
`mlkem768x25519-sha256` and the older `sntrup761x25519-sha512`.

`hybrid.endpoints` has one row per file that configures a channel, with a state:

| State | Meaning | What to do with it |
|---|---|---|
| `pq-hybrid` | A hybrid group is configured | Credit it. Check it is first in preference and that the classical fallback is intended |
| `pq-only` | A post-quantum group with no classical partner | Fine under `nss` when it is ML-KEM-1024. Under `general`, ask whether every client can do it |
| `classical-only` | Groups are set and none is post-quantum | The work is here |
| `classical-with-psk` | WireGuard with a pre-shared key | The documented mitigation; note the PSK needs its own custody and rotation |
| `not-configured` | TLS is used and no group is set in this file | The runtime, provider policy, or library default decides. Resolve it from the version (where-to-look.md): a default can already be hybrid |

For each row, give one verdict in the report: **on**, **can turn on now** (the stack in the
row's `stack` field, or the one you find, meets the capability floor; say which config
line changes), **needs an upgrade first** (name the component and the floor), **not ours to
change** (provider, vendor, counterparty), or **unknown** with the question that settles it.

Things to keep straight:

- **Both ends.** A server offering a hybrid group helps only when clients offer it too, and
  the repo is the client on its outbound calls. Check HTTP clients, SDKs, and service-to-service
  links, not only listeners.
- **Hybrid is for key exchange.** Do not carry the idea over to signatures or certificates by
  analogy: composite and dual-signature schemes were not settled standards when this was
  written. Verify before recommending one, and never invent one.
- **Profile.** Under `general`, hybrid everywhere the stack allows is the target for now.
  Under `nss`, a hybrid is progress but not the end state: the CNSA 2.0 parameter set is
  ML-KEM-1024, and the advisory mentions hybrid only as "if needing a hybrid key exchange".
  Say which profile the verdicts assume.
- **Compatibility.** A hybrid ClientHello no longer fits one packet. Keep a classical fallback
  and watch handshake failures after the change (remediation.md section 13).

## 4. Crypto agility

Agility means the algorithm is a setting and the data says which algorithm made it. Then the
next change, a bigger parameter set or a different KEM if ML-KEM is ever weakened, is a
configuration change with a test, not another multi-year project. The scanner reports four
things under `agility`; the rest is reading.

**`algorithm_spread`: tight coupling.** Each row is one quantum-vulnerable algorithm and the
number of code files that name it. Open the top rows. Does application logic call the
primitive directly at each site, or go through one module? Is the algorithm read from
configuration, or a literal at the call site? Report the count of call sites and whether a
single home exists. The fix is remediation.md section 11: one module, one allow list.

**`fixed_size_fields`: sizes frozen for today's keys.** Columns, ORM fields, buffers,
constants, and length checks named for a signature, public key, ciphertext, certificate,
token, or fingerprint. The note on each says what fits. The scanner sees names and types; you
look for the places it cannot:

- API contracts: OpenAPI `maxLength`, JSON Schema, validators that assert an exact length.
- Transport limits: JWTs in cookies (about 4 KB each), HTTP header buffers, URL length,
  message-queue and gRPC size caps.
- Physical and radio formats: QR codes and barcodes carrying a signature, NFC, BLE, LoRa,
  UDP and DTLS payloads bound by MTU.
- Serialized formats with fixed arrays, and test fixtures that pin exact bytes.

**Records without an algorithm identifier.** A stored signature, wrapped key, or token needs
to say which algorithm and key produced it (an `alg` field, a key id that implies one, a
format version). Without it old and new records cannot coexist and the migration becomes a
flag day. The scanner cannot see this: read the envelope or table that holds each
fixed-size field.

**`pins_and_embedded_anchors` and `boot_trust`: hardwired trust.** Certificate and
public-key pins in clients, certificates compiled into source, custom verification hooks, and
boot or firmware signature types. For each, answer: what exactly is pinned (a leaf key, an
intermediate, a root), how long until every holder of the pin can be updated, and is there a
backup pin or second key slot? For devices: is the verification key in ROM, one-time
programmable memory, or a secure element, what is the field life, and can the bootloader
itself be replaced? A device that cannot change its root key goes in the mitigation register
with its retirement horizon, not in a work item nobody can do.

### Sizes that agility has to absorb

Bytes, in the usual encodings. Base64 adds a third; hex doubles.

| Algorithm | Public key | Signature, ciphertext, or key share |
|---|---|---|
| X25519 | 32 | 32 |
| ECDH or ECDSA P-256 | 65 (raw point) | signature 64 raw, up to 72 in DER |
| ECDH or ECDSA P-384 | 97 (raw point) | signature 96 raw, up to 104 in DER |
| Ed25519 | 32 | 64 |
| RSA-2048, 3072, 4096 | 256, 384, 512 (modulus) | 256, 384, 512 |
| ML-KEM-768 | 1,184 | 1,088 |
| ML-KEM-1024 | 1,568 | 1,568 |
| X25519MLKEM768 in TLS | client share 1,216 | server share 1,120 |
| ML-DSA-44 | 1,312 | 2,420 |
| ML-DSA-65 | 1,952 | 3,309 |
| ML-DSA-87 | 2,592 | 4,627 |
| SLH-DSA | 32 to 64 | 7,856 to 49,856 |
| HQC (three levels) | about 2.2 KB, 4.5 KB, 7.2 KB | 4,433; 8,978; 14,421 |
| FrodoKEM (three levels) | 9,616; 15,632; 21,520 | 9,752; 15,792; 21,696 |

ML-KEM, ML-DSA, and SLH-DSA figures are from FIPS 203, 204, and 205. HQC was selected by NIST
in March 2025 as a second KEM built on different mathematics; its figures come from the
submission and moved by a few bytes between revisions, so check the current specification
before designing to an exact number [VERIFY]. FrodoKEM is not a NIST selection; it is
conservative, recommended by some European agencies, and its figures are from the public
specification [VERIFY]. The point for design is the order of magnitude: the fallbacks for
ML-KEM are several times to more than ten times larger, so size fields for tens of kilobytes
or leave them unbounded, and never for today's number.

### What good looks like, and what to avoid

- One module or config key holds key type, size, signature algorithm, protocol floor, and
  group list. Everything else reads it.
- Stored and transmitted cryptographic values carry an algorithm identifier and a version.
- Fields are unbounded or generous, and no test pins an exact length.
- Clients carry a pin set with a backup, and the next pin ships before the server changes.
- Agility is an allow list, not "accept anything": a verifier that takes whatever algorithm
  the message names is a downgrade waiting to happen.
- Do not build a pluggable cryptography framework or a private negotiation protocol to get
  there. A constants module and a version field are enough.

### Priority

Agility findings start at P3: they expose nothing today. Raise one to P2 in triage when it
blocks a P1 or P2 fix (the signature column that must widen before a long-lived signer can
change) or when it gets harder to reach with time (a boot key, a pin in a slow-moving mobile
fleet). Confirmed hand-rolled cryptography that protects real data is P1; the scanner starts
it at P2 because it has not read the code.

## 5. How these change the report, the plan, and implement mode

- **Report.** A "Practice areas" table with one row per area: where the repo stands, the
  evidence (ids and `path:line`), and the first step. Then the hybrid coverage table. Keep
  it to what the evidence supports; an area with nothing found says so in one line and says
  what was not visible.
- **Plan.** Keys in the repo are Phase 0 items, with the rotation as a tier C ask. Agility
  work is a prerequisite, so it sits in the same phase as the change it unblocks and that
  change depends on it: widen the field, add the algorithm identifier, and ship the next pin
  before any signer or server changes algorithm. Devices that cannot change go to the
  mitigation register.
- **Implement.** Tiers are in remediation.md section 2. In short: giving an algorithm one home
  with no behavior change, adding a version field to new records, and raising a validator's
  maximum are tier A. Schema migrations, replacing homemade cryptography where stored data
  depends on it, and switching a hardcoded secret to a lookup the deployment must supply are
  tier B. Rotating anything, moving keys into a KMS or HSM, and anything in a device are
  tier C.
