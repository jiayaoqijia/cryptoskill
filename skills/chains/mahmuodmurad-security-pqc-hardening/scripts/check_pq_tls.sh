#!/usr/bin/env bash
# pqc-scan: ignore-file  (this script deliberately offers classical groups to test the fallback)
# check_pq_tls.sh - prove that a TLS endpoint negotiates hybrid post-quantum key exchange
# and still accepts classical clients. Part of the security-pqc-hardening skill
# (rules PQC-TLS-01, PQC-TLS-05, VER-TLS-01). Read-only: it only opens TLS handshakes.
#
# Usage: check_pq_tls.sh HOST[:PORT] [--sni NAME] [--cnsa]
#   HOST may be a hostname, an IPv4 address, or [IPv6]. PORT defaults to 443.
#   --sni NAME   send NAME as SNI (default: HOST); useful when testing an origin IP.
#   --cnsa       also require SecP384r1MLKEM1024 (CNSA 2.0 scope, PQC-CNSA-01).
#   OPENSSL=/path/to/openssl selects the binary (OpenSSL 3.5 or later is required).
#
# Exit codes: 0 pass · 1 PQ not negotiated, or classical fallback broken · 2 usage / OpenSSL too old
#             3 no TLS handshake possible at all
set -u

usage() { sed -n '3,16p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

TARGET="" SNI="" CNSA=0
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) usage ;;
    --sni) [ $# -ge 2 ] || usage; SNI="$2"; shift 2 ;;
    --cnsa) CNSA=1; shift ;;
    -*) echo "unknown option: $1" >&2; usage ;;
    *) [ -z "$TARGET" ] || usage; TARGET="$1"; shift ;;
  esac
done
[ -n "$TARGET" ] || usage

if [[ "$TARGET" =~ ^\[([0-9A-Fa-f:.]+)\](:([0-9]{1,5}))?$ ]]; then
  HOST="${BASH_REMATCH[1]}"; PORT="${BASH_REMATCH[3]:-443}"; CONNECT="[$HOST]:$PORT"
elif [[ "$TARGET" =~ ^([A-Za-z0-9._-]+)(:([0-9]{1,5}))?$ ]]; then
  HOST="${BASH_REMATCH[1]}"; PORT="${BASH_REMATCH[3]:-443}"; CONNECT="$HOST:$PORT"
else
  echo "error: expected HOST[:PORT], got '$TARGET'" >&2; exit 2
fi
SNI="${SNI:-$HOST}"

find_openssl() {
  local c v
  for c in "${OPENSSL:-}" openssl /opt/homebrew/opt/openssl@3/bin/openssl /usr/local/opt/openssl@3/bin/openssl /usr/bin/openssl; do
    [ -n "$c" ] || continue
    command -v "$c" >/dev/null 2>&1 || continue
    v="$("$c" version 2>/dev/null)" || continue
    if [[ "$v" =~ ^OpenSSL\ ([0-9]+)\.([0-9]+) ]]; then
      if [ "${BASH_REMATCH[1]}" -gt 3 ] || { [ "${BASH_REMATCH[1]}" -eq 3 ] && [ "${BASH_REMATCH[2]}" -ge 5 ]; }; then
        echo "$c"; return 0
      fi
    fi
  done
  return 1
}
OSSL="$(find_openssl)" || {
  echo "error: OpenSSL 3.5+ is required (found: $(openssl version 2>/dev/null || echo none))." >&2
  echo "       Use a recent distro (e.g. Debian 13) or set OPENSSL=/path/to/openssl." >&2
  exit 2
}

with_timeout() {
  if command -v timeout >/dev/null 2>&1; then timeout 15 "$@"
  elif command -v perl >/dev/null 2>&1; then perl -e 'alarm 15; exec @ARGV' -- "$@"
  else "$@"; fi
}

# try GROUPS -> "OK <group> <protocol>" or "FAIL <reason>"
try() {
  local args=(s_client -connect "$CONNECT" -servername "$SNI" -brief) out proto group reason
  [ -n "$1" ] && args+=(-groups "$1")
  out="$(with_timeout "$OSSL" "${args[@]}" </dev/null 2>&1)"
  proto="$(printf '%s\n' "$out" | sed -n 's/^Protocol version: *//p' | head -n1)"
  group="$(printf '%s\n' "$out" | sed -n 's/^Negotiated TLS1.3 group: *//p' | head -n1)"
  [ -n "$group" ] || group="$(printf '%s\n' "$out" | sed -En 's/^(Server|Peer) Temp Key: *([^,]*).*/\2/p' | head -n1)"
  if [ -n "$proto" ]; then
    echo "OK ${group:-unknown} $proto"
  else
    reason="$(printf '%s\n' "$out" | grep -Eim1 'alert|error|refused|timed out|no route|unknown' | cut -c1-120)"
    echo "FAIL ${reason:-no handshake}"
  fi
}

echo "Target: $CONNECT (SNI $SNI) · $("$OSSL" version | cut -d' ' -f1-2)"
R_DEFAULT="$(try "")"
R_PQ="$(try X25519MLKEM768)"
R_CLASSIC="$(try X25519:P-256)"
printf '  %-10s %s\n' "default" "$R_DEFAULT" "pq-hybrid" "$R_PQ" "classical" "$R_CLASSIC"
R_CNSA="OK"
if [ "$CNSA" -eq 1 ]; then R_CNSA="$(try SecP384r1MLKEM1024)"; printf '  %-10s %s\n' "cnsa" "$R_CNSA"; fi

if [[ "$R_DEFAULT" == FAIL* && "$R_PQ" == FAIL* && "$R_CLASSIC" == FAIL* ]]; then
  echo "RESULT: ERROR - no TLS handshake with $CONNECT"; exit 3
fi
status=0
if [[ "$R_PQ" != OK*MLKEM* ]]; then
  echo "RESULT: FAIL - X25519MLKEM768 not accepted. Upgrade the TLS library (OpenSSL 3.5+, BoringSSL/AWS-LC,"
  echo "        Go 1.24+, JDK 27+) and put X25519MLKEM768 first in the group list (PQC-TLS-01, references/07-pqc.md §6)."
  status=1
fi
if [[ "$R_CLASSIC" != OK* ]]; then
  echo "RESULT: FAIL - classical-only clients can't connect. Keep X25519/P-256 as fallback (PQC-AGI-04)."
  status=1
fi
if [ "$CNSA" -eq 1 ] && [[ "$R_CNSA" != OK*MLKEM1024* ]]; then
  echo "RESULT: FAIL - SecP384r1MLKEM1024 not accepted (PQC-CNSA-01)."
  status=1
fi
[ "$status" -eq 0 ] && echo "RESULT: PASS - hybrid PQ key exchange accepted; classical clients still connect."
exit "$status"
