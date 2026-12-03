# /crypto — a post-quantum cryptography audit skill for AI coding agents

An agent skill (written for Claude Code; the scripts run anywhere with bash) that answers one question
with **measurements, not version numbers**: *what in this project, website or SSH host still relies on
RSA or elliptic-curve cryptography, who has to fix it, and what to change now?*

- **Mode A — a code base:** inventory of key exchange, signatures, ciphers and hashes in the code;
  classical code-hygiene problems that are exploitable today (hard-coded secrets, weak randomness,
  fast password hashes, disabled certificate checks, `alg: none` JWTs, ECB, static nonces); what the
  project's own HTTP clients and every `curl` on the machine actually negotiate; every external host
  the code calls, probed; SSH deploy targets.
- **Mode B — one website or SSH host:** does the handshake negotiate a post-quantum group
  (`X25519MLKEM768`, `mlkem768x25519-sha256`) by default, and what is the whole certificate chain
  (leaf, intermediates, trust anchor — key type, size and expiry of each)?

Findings get a fixed status label, an owner (us / vendor / nobody) and a severity from a
deterministic table — see `reference.md` §6 and §6a. The report is written so that a vendor's
support desk can act on it.

## Install

```bash
git clone https://github.com/hajekd/crypto-skill.git ~/.claude/skills/crypto
```

Then ask your agent "/crypto https://example.com" or "/crypto ." in a project. Without Claude Code,
read `SKILL.md` and run the scripts in `scripts/` yourself.

## Requirements

| Tool | Why | Notes |
|---|---|---|
| OpenSSL ≥ 3.5 | `probe_tls.sh` offers ML-KEM groups | macOS `/usr/bin/openssl` is LibreSSL and cannot: `brew install openssl@3`. Override with `OPENSSL=/path`. |
| OpenSSH ≥ 8.5 (≥ 9.9 for ML-KEM) | `probe_ssh.sh` | |
| bash, awk, sed, grep | all probes | BSD (macOS) and GNU variants both work |
| `timeout`, `gtimeout` or `perl` | bounds hung handshakes | |
| Python ≥ 3.9 | `scan_code.py`, `client_kex.py` | standard library only |
| A CA bundle | chain verification | `$CAFILE`, `$SSL_CERT_FILE`, `<OPENSSLDIR>/cert.pem` or the usual Linux paths |

## What touches the network

- `probe_tls.sh` and `probe_ssh.sh` connect to every host you give them — in Mode A, every external
  host found in the code. They send no credentials; the SSH probe logs in as user `probe`.
- `client_kex.py` calls `https://www.cloudflare.com/cdn-cgi/trace`, which echoes the negotiated group.
- `scan_code.py` is offline. It redacts secret values before printing (quoted and unquoted
  assignments, Bearer and API-key headers, passwords in URLs and on `curl -u` / `mysql -p` /
  `openssl -k` command lines, known token formats) and reads `.env` files only for host names.
  Redaction is best effort — treat its output as sensitive.

## Limits

- The scanner is a line-based heuristic: every hit is a line to open, not a verdict. Multi-line calls
  and generated code can be missed.
- `client_kex.py` measures from this machine. A corporate TLS-inspecting proxy changes what it sees,
  and a deployed server, container or phone app can negotiate something else — the skill says what
  it did not measure.
- A CDN's edge negotiating post-quantum says nothing about the edge-to-origin leg.
- `reference.md` §1 summarises fast-moving news as of its "Valid as of" date; the skill re-checks the
  news before every use and treats anything newer as authoritative.

## Tests

```bash
bash kat/run_kat.sh
```

Offline and deterministic: scanner fixtures (including secrets that must never be printed, and a
direct check of the redaction on every credential shape in `kat/redact_cases.tsv`), recorded TLS
handshakes replayed through `probe_tls.sh` and compared byte for byte with `kat/tls/expected.tsv`,
and option-injection attempts against `probe_ssh.sh`. CI runs them on Linux and macOS
(`.github/workflows/kat.yml`), including the TLS replay on both; on a machine whose OpenSSL is
older than 3.5 the replay is reported as skipped, never as a pass.

## License

MIT — see `LICENSE`.
