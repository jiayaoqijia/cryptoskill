<p align="center"><img src="assets/logo.svg" width="128" alt="harden logo: a shield with a beard"></p>

<h1 align="center">harden</h1>

<p align="center"><b>Post-quantum readiness for any repo.</b></p>

<p align="center">
<img alt="license MIT" src="https://img.shields.io/badge/license-MIT-CE1141">
<img alt="CBOM CycloneDX 1.6" src="https://img.shields.io/badge/CBOM-CycloneDX%201.6-CE1141">
<img alt="zero install" src="https://img.shields.io/badge/install-zero%20deps-0E0E10">
<img alt="Agent Skills" src="https://img.shields.io/badge/Agent%20Skills-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor-A7A9AC">
</p>

<p align="center">An agent skill that finds the cryptography in your repo, tells you honestly how much of it quantum computers break, and applies the smallest safe fix for each site.<br>Works with Claude Code, OpenAI Codex, Cursor, and any agent that supports the <a href="https://agentskills.io">Agent Skills</a> format.</p>

---

```bash
npx skills add ashayas/harden
```

Then tell your agent: **"Use harden to scan this repo."** To apply: **"Use harden to apply the safe fixes on a new branch."**

The scan is read-only. Apply is dry-run by default, runs only on a new branch, and never commits or pushes.


Point your agent at a repo and ask *"is this quantum-ready?"* The skill then:

1. **Inventories** every crypto use and writes a **CycloneDX 1.6 CBOM** (Cryptographic Bill of Materials).
2. **Lists the gaps**, sorted into *fix now*, *needs your sign-off*, *blocked by the ecosystem*, and *classical weaknesses*.
3. **Applies fixes per site**. It picks the algorithm that closes that specific gap at the least cost, rather than doing one blanket swap.

It's read-only until you ask it to apply, and even then it works only on a new branch. It never commits, pushes or prints secrets.

## What it finds in practice

The honest answer for most repos is: **not much to change in code**. In current runtimes, hybrid post-quantum TLS
(X25519MLKEM768) is already on by default: OpenSSL 3.5+, Go 1.24+, rustls 0.23.27+, Node 22.20+/24.5+, JDK 27, OpenSSH 10+, Cloudflare.
The usual fix is to **delete a classical-only curve pin** or **upgrade a runtime**. Signatures and certificates mostly
*can't* migrate yet because the verifiers on the other end (browsers, JWT libraries, git hosts) don't support PQ.
So the CBOM and the gap list are the main product, and the fixes are what's left once you know where you stand.

The premise that PQ adds latency doesn't hold for key exchange: ML-KEM-768 is as fast as X25519 or faster.
The real cost is bytes (+1.1 KB each way per handshake). ML-DSA signatures are the expensive part: 2.4–4.6 KB, and 7–15× Ed25519's signing CPU.

## Sample output

From the bundled multi-language fixture (`examples/fixture/gaps.md`):

> **Verdict:** 23 crypto usage sites, 15 quantum-vulnerable. 4 can be fixed automatically now, 6 need sign-off, 5 are blocked by the ecosystem (report only). 5 classical weaknesses, 0 secrets in the repo.

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `7fcbfb32` | `deploy/nginx.conf:7` | nginx pins classical-only groups: `ssl_ecdh_curve prime256v1:secp384r1;` | X25519MLKEM768 first, X25519 fallback | +1.1 KB each way; CPU ≈ X25519 |
| `7fe2387f` | `go/server.go:17` | `CurvePreferences: []tls.CurveID{tls.CurveP256, tls.X25519}` | add `tls.X25519MLKEM768` | same |
| `ec41fc7c` | `go/server.go:26` | `rsa.EncryptOAEP`: harvest-now-decrypt-later exposure | hybrid X25519 + ML-KEM-768 → AES-256-GCM (needs sign-off) | +1.1 KB per message |
| `bb7a140e` | `node/server.js:14` | JWT `RS256` | keep for now; ML-DSA-44 (RFC 9964) when libraries ship it (report only) | 64 B → 2,420 B |
| `9ebb47b0` | `py/app.py:12` | MD5 password hashing | Argon2id with rehash-on-login (classical) | none |

A CBOM entry (CycloneDX 1.6, validated against the official schema):

```json
{
  "type": "cryptographic-asset",
  "bom-ref": "crypto/pke/rsa",
  "name": "RSA",
  "cryptoProperties": { "assetType": "algorithm",
    "algorithmProperties": { "primitive": "pke", "nistQuantumSecurityLevel": 0 } },
  "evidence": { "occurrences": [ { "location": "go/server.go", "line": 26, "symbol": "rsa.EncryptOAEP" } ] },
  "properties": [ { "name": "pqe:action", "value": "approval" },
                  { "name": "pqe:recommendation", "value": "Hybrid KEM: X25519 + ML-KEM-768 -> HKDF -> AES-256-GCM ..." } ]
}
```

A real-world scan of a Rust LAN pair-programming app (rustls, a self-signed cert, WebRTC) is in `examples/triple/`.
It found nothing to auto-fix, one important item for sign-off (`axum-server` built with the *ring* provider, so no hybrid key exchange is possible),
and WebRTC/DTLS as report-only.

## Install options

| Route | Command |
|---|---|
| Any agent (Claude Code, Codex, Cursor, OpenCode, …) | `npx skills add ashayas/harden` (add `-g` for all projects, `-a claude-code` to pick one agent) |
| Claude Code plugin | `/plugin install harden --marketplace ashayas/harden` |
| Manual | `git clone https://github.com/ashayas/harden ~/.agents/skills/harden` (Codex, Cursor); for Claude Code also `ln -s ~/.agents/skills/harden ~/.claude/skills/harden` |

Requirements: Python 3.8+ and git. No packages to install. The skill finds its scripts relative to its own folder, so any install location works.

## Without an agent

Run the scripts directly from wherever the skill is installed (`H` below):

```bash
H=~/.agents/skills/harden          # or .agents/skills/harden in a project, or your clone
python3 -I $H/scripts/pqscan.py /path/to/repo --out /tmp/pqe-myrepo        # read-only: cbom.json, findings.json, gaps.md
python3 -I $H/scripts/pqapply.py /path/to/repo /tmp/pqe-myrepo/findings.json                       # dry run: shows the diff
python3 -I $H/scripts/pqapply.py /path/to/repo /tmp/pqe-myrepo/findings.json --write --branch pqe/hybrid-kex
python3 -I $H/scripts/pqscan.py /path/to/repo --out /tmp/pqe-after --baseline /tmp/pqe-myrepo/findings.json   # confirm
```

`--write` refuses the default branch and files with uncommitted changes. Items that need sign-off are applied only
when you pass their IDs with `--approve ID,ID`; the rest are done by the agent following `references/recipes.md`.


## Selection matrix (brief)

| Usage | Choice | Cost |
|---|---|---|
| TLS 1.3 key exchange | X25519MLKEM768 hybrid, usually by removing a classical pin | +1.1 KB each way, CPU ≈ same |
| SSH key exchange | mlkem768x25519-sha256 (OpenSSH 10 default) | ≈ +2.3 KB per connection |
| App-level encryption (RSA-OAEP, ECIES) | Hybrid X25519 + ML-KEM-768 → AES-256-GCM, with a versioned envelope and backfill | +1.1 KB per message |
| JWT / short-lived tokens | Keep ES256/EdDSA; HS256 if issuer = verifier; ML-DSA-44 later | report only |
| Private PKI, KMS, release signing | ML-DSA-65 (composite during the transition), SLH-DSA/LMS for firmware | 3.3 KB signature |
| Public web certs, WebRTC, SSH user keys | Keep classical: the ecosystem isn't ready | report only |
| AES-128+, SHA-256, HMAC, bcrypt/Argon2 | No change: Grover's speedup isn't practical against these | none |

The full matrix, measured timings and standards status are in [`references/selection-matrix.md`](references/selection-matrix.md).

## Safety rules the agent follows

Hybrid over PQ-only. Vetted library features only, never hand-rolled crypto. Encrypted data, tokens, password hashes
and signatures that already exist stay readable (dual-read/verify, then migrate). Branch only, with the repo's tests run after.
Report-only items stay gaps. Secrets are reported by location, never by value.

## Honest limits

- **Pattern-based.** It reliably catches common APIs and configs in Python, JS/TS, Go, Rust, Java/Kotlin, C#, Swift (CryptoKit), shell,
  nginx, HAProxy, Caddy, Envoy, OpenSSL, sshd, Docker, Terraform and manifests. Other languages get generic patterns only,
  and the report says so under **Not covered**. It doesn't do data-flow analysis. For deeper Java/Python/Go coverage, run
  [CBOMkit / sonar-cryptography](https://github.com/PQCA/sonar-cryptography) alongside it.
- **Repo only.** It can't see load balancers, CDNs, cloud consoles, managed databases, or the crypto inside your dependencies.
  Outbound TLS to a provider is listed as *depends on the remote server*.
- **Auto-fixes are narrow on purpose.** They only remove or extend key-exchange pins in TLS and SSH config. Everything
  touching keys, stored data or peers needs a human yes.
- **Standards are moving.** FN-DSA (Falcon) and HQC aren't final FIPS yet, and HPKE-PQ, X-Wing and ML-KEM certificates are still drafts.
  Status was checked against csrc.nist.gov and rfc-editor.org on 2026-12-03.

## Repo layout

```
SKILL.md                      the skill (short; loaded by agents)
.claude-plugin/               Claude Code plugin + marketplace manifests (point at the same SKILL.md)
scripts/pqscan.py             read-only scanner -> cbom.json, findings.json, gaps.md
scripts/pqapply.py            branch-guarded mechanical fixes (dry run by default)
references/selection-matrix.md  per-usage choices, measured costs, standards status
references/recipes.md         per-ecosystem migration steps and minimum versions
tests/run.sh, tests/fixture/  end-to-end test: scan, apply, fixture tests, re-scan
examples/                     sample outputs (fixture, triple)
```

## License

MIT
