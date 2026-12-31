# OpenMausBot Briefing — Alfred (`pqc-crypto-transition`)

## 1. Install Skill on Alfred (OpenMausBot UI)

1. Open **Alfred** in OpenMausBot.
2. Click Alfred's avatar at the top of the chat -> **Gear (Settings)** -> **Skills**.
3. Paste `https://github.com/tullman17-coder/pqc-crypto-transition` and click **Add**.
4. Switch the skill on, review it, and press **Enable reviewed skill**.
   - *(Optional)* Click the people icon next to `pqc-crypto-transition` and choose **Use on all bots** so every bot in OpenMausBot gets it.

> **Companion files note:** OpenMausBot imports skills switched off for review and strips executable bits—invoke the CLI via `python3 scripts/pqc_agent.py ...`.

---

## 2. Paste-Ready Kickoff Prompt for Alfred

Send this message directly to **Alfred** after enabling the skill (or tell him to clone the repo if running on a Boat cloud Linux desktop or local VM):

```text
Alfred — please use the pqc-crypto-transition skill (or clone https://github.com/tullman17-coder/pqc-crypto-transition if you are running on a Linux VM/cloud computer without the skill folder attached) to check your system against the December 30, 2026 USG Follow-Up Joint Statement on Post-Quantum Cryptography, NIST SP 800-131A Rev. 3 (csrc.nist.gov/projects/crypto-transitions), and NSA CSA PP-26-4956:

1. Sync the live NIST machine-readable catalog:
   python3 scripts/pqc_agent.py --sync-nist
2. Run a read-only full-stack audit & generate CBOM + POA&M (do NOT mutate anything yet):
   python3 scripts/pqc_agent.py --check --profile commercial --json-out cbom.json --poam-out poam.md
   (Add --scan-dir <path> for any active project repos.)
3. Show me:
   - Summary counts (CRITICAL / HIGH / MEDIUM / INFO / OK)
   - Every CRITICAL finding (DSA, FIPS 186 / IKEv2 Groups 22–24 / X9.42 DH, pairing-based ECC, TLS < 1.2, SSH moduli < 2048)
   - Every HIGH finding (OpenSSL < 3.5, standalone P-256 / Ed25519 / X25519, hardcoded curves/KEX overrides, WireGuard missing PSK)
   - Heterogeneous runtime status (system OpenSSL, OpenSSH, Python SSL, Node.js, Go, Java, Rust, curl)
   - The ordered plan from: python3 scripts/pqc_agent.py --plan --profile commercial
4. Wait for my approval before running:
   python3 scripts/pqc_agent.py --apply --profile commercial
   (Use --allow-legacy-ssh-fallback if you still connect to unupgraded legacy Git remotes, and use --apply-packages only if I explicitly approve OS package upgrades.)
```

---

## 3. Rollback Anytime

```bash
python3 scripts/pqc_agent.py --list-backups
python3 scripts/pqc_agent.py --rollback latest
```
