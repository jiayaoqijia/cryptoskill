#!/usr/bin/env bash
# End-to-end check: scan -> CBOM -> gaps -> apply on a branch -> fixture tests -> re-scan.
# Works on a temp copy; never touches tests/fixture itself.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; S="$HERE/../scripts"
W="$(mktemp -d)/fixture"; OUT="$(mktemp -d)"
cp -R "$HERE/fixture" "$W"; cd "$W"
git init -q -b main && git add -A && git -c user.email=ci@example.test -c user.name=ci commit -qm fixture
# a throwaway key + cert so the scanner sees key material (generated, never committed)
openssl req -x509 -newkey rsa:2048 -nodes -keyout deploy/api.key -out deploy/api.crt -days 30 -subj /CN=api.example.test 2>/dev/null
git add deploy/api.key deploy/api.crt && git -c user.email=ci@example.test -c user.name=ci commit -qm keys

python3 -I "$S/pqscan.py" . --out "$OUT/before" --quiet
grep -q "Private key file" "$OUT/before/gaps.md"
! grep -q "BEGIN" "$OUT/before/gaps.md" "$OUT/before/cbom.json" "$OUT/before/findings.json"   # no key bytes leaked
grep -q "Not covered" "$OUT/before/gaps.md"                                                   # elixir file flagged

python3 -I "$S/pqapply.py" . "$OUT/before/findings.json" --write 2>/dev/null && { echo "FAIL: wrote on main"; exit 1; } || true
RING=$(python3 -c "import json,sys; print(next(f['id'] for f in json.load(open(sys.argv[1]))['findings'] if f['rule']=='cargo-tls-ring-feature'))" "$OUT/before/findings.json")
python3 -I "$S/pqapply.py" . "$OUT/before/findings.json" --write --branch pqe/hybrid-kex --approve "$RING"
grep -q '"tls-rustls"' rust/Cargo.toml                                                     # approved fixer applied

(cd go && go test ./...)
(cd node && node --test)
(cd py && python3 -m unittest -q)

python3 -I "$S/pqscan.py" . --out "$OUT/after" --baseline "$OUT/before/findings.json" --quiet
grep -A1 "Since baseline" "$OUT/after/gaps.md"
test "$(git rev-parse --abbrev-ref HEAD)" = pqe/hybrid-kex
! grep -q "cargo-tls-ring-feature" "$OUT/after/findings.json"
test "$(git rev-list --count HEAD)" = 2   # apply did not commit
echo "PASS  outputs: $OUT/before  $OUT/after"
