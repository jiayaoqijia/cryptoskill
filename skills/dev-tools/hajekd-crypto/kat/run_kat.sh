#!/usr/bin/env bash
# Known-answer tests — offline and deterministic. Exit 0 = pass. Run after editing the skill or scripts.
#   1. scan_code.py: every hygiene category fires on bad/, none on good/, no fixture secret value is
#      ever printed (quoted, unquoted, Bearer, URL password, JWT in .env), hosts are parsed safely;
#      redact() is also called directly on every shape in redact_cases.tsv.
#      Runs on temporary NON-git copies (env.fixture -> .env), then again with .env TRACKED in git.
#   2. probe_tls.sh: replays recorded handshakes (tls/replay, trust store tls/store.pem) and must
#      reproduce tls/expected.tsv byte for byte — chain building, verdicts, STARTTLS, IP, legacy TLS
#      (stuck below 1.2, and accepted next to 1.2/1.3 — LEGACY_ACCEPTED, resets classified by a control),
#      resets, PQ-capable-but-classical-by-default, invalid targets.
#   3. probe_ssh.sh: targets that look like options are refused without connecting.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; S="$D/../scripts"
W=$(mktemp -d "${TMPDIR:-/tmp}/kat.XXXXXX"); trap 'rm -rf "$W"' EXIT
fail=0; skipped=""
die() { echo "FAIL: $*"; fail=1; }

# ---------- 1. scanner ----------
for x in bad good; do cp -R "$D/$x" "$W/$x"; mv "$W/$x/env.fixture" "$W/$x/.env"; done
bad="$(python3 -I "$S/scan_code.py" "$W/bad" --max 50)"; good="$(python3 -I "$S/scan_code.py" "$W/good" --max 50)"
CATS="HARDCODED-SECRET WEAK-RANDOM PASSWORD-FAST-HASH PASSWORD-KDF-WEAK JWT-UNSAFE TIMING-COMPARE CIPHER-BROKEN CIPHER-UNAUTH STATIC-NONCE CERT-VERIFY-OFF PLAINTEXT-HTTP"
for c in $CATS; do echo "$bad" | grep -q "^## $c " || die "bad/ did not raise $c"; done
for c in $CATS; do echo "$good" | grep -q "^## $c " && { die "good/ raised $c:"; echo "$good" | grep -A4 "^## $c "; }; done
n=$(echo "$bad" | sed -n '/^## HARDCODED-SECRET /,/^$/p' | grep -c 'redacted')
[ "$n" -ge 6 ] || die "expected >= 6 redacted secrets in bad/, got $n"
# Every fake secret in the fixtures. None may reach the output, in any category, quoted or not.
SECRETS='Q7mZ2pL9vR4sT8wK1nB6xY3c|AKIAIOSFODNN7EXAMPLE|Zr8kW2qN5tY7uJ3mX6pL|Hu4pV9sQ2wE7rT1y|Kd3nF8vB1xQ6zM9wR2tY|Jp5sL0aG4hD7cV2nB8mZ|Wq3rT6yU9iO2pA5sD8fG|eyJhbGciOiJIUzI1NiJ9|Nb6vC3xZ9mQ2wE5r|Pw7rT2yU9iO4pA1s|Hk2jL5mN8bV1cX4z|My5qL8wE2rT6yU0i|Os4dF7gH1jK3lZ9x|Bk7nM2vC5xZ8aS1dF4gH|sh0rt1A|correct horse 7'
printf '%s\n%s\n' "$bad" "$good" | grep -qE "$SECRETS" && die "a fixture secret value was printed"
envb=$(echo "$bad" | sed -n '/^## HOSTS FROM .env/,/^$/p')
echo "$envb" | grep -q 'API_URL -> api.vendor-b.test$' || die ".env host API_URL not listed (or listed with credentials)"
echo "$envb" | grep -qE 'SERVER_TOKEN|DEPLOY_HOST|-F\.ssh' && die ".env: a token or an option-like value was listed as a host"
echo "$bad" | grep -q 'api.vendor-a.test:8443' || die "external host lost its port (:8443)"
echo "$good" | grep -q '^## HARDCODED-SECRET ' && die "good/: untracked .env was scanned as code"
# redact() directly, for every shape in redact_cases.tsv — a line no category prints is still covered.
rout=$(python3 -I - "$S" "$D/redact_cases.tsv" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import scan_code
bad = 0
for raw in open(sys.argv[2], encoding="utf-8"):
    if not raw.strip() or raw.startswith("#"):
        continue
    secret, line = raw.rstrip("\n").split("\t", 1)
    out = scan_code.redact(line)
    if secret in out or "<redacted" not in out:
        bad += 1
        print("NOT REDACTED: " + line.replace(secret, "<the secret>"))
print("redact cases failed: %d" % bad)
PY
)
echo "$rout" | grep -q '^redact cases failed: 0$' || { die "redact() missed a shape:"; echo "$rout"; }
# Same with the .env TRACKED in git (scan_code then reads it as code): values must still be hidden.
if command -v git >/dev/null 2>&1; then
  ( cd "$W/bad" && git init -q && git add -A -f && git -c user.email=k@a.t -c user.name=kat commit -qm kat ) >/dev/null 2>&1
  tracked="$(python3 -I "$S/scan_code.py" "$W/bad" --max 50)"
  echo "$tracked" | grep -q 'git ls-files' || die "git mode not used"
  echo "$tracked" | grep -qE "$SECRETS" && die "tracked .env: a fixture secret value was printed"
else skipped="$skipped git"; fi

# ---------- 2. probe_tls.sh replay ----------
if out=$(PROBE_TLS_REPLAY="$D/tls/replay" CAFILE="$D/tls/store.pem" "$S/probe_tls.sh" \
      www.pse.cz https://www.actalis.com/en api.anthropic.com github.com incomplete-chain.badssl.com \
      untrusted-root.badssl.com self-signed.badssl.com expired.badssl.com tls-v1-0.badssl.com:1010 tls-v1-1.badssl.com:1011 \
      smtp.gmail.com:587 1.1.1.1 pqcap.test reset.test pqretry.test -F/etc/x 2>/dev/null); then
  printf '%s\n' "$out" | diff "$D/tls/expected.tsv" - > "$W/tls.diff" || { die "probe_tls.sh replay differs from tls/expected.tsv:"; cat "$W/tls.diff"; }
else
  [ $? -eq 3 ] && skipped="$skipped probe_tls(no OpenSSL>=3.5)" || die "probe_tls.sh replay exited non-zero"
fi

# ---------- 3. probe_ssh.sh option injection ----------
if command -v ssh >/dev/null 2>&1; then
  sout=$("$S/probe_ssh.sh" -F/tmp/evil 'x@-oProxyCommand=id' 2>/dev/null); rc=$?
  if [ $rc -eq 3 ]; then skipped="$skipped probe_ssh(no PQ ssh)"
  else [ "$(echo "$sout" | grep -c 'invalid target')" -eq 2 ] || die "probe_ssh.sh accepted an option-like target"; fi
else skipped="$skipped ssh"; fi

[ $fail = 0 ] && echo "KAT PASS (scanner: categories + no secret printed + redact() on every shape, untracked and tracked .env; probe_tls replay identical; probe_ssh refuses option-like targets)${skipped:+ — SKIPPED:$skipped}"
exit $fail
