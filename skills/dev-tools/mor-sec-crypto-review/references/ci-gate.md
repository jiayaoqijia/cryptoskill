# PR/MR gate mode

`scan.py --diff-base <ref>` reports only findings on lines added since `<ref>` (plus untracked files). It **exits 1** if the change introduces quantum-vulnerable or classically-broken crypto, or commits a private key/keystore. Docs-only hits don't fail the gate, except committed keys, which fail it anywhere. In gate mode changed files are scanned even inside build or vendored directories, and a changed file too large to scan (over 64 MB) fails the gate. It needs git history containing the base ref (`fetch-depth: 0`, or fetch the target branch). If the base ref is missing or the diff fails, it prints `GATE ERROR` and exits 1 rather than passing.

When the user asks for a gate, give them the snippet for their CI and explain how to handle exceptions: each `GATE:` line starts with the finding id; add that id with a reason to the `dismiss` map of a reviewed `triage.json` committed in the repo, and pass `--triage path/to/triage.json` to `scan.py`. Waived findings are counted in the output. Committed keys can't be waived. Don't weaken the gate by default.

## GitHub Actions
```yaml
name: pqc-gate
on: pull_request
jobs:
  pqc:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - name: crypto-review gate
        run: |
          python3 tools/crypto-review/scripts/scan.py . --diff-base origin/${{ github.base_ref }} --out pqc-scan.json
      - name: SARIF for code scanning (optional, always runs)
        if: always()
        run: python3 tools/crypto-review/scripts/emit.py render pqc-scan.json --out pqc-out
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with: { sarif_file: pqc-out/findings.sarif, category: pqc }
```

## GitLab CI
```yaml
pqc-gate:
  image: python:3.12-slim
  rules: [{ if: '$CI_PIPELINE_SOURCE == "merge_request_event"' }]
  variables: { GIT_DEPTH: 0 }
  script:
    - apt-get update -qq && apt-get install -y -qq git >/dev/null
    - git fetch origin $CI_MERGE_REQUEST_TARGET_BRANCH_NAME
    - python3 tools/crypto-review/scripts/scan.py . --diff-base origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME --out pqc-scan.json
  after_script:
    - python3 tools/crypto-review/scripts/emit.py render pqc-scan.json --out pqc-out || true
  artifacts:
    when: always
    paths: [pqc-out/]
```
(GitLab's security dashboard ingests its own report schema, not SARIF. Publish `pqc-out/report.html` as an artifact, or convert the SARIF if they use a SARIF-to-GitLab converter.)

`tools/crypto-review/` means vendoring the skill's `scripts/` folder (four stdlib-only files) into the repo, or fetching it in the job.

## Interpreting a failure
Each `GATE:` line names the finding id, file:line, algorithm, status and rule. Typical fixes:
- New `RSA`/`ECDSA` key generation: use the org's crypto-agility wrapper / KMS, or ML-DSA where the platform supports it.
- New TLS config pinning TLS 1.2 or classical curves: remove the pin.
- New MD5/SHA-1/ECB/3DES: replace (see `stack-recipes.md` §12).
- Committed key: remove it from the branch history before merge, then rotate.
