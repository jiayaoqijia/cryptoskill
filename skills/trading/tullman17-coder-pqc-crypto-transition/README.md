# PQC Agent Kit (`pqc-crypto-transition`)

Zero-dependency Python 3.8+ toolkit, NIST machine-readable catalog snapshot, algorithm transition matrix, and **OpenMausBot / AI Agent Skill** implementing the **December 30, 2026** USG/NIST/NSA post-quantum cryptography directives:

- **USG Follow-Up Joint Statement on Post-Quantum Cryptography** (Dec 30, 2026 — ODNI, ONCD, NSA, CISA, NIST)
- **NIST Cryptographic Algorithm Transitions** (`https://csrc.nist.gov/projects/crypto-transitions`, updated Dec 30, 2026 — SP 800-131A Rev. 3, superseding SP 800-131A Rev. 2 & NIST IR 8547)
- **NSA CSA `PP-26-4956`** (*Immediate Actions to Push Toward Post-Quantum*, Dec 2026 Ver 1.0)
- **IETF RFC 10024** (*PQ/T Hybrid Key Agreement Mechanisms for TLS 1.3*, Aug 2026)

## OpenMausBot / Alfred Onboarding

1. Open **Alfred** in OpenMausBot -> click Alfred's avatar -> **Gear (Settings)** -> **Skills**.
2. Paste `https://github.com/tullman17-coder/pqc-crypto-transition` and click **Add**.
3. Toggle the skill on, review it, and click **Enable reviewed skill** *(optional: click the people icon -> **Use on all bots**)*.
4. Paste the kickoff prompt from [`references/ALFRED_BRIEFING.md`](references/ALFRED_BRIEFING.md) into Alfred's chat to run the read-only audit + CBOM/POA&M and review the staged update plan before approving `--apply`.

> OpenMausBot keeps imported skills under 128 KB per file / 512 KB total and strips execute bits, so invoke the CLI via `python3 scripts/pqc_agent.py ...`.

## Directory Layout

```text
pqc-crypto-transition/
├── SKILL.md                                # Agent Skill instructions
├── README.md                               # Quickstart & CLI reference
├── data/
│   └── nist-crypto-status-snapshot.json    # Compact NIST crypto-status.json snapshot (78 records, schema 0.3.0)
├── references/
│   ├── AGENT_MIGRATION_PLAN.md             # 6-phase operational runbook & live traffic checks
│   ├── ALGORITHM_TRANSITION_MATRIX.md      # Protocol/algorithm matrix (Commercial vs CNSA 2.0)
│   └── ALFRED_BRIEFING.md                  # OpenMausBot install steps & kickoff prompt for Alfred
├── scripts/
│   └── pqc_agent.py                        # Stdlib-only CLI (sync, check, plan, apply, rollback)
└── tests/
    └── test_pqc_agent.py                   # Unit + sandboxed --root apply/rollback integration tests
```

## Quickstart

```bash
# 1. Sync latest NIST algorithm transition catalog (writes to ~/.cache/pqc-agent/crypto-status.json)
python3 scripts/pqc_agent.py --sync-nist

# 2. Read-only audit + CycloneDX-style CBOM + Markdown POA&M
python3 scripts/pqc_agent.py --check --profile commercial \
  --scan-dir /path/to/app \
  --probe-tls example.com:443 \
  --json-out cbom.json \
  --poam-out poam.md

# 3. Preview remediation plan (no system mutations)
python3 scripts/pqc_agent.py --plan --profile cnsa2

# 4. Safe staged hardening (creates backup manifest, runs sshd -t / nginx -t, auto-rollbacks on error)
python3 scripts/pqc_agent.py --apply --profile commercial
# Optional: also upgrade OS crypto packages when privileged:
python3 scripts/pqc_agent.py --apply --profile commercial --apply-packages
# Optional: keep curve25519-sha256 fallback tail for legacy SSH remotes:
python3 scripts/pqc_agent.py --apply --profile commercial --allow-legacy-ssh-fallback

# 5. Rollback cleanly
python3 scripts/pqc_agent.py --list-backups
python3 scripts/pqc_agent.py --rollback latest
```

## Install as a Local Agent Skill

Copy this folder to your agent's skills directory (for example `.agents/skills/pqc-crypto-transition/` or `~/.gemini/skills/pqc-crypto-transition/`).

## Exit Codes (`--strict-exit`)

| Code | Meaning |
|---|---|
| `0` | No `CRITICAL` or `HIGH` findings (or default mode without `--strict-exit`) |
| `1` | `HIGH` findings remain (or runtime error in `--sync-nist` / `--apply` / `--rollback`) |
| `2` | `CRITICAL` findings remain |

## Run Tests

```bash
python3 -m unittest discover -s tests -v
```
