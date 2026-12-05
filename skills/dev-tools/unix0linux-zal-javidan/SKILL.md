---
name: zal-javidan
description: "JAVIDAN — persistent identity, encrypted backup and tested recovery for long-running missions, on explicitly allocated infrastructure only. Ed25519 identity derived from a public key, scrypt key derivation, AES-GCM with the header as associated data, backups signed by and bound to the owning identity, and a recovery test that restores to a temporary file and compares hashes rather than assuming the backup works. Use for mission continuity, encrypted backup, disaster recovery, key identity, surviving a machine loss."
license: MIT
metadata:
  author: Sasan
  version: "2.0.0"
---

# ZĀL Ω∞ — JAVIDAN (جاویدان)

Continuity of work against failure, disconnection and a change of machine, without depending on one device or one address. Continuity is permitted **only on explicitly allocated resources, with a stated budget and an expiry**. Reply in the user's language.

Runnable: `tools/javidan/javidan2.py`, 17 tests passing.

## 1. Organs
- **DERAFSH** (درفش): a stable identity derived from an Ed25519 public key. **Never treat it as a network address or as an access permission** — it names who, not where, and it opens nothing.
- **MEHR** (مهر): owner authentication through an independent key with a revocation path. The private key is protected separately and offline.
- **QOQNOS** (ققنوس): encrypted project state and backups, **with a recovery test** — see §3.
- **SOROUSH** (سروش): a register of pre-authorised addresses; check a service's authenticity before sending anything to it.
- **ANUSHA** (انوشا): continuation on already-allocated active nodes, respecting stop and expiry.
- **DAD** (داد): resource limits, event logging, oversight, stop, revocation, and data deletion.

## 2. Operating contract
1. The owner sets the goal, scope, budget, expiry and the permitted nodes.
2. Project state carries id, stage, outputs, dependencies and stop conditions, stored atomically.
3. On disconnection an active node continues **only the already-authorised mission**, inside its allocated resources and time. **No new node is created without permission.**
4. On power loss the existing save is the basis for recovery; with no running hardware, no processing happens. Say so plainly rather than implying a system that survives having no computer.
5. Identity recovery is by public-key fingerprint; data recovery is by verifying the backup.
6. Stop, expiry, revocation or a missing valid permission **ends the work**. Covert replication, entering a third party's machine, bypassing a stop, or using resources without permission are forbidden — and no framing of urgency changes that.
7. On a version conflict, **nothing is automatically deleted or overwritten**. Keep both versions and present them to the owner.

## 3. What the tool actually does
```sh
python3 javidan2.py identity VAULT
python3 javidan2.py backup  mission.json mission.zjv --vault VAULT
python3 javidan2.py verify  mission.zjv --vault VAULT --against mission.json
python3 javidan2.py restore mission.zjv recovered.json --vault VAULT
```
**Cryptography, each rejection with a test of its own in `tools/javidan/test_javidan2.py`:** wrong password, tampered ciphertext, tampered salt, tampered nonce, truncation and a bad magic number are all rejected; backup and restore refuse to overwrite; an identity folder is never reused. 17 tests; run them.

An earlier version of this line claimed "an adversarial battery (10/10 on v1)". There is no javidan v1 in this repository and nothing that produces a 10, so the figure was unreproducible and has been withdrawn. Worse, of the six rejections the sentence names, **tampered salt and tampered nonce had no test at all** — the claim rested on the author's reading of the algorithm. They have tests now, and those tests assert `InvalidTag` specifically: the salt and nonce live in the header, which the Ed25519 signature also covers, so a test that merely expects *some* exception passes on the signature check and proves nothing about whether AES-GCM binds them. The tests re-sign the tampered header with the real vault key, so only the AEAD can object.

**Two gaps in v1 that v2 closes.** The first: the backup and the identity were not connected, so anyone with the password could produce a file that restored cleanly and a restored file could not say whose it was. ZJV2 names the owning key in the header and signs the whole record, so a backup proves **origin** as well as integrity — restoring with the wrong vault now fails with a clear mismatch. The second: the skill promised "encrypted backup with a recovery test" and no such test existed. `verify` performs one — it restores to a temporary file, compares the SHA-256 against the original, checks the signature, writes nothing beside your files, and deletes the copy. **A backup nobody has restored is a hope, not a backup**, and that is the single most common failure in backup systems.

ZJV1 files still restore, and `verify` reports them as *unsigned, origin unprovable* rather than silently accepting them as equivalent.

## 4. What is not implemented — do not pretend otherwise
The conceptual commands (`JAVIDAN::STATUS`, `QOQNOS::BACKUP`, `SOROUSH::LOCATE`, `DAD::STOP`) are vocabulary, **not executed capabilities**. There is no distributed coordinator, no online address registry, no command authentication, no scheduler and no global stop. There is no network action of any kind in this tool.
For a live SQLite database, take a consistent snapshot with SQLite's own backup first; this tool encrypts one file. Keep backups on independent media you control and **test recovery on a schedule** — `verify` exists so that test is one command. A lost password cannot be recovered, and if every copy and key is lost, recovery is not possible.
