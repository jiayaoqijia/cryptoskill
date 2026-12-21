# Testing and verification

## Contents
- Baseline
- Tests to add for every crypto change
- TLS verification
- SSH verification
- Size and compatibility checks
- CI scan (optional, ask first)

## Baseline

Before the first change: run the project's test command (from CI config, `package.json` scripts, `Makefile`, `tox.ini`/`noxfile`, `go test ./...`, `mvn test`/`gradle test`, `dotnet test`, `cargo test`). Record totals and the names of tests that already fail. After each change, compare. The migration is "green" when no previously passing test fails.

If there are no tests around crypto code, write characterization tests **first** (current behavior, fixtures made by the current code), then change the code.

## Tests to add for every crypto change

- **Round trip:** encrypt→decrypt, encapsulate→decapsulate, sign→verify with the new algorithm.
- **Backward compatibility:** a fixture produced by the *old* code (committed as test data, made with a throwaway test key) still decrypts/verifies through the new code path.
- **Fail closed:** unknown algorithm ID, disallowed algorithm, wrong key ID → error, not fallback.
- **Tamper:** flip a bit in ciphertext, tag, KEM ciphertext, header/AAD, signature → fails.
- **Wrong key:** decrypt/verify with a different key → fails.
- **Algorithm ID recorded:** new outputs carry the new ID/version.
- **Capability check:** test (or startup check) that fails with a clear message if the runtime lacks the PQ algorithm, so a deploy to an old image doesn't silently downgrade.
- **Sizes:** new outputs fit the storage column, header, cookie or message limit they go into.

Never commit real keys; generate test keys in the test or commit clearly labeled test-only keys under a `testdata`/`fixtures` path.

## TLS verification

Bundled script (needs OpenSSL 3.5+ on the machine running it):

```bash
bash <skill-dir>/scripts/check_tls.sh example.com          # port 443
bash <skill-dir>/scripts/check_tls.sh localhost:8443            # local dev server (self-signed certs are fine)
```

It reports the negotiated group with defaults, whether a PQ-only offer (`X25519MLKEM768`) succeeds, and whether a classical-only client (`X25519`) still connects. Expected result after migration: PQ offer succeeds, classical still succeeds.

Manual equivalent:

```bash
openssl s_client -connect host:443 -servername host -groups X25519MLKEM768 </dev/null 2>/dev/null | grep -i "group"
# expect: Negotiated TLS1.3 group: X25519MLKEM768
```

For a local server started by tests, add an integration test that connects with a PQ-capable client and asserts the negotiated group (Go: `ConnectionState().CurveID`; Java: handshake debug in a test only; others: via `openssl s_client` in a script).

Browsers: Chrome/Edge DevTools → Security panel shows the key exchange (`X25519MLKEM768`) for the page.

## SSH verification

```bash
ssh -v -o BatchMode=yes user@host exit 2>&1 | grep "kex: algorithm"
# expect: kex: algorithm: mlkem768x25519-sha256  (or sntrup761x25519-sha512)
sshd -t -f path/to/sshd_config   # syntax check of a config in the repo
```

## Size and compatibility checks

- **DB columns:** `VARCHAR(255)` / `VARBINARY(512)` columns that store keys, signatures or ciphertext headers will overflow (ML-DSA-65 sig 3,309 B; ML-KEM-768 ciphertext 1,088 B; base64 adds ~33%). Write a migration that widens them (`TEXT`/`BYTEA`/`VARBINARY(MAX)`) and list it for the user to run.
- **HTTP:** cookies (~4 KB each), header buffers (nginx 8 KB lines by default, Node 16 KB total, many LBs/CDNs 8–32 KB), URL lengths for signed URLs.
- **Messages:** Kafka/SQS/SNS/PubSub size limits, gRPC max message size, JWT in query strings.
- **Network:** larger ClientHello can trip broken middleboxes/servers that can't handle a ClientHello split across packets; if a peer fails only with PQ, document it and keep fallback, don't remove PQ globally. UDP/DTLS/QUIC: check fragmentation handling.
- **Performance:** ML-KEM and ML-DSA are fast (comparable to or faster than ECC); SLH-DSA signing is slow (tens to hundreds of ms); don't put SLH-DSA in hot paths.

## CI scan (optional, ask first)

Example GitHub Actions step that fails on new high/critical findings:

```yaml
- name: Post-quantum crypto scan
  run: python3 tools/pqc_scan.py . --fail-on high --format markdown
```

Copy `scripts/pqc_scan.py` into the repo (e.g. `tools/`) so CI doesn't depend on a local skill install. Accepted exceptions go in a `.pqcignore` file at the repo root, one `path:line` or `path` glob per line, each with a `# reason` comment.


---

[📡 free trading signals — daily picks](https://194-242-56-10.sslip.io/m/gh)
