#!/usr/bin/env bash
# probe_tls.sh target [target ...]
#   target = host | host:port | https://host[:port][/path] | [IPv6]:port | IPv6 | IPv4[:port]
#
# Measures, for each server, what a TLS handshake ACTUALLY negotiates — never inferred from versions.
#   1. PQ offer:  ClientHello offering ONLY post-quantum groups (hybrid + pure ML-KEM). The server either
#                 completes the handshake (it supports PQ key exchange) or refuses. One retry on a reset.
#   2. Default:   a normal handshake with OpenSSL's default groups — what an up-to-date client gets:
#                 protocol, negotiated group, leaf certificate. Up to three attempts on resets.
#   3. Legacy:    ALWAYS — TLS 1.0 and TLS 1.1 at security level 0 (column LEGACY_ACCEPTED). A server
#                 that still accepts them next to TLS 1.2/1.3 is broken today for any client that can be
#                 pushed down to them. If 2 failed with a protocol-version error and a legacy handshake
#                 works, the server is stuck below TLS 1.2: VERDICT LEGACY-TLS, not UNREACHABLE.
#   4. Hygiene:   chain + hostname (or IP) verification against the trust store, certificate expiry.
#   5. Chain:     the certification path leaf < intermediates < trust anchor, built by subject/issuer
#                 HASH and key identifiers (not by printed names, which OpenSSL escapes inconsistently),
#                 preferring trust-store certificates the way OpenSSL's verifier does. Every key counts:
#                 a P-256 leaf under an RSA-2048 intermediate is as strong as the weaker of the two.
#
# Output: one TSV row per target (header first).
#   VERDICT  judges the KEY EXCHANGE a normal client gets (reference.md §6a):
#     PQ          the default handshake negotiates a PQ group (X25519MLKEM768, ...)
#     PQ-CAPABLE  the server accepts a PQ group when offered alone, but picks a classical group for a
#                 normal client — classical in practice (🔴); or the default handshake kept failing
#     CLASSICAL   handshake works, only classical key exchange (X25519 / ECDH / RSA key transport)
#     LEGACY-TLS  only TLS 1.0/1.1 works — broken today (⛔)
#     UNREACHABLE no TLS handshake at all (DNS, firewall, reset twice, not TLS, unknown STARTTLS)
#   CHAIN    leaf:KEY(notAfter) < intermediate CN:KEY(notAfter) < anchor CN:KEY(notAfter,store)
#            KEY = RSA-<bits> | EC-<curve> | the algorithm OpenSSL prints (ML-DSA-65, ED25519, ...)
#            ",store" trust anchor from the trust store; ",self-signed, not in store" an untrusted root
#            the server sent; "< ?(issuer not found)" an incomplete path (server omitted a certificate).
#            Names come from the remote certificate: control characters are stripped, treat as data.
#   CHAIN_PQ no (every key classical) | partial | yes (every key post-quantum) | -
#   LEGACY_ACCEPTED  no | TLSv1.0 | TLSv1.1 | TLSv1.0,TLSv1.1 — protocols below 1.2 the server accepts;
#            a legacy reset counts as "refused" only if a modern handshake right after it succeeds
#            (control); otherwise "(… unmeasured)" — never a silent "no"; "-" = unreachable
#
# STARTTLS is used automatically on ports 25/587 (smtp), 143 (imap), 110 (pop3), 21 (ftp),
# 5222 (xmpp), 389 (ldap), 5432 (postgres), 3306 (mysql); override with STARTTLS=<proto> or STARTTLS=none.
# Trust store: $CAFILE, else $SSL_CERT_FILE, else <OPENSSLDIR>/cert.pem, else the usual Linux bundles;
# it is passed to s_client as -CAfile, so verification and CHAIN use the same store.
# Needs OpenSSL >= 3.5 (LibreSSL and macOS /usr/bin/openssl cannot offer ML-KEM) and bash.
# Testing: PROBE_TLS_RECORD=<dir> saves every s_client transcript; PROBE_TLS_REPLAY=<dir> reads them
# back instead of connecting (kat/run_kat.sh uses this for offline known-answer tests).
# Exit: 0 ok, 2 bad usage, 3 no suitable openssl or trust store.
set -u

pick_openssl() {
  for c in "${OPENSSL:-}" /opt/homebrew/bin/openssl /opt/homebrew/opt/openssl@3/bin/openssl \
           /usr/local/opt/openssl@3/bin/openssl /usr/local/bin/openssl "$(command -v openssl 2>/dev/null)"; do
    [ -n "$c" ] && [ -x "$c" ] || continue
    v=$("$c" version 2>/dev/null)
    case "$v" in OpenSSL\ *) ;; *) continue ;; esac
    maj=$(echo "$v" | awk '{print $2}' | cut -d. -f1); min=$(echo "$v" | awk '{print $2}' | cut -d. -f2)
    if [ "$maj" -gt 3 ] || { [ "$maj" -eq 3 ] && [ "$min" -ge 5 ]; }; then echo "$c"; return 0; fi
  done
  return 1
}

[ $# -ge 1 ] || { echo "usage: $0 host[:port] | https://host[:port] | [IPv6]:port ..." >&2; exit 2; }
O=$(pick_openssl) || { echo "ERROR: need OpenSSL >= 3.5 (e.g. brew install openssl@3); LibreSSL cannot offer ML-KEM" >&2; exit 3; }
PQ_GROUPS="X25519MLKEM768:SecP256r1MLKEM768:SecP384r1MLKEM1024:MLKEM768:MLKEM1024"
REPLAY=${PROBE_TLS_REPLAY:-}; RECORD=${PROBE_TLS_RECORD:-}

# Bound a hung handshake: GNU timeout, Homebrew gtimeout, else perl's alarm (macOS has no `timeout`).
if command -v timeout >/dev/null 2>&1; then to() { timeout "$@"; }
elif command -v gtimeout >/dev/null 2>&1; then to() { gtimeout "$@"; }
elif command -v perl >/dev/null 2>&1; then to() { perl -e 'alarm shift; exec @ARGV' "$@"; }
else to() { shift; "$@"; }; echo "# warning: no timeout/gtimeout/perl — a hung server will hang this probe" >&2
fi

T=$(mktemp -d "${TMPDIR:-/tmp}/probe_tls.XXXXXX") || exit 1
trap 'rm -rf "$T"' EXIT
TAB=$(printf '\t')

# ---------- trust store ----------
if [ -n "${CAFILE:-}" ]; then :
elif [ -n "${SSL_CERT_FILE:-}" ]; then CAFILE=$SSL_CERT_FILE
else
  od=$("$O" version -d | sed -E 's/^OPENSSLDIR: "(.*)"$/\1/')
  CAFILE=""
  for c in "$od/cert.pem" /etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt /etc/ssl/cert.pem; do
    [ -r "$c" ] && { CAFILE=$c; break; }
  done
fi
[ -n "$CAFILE" ] && [ -f "$CAFILE" ] && [ -r "$CAFILE" ] || { echo "ERROR: no readable trust store file (set CAFILE=/path/to/bundle.pem)" >&2; exit 3; }

# certrow FILE -> subject_hash, issuer_hash, SKI, AKI, KEY, notAfter, display name (TAB-separated)
certrow() {
  "$O" x509 -in "$1" -noout -subject_hash -issuer_hash -enddate -dateopt iso_8601 \
      -ext subjectKeyIdentifier,authorityKeyIdentifier -nameopt multiline,utf8,-esc_msb -subject -text 2>/dev/null |
  LC_ALL=C awk -v OFS='\t' '
    NR == 1 { sh = $0; next }
    NR == 2 { ih = $0; next }
    /^notAfter=/ { na = substr($0, 10, 10); next }
    /X509v3 Subject Key Identifier:/   && ski == "" { getline; gsub(/[ \t]|keyid:/, ""); ski = $0; next }
    /X509v3 Authority Key Identifier:/ && aki == "" { getline; gsub(/[ \t]|keyid:/, "")
                                                      aki = ($0 ~ /^[0-9A-Fa-f:]+$/) ? $0 : ""; next }   # DirName/serial-only AKI = no key id
    /^subject=/ { insub = 1; next }
    insub && /^    / { if ($1 == "commonName" && cn == "") { sub(/^ *commonName *= */, ""); cn = $0 }
                       else if ($1 == "organizationName" && org == "") { sub(/^ *organizationName *= */, ""); org = $0 }
                       next }
    { insub = 0 }
    /Public Key Algorithm:/ && alg == "" { sub(/.*Public Key Algorithm: */, ""); alg = $0 }
    /Public-Key: \(/ && bits == "" { if (match($0, /[0-9]+ bit/)) bits = substr($0, RSTART, RLENGTH - 4) }
    /NIST CURVE:/ { sub(/.*NIST CURVE: */, ""); curve = $0 }   # P-256 wins over the OID name prime256v1
    /ASN1 OID:/ && curve == "" { sub(/.*ASN1 OID: */, ""); curve = $0 }
    END {
      if (sh == "") exit
      if (alg == "rsaEncryption" || alg == "rsassaPss") key = "RSA-" bits
      else if (alg == "id-ecPublicKey") key = "EC-" curve
      else key = alg
      name = (cn != "") ? cn : (org != "") ? org : "(empty subject)"
      gsub(/[\001-\037\177<>]/, "", name); name = substr(name, 1, 80)   # remote data: no tabs, no markup
      # "-" for an empty field: bash `read` with IFS=TAB merges empty fields (TAB is whitespace)
      if (ski == "") ski = "-"; if (aki == "") aki = "-"; if (key == "" || key == "RSA-" || key == "EC-") key = "?"; if (na == "") na = "?"
      print sh, ih, ski, aki, key, na, name
    }'
}
# split_pem FILE PREFIX -> PREFIX.1.pem, PREFIX.2.pem ... (duplicates dropped); prints the count
split_pem() {
  awk -v p="$2" '
    /-----BEGIN CERTIFICATE-----/ { buf = ""; inb = 1 }
    inb { buf = buf $0 "\n" }
    /-----END CERTIFICATE-----/ && inb { inb = 0; if (!(buf in seen)) { seen[buf] = 1; n++; f = p "." n ".pem"; printf "%s", buf > f; close(f) } }
    END { print n + 0 }' "$1"
}

# Store index, cached per bundle content + openssl version (building it costs ~1 s for ~180 roots).
# The cache lives in a private per-user directory (never a shared /tmp name another user could plant).
CACHE_FORMAT=2   # bump whenever certrow() output changes, so stale cached rows are never reused
ck=$( { echo "format $CACHE_FORMAT"; "$O" version; cat "$CAFILE"; } | cksum | awk '{print $1 "-" $2}')
CD=""; if [ -n "${XDG_CACHE_HOME:-}" ]; then CD="$XDG_CACHE_HOME/probe_tls"; elif [ -n "${HOME:-}" ]; then CD="$HOME/.cache/probe_tls"; fi
STORE="$T/store.tsv"
if [ -n "$CD" ] && mkdir -p -m 700 "$CD" 2>/dev/null && [ -O "$CD" ] && [ ! -L "$CD" ]; then
  chmod 700 "$CD" 2>/dev/null
  if [ -s "$CD/store.$ck.tsv" ] && [ -O "$CD/store.$ck.tsv" ] && [ ! -L "$CD/store.$ck.tsv" ]; then STORE="$CD/store.$ck.tsv"; fi
fi
if [ "$STORE" = "$T/store.tsv" ]; then
  n=$(split_pem "$CAFILE" "$T/ca")
  i=1; : > "$T/store.tsv"
  while [ "$i" -le "$n" ]; do certrow "$T/ca.$i.pem" >> "$T/store.tsv"; i=$((i + 1)); done
  if [ -n "$CD" ] && [ -O "$CD" ] && tmpc=$(mktemp "$CD/store.XXXXXX" 2>/dev/null); then
    cp "$T/store.tsv" "$tmpc" && mv -f "$tmpc" "$CD/store.$ck.tsv"
  fi
fi
echo "# openssl: $O ($("$O" version | awk '{print $1, $2}')); trust store: $CAFILE ($(wc -l < "$STORE" | tr -d ' ') certs)${REPLAY:+; replay: $REPLAY}" >&2

# find_issuer ISSUER_HASH AKI EXCLUDE FILE -> matching row (key-identifier match preferred)
find_issuer() {
  awk -F'\t' -v ih="$1" -v aki="$2" -v me="$3" '
    $1 == ih && ($1 "/" $3) != me { if (aki != "-" && $3 == aki) { print; f = 1; exit } if (x == "") x = $0 }
    END { if (!f && x != "") print x }' "$4"
}
clean() { printf '%s' "$1" | LC_ALL=C tr -d '\000-\037\177'; }   # never echo control characters
invalid() { printf '%s\t-\t-\t-\t-\t-\t%s\t-\t-\t-\t-\tUNREACHABLE\n' "$(clean "$1")" "$2"; }

printf 'TARGET\tPQ_OFFER\tDEFAULT_PROTO\tDEFAULT_GROUP\tCERT_SIG\tCERT_KEY\tCERT_VERIFY\tNOT_AFTER\tCHAIN\tCHAIN_PQ\tLEGACY_ACCEPTED\tVERDICT\n'

for raw in "$@"; do
  # ---------- target ----------
  t=${raw#https://}; t=${t#tls://}; t=${t%%/*}
  case "$t" in
    -*|"")   invalid "$raw" "invalid target"; continue ;;   # never let a target become an option
    \[*\]:*) host=${t%%]*}; host=${host#[}; port=${t##*]:} ;;
    \[*\])   host=${t#[}; host=${host%]}; port=443 ;;
    *:*:*)   host=$t; port=443 ;;                         # bare IPv6
    *:*)     host=${t%:*}; port=${t##*:} ;;
    *)       host=$t; port=443 ;;
  esac
  case "$host" in ""|-*|*[!A-Za-z0-9.:_-]*) invalid "$raw" "invalid target"; continue ;; esac
  case "$port" in ""|*[!0-9]*) invalid "$raw" "invalid port"; continue ;; esac
  ip=""
  case "$host" in *:*) ip=1 ;; esac
  echo "$host" | grep -qE '^[0-9]{1,3}(\.[0-9]{1,3}){3}$' && ip=1
  case "$host" in *:*) conn="[$host]:$port" ;; *) conn="$host:$port" ;; esac
  # RFC 6066 §3: no IP literals in SNI; an IP is verified against the certificate's IP SANs.
  if [ -n "$ip" ]; then idargs=(-verify_ip "$host"); else idargs=(-servername "$host" -verify_hostname "$host"); fi
  st=${STARTTLS:-}
  if [ -z "$st" ]; then
    case "$port" in 25|587) st=smtp ;; 143) st=imap ;; 110) st=pop3 ;; 21) st=ftp ;; 5222) st=xmpp ;;
                    389) st=ldap ;; 5432) st=postgres ;; 3306) st=mysql ;; *) st=none ;; esac
  fi
  starg=(); label="$host:$port"
  case "$host" in *:*) label="[$host]:$port" ;; esac
  if [ "$st" != none ]; then starg=(-starttls "$st"); label="$label (starttls $st)"; fi
  key=$(printf '%s_%s' "$host" "$port" | tr ':' '_')

  # sc KIND [s_client args] — one handshake; transcripts recorded/replayed per KIND
  sc() {
    local kind=$1 out; shift
    if [ -n "$REPLAY" ]; then cat "$REPLAY/$key.$kind" 2>/dev/null; return 0; fi
    out=$(to 12 "$O" s_client -connect "$conn" "${idargs[@]}" ${starg[@]+"${starg[@]}"} -CAfile "$CAFILE" "$@" </dev/null 2>&1)
    [ -n "$RECORD" ] && printf '%s\n' "$out" | grep -vE '^Connecting to |^    [0-9a-f]{4} - ' > "$RECORD/$key.$kind"
    printf '%s\n' "$out"
  }
  has_cert() { case "$1" in *"BEGIN CERTIFICATE"*) return 0 ;; *) return 1 ;; esac; }

  # ---------- 1. PQ-only offer (+ one retry unless the server answered) ----------
  pq_out=$(sc pq -groups "$PQ_GROUPS")
  case "$pq_out" in *"Negotiated TLS1.3 group"*|*alert*|*"handshake failure"*|*"no suitable"*) ;;
    *) [ -z "$REPLAY" ] && sleep 1; pq_out=$(sc pq2 -groups "$PQ_GROUPS") ;; esac
  pq=$(printf '%s\n' "$pq_out" | sed -n 's/^Negotiated TLS1.3 group: //p' | head -1); [ -n "$pq" ] || pq=none

  # ---------- 2. default handshake (up to three attempts) ----------
  # Resets are common on rate-limited hosts (observed 2026-12-03: ~1 in 2 on badssl.com).
  REFUSED='unsupported protocol|protocol version|wrong version number|no protocols available|alert|handshake failure'
  legacy=""
  def_out=$(sc def -showcerts)
  for kind in def2 def3; do
    has_cert "$def_out" && break
    case "$def_out" in *"unsupported protocol"*|*"protocol version"*|*"wrong version number"*|*"no protocols available"*) break ;; esac
    [ -z "$REPLAY" ] && sleep 2; def_out=$(sc "$kind" -showcerts)
  done

  # ---------- 3. legacy protocols, always: accepted / refused / unmeasured (a reset is never "no") ----------
  leg_acc=""; leg_unk=""; leg_out=""
  if has_cert "$def_out" || printf '%s' "$def_out" | grep -qE "$REFUSED"; then
    ctrl=(); has_cert "$def_out" && ctrl=(-showcerts)
    for v in tls1_1 tls1; do          # 1.1 first: on a 1.1-only server it is the control for 1.0
      [ "$v" = tls1 ] && name=TLSv1.0 || name=TLSv1.1
      l_out=$(sc "$v" -showcerts -"$v" -cipher 'ALL:@SECLEVEL=0')
      if ! has_cert "$l_out" && ! printf '%s' "$l_out" | grep -qE "$REFUSED"; then
        [ -z "$REPLAY" ] && sleep 1; l_out=$(sc "${v}r" -showcerts -"$v" -cipher 'ALL:@SECLEVEL=0')
      fi
      if has_cert "$l_out"; then
        leg_acc="${leg_acc:+$leg_acc,}$name"; [ -z "$leg_out" ] && leg_out=$l_out
        [ ${#ctrl[@]} -eq 0 ] && ctrl=(-showcerts -"$v" -cipher 'ALL:@SECLEVEL=0')
      elif ! printf '%s' "$l_out" | grep -qE "$REFUSED"; then
        # Many servers refuse an old protocol by resetting the connection. Control experiment: a modern
        # handshake right after. It works -> the reset was a refusal ("no"); it fails too -> unmeasured.
        # The control repeats a handshake that already worked in this run (modern, else TLS 1.1).
        if [ ${#ctrl[@]} -gt 0 ]; then c_out=$(sc "${v}c" "${ctrl[@]}"); else c_out=""; fi
        has_cert "$c_out" || leg_unk="${leg_unk:+$leg_unk,}$name"
      fi
    done
    leg_acc=$(printf '%s' "$leg_acc" | tr ',' '\n' | sort | paste -sd, -); leg_unk=$(printf '%s' "$leg_unk" | tr ',' '\n' | sort | paste -sd, -)
    legacy_accepted=${leg_acc:-no}
    [ -n "$leg_unk" ] && legacy_accepted="$legacy_accepted ($leg_unk unmeasured)"
  else
    legacy_accepted="-"
  fi
  # Stuck below TLS 1.2: the modern handshake was REFUSED (not reset) and a legacy one worked.
  if ! has_cert "$def_out" && [ -n "$leg_out" ] && printf '%s' "$def_out" | grep -qE 'unsupported protocol|protocol version|wrong version number|no protocols available'; then
    def_out=$leg_out; legacy=1
  fi

  proto="-"; group="-"; csig="-"; ckey="-"; nafter="-"; chain="-"; chain_pq="-"
  if has_cert "$def_out"; then
    proto=$(printf '%s\n' "$def_out" | sed -n 's/^ *Protocol *: *//p' | head -1)
    group=$(printf '%s\n' "$def_out" | sed -n 's/^Negotiated TLS1.3 group: //p' | head -1)
    [ -z "$group" ] && group=$(printf '%s\n' "$def_out" | sed -nE "s/^(Peer|Server) Temp Key: //p" | head -1 | sed "s/, */ /g")
    if [ -z "$group" ]; then   # TLS <= 1.2 without an ephemeral key = RSA key transport
      cipher=$(printf '%s\n' "$def_out" | sed -nE 's/.*Cipher is ([^ ]+).*/\1/p' | head -1)
      case "$cipher" in ECDHE*|DHE*|EDH*|"") group="-" ;; *) group="none (RSA key transport, $cipher)" ;; esac
    fi

    printf '%s\n' "$def_out" > "$T/sent.txt"
    ns=$(split_pem "$T/sent.txt" "$T/s")
    : > "$T/sent.tsv"; i=1
    while [ "$i" -le "$ns" ]; do certrow "$T/s.$i.pem" >> "$T/sent.tsv"; i=$((i + 1)); done
    ltext=$("$O" x509 -in "$T/s.1.pem" -noout -text 2>/dev/null)
    csig=$(printf '%s\n' "$ltext" | sed -n 's/^ *Signature Algorithm: //p' | head -1)
    ckey=$(printf '%s\n' "$ltext" | sed -n 's/^ *Public Key Algorithm: //p' | head -1)
    cbits=$(printf '%s\n' "$ltext" | sed -nE "s/^ *Public-Key: \(([0-9]+) bit.*/\1 bit/p" | head -1)
    ckey="$ckey${cbits:+ $cbits}"
    nafter=$("$O" x509 -in "$T/s.1.pem" -noout -enddate -dateopt iso_8601 2>/dev/null | sed 's/^notAfter=//')

    # ---------- 5. chain: follow issuer hashes; trust store first (OpenSSL's trusted-first) ----------
    : > "$T/elems.tsv"                       # KEY<TAB>notAfter<TAB>name<TAB>note
    IFS="$TAB" read -r sh ih ski aki k na nm < "$T/sent.tsv"
    first=1; depth=0; src=sent
    while :; do
      note=""
      [ "$src" = store ] && note=store
      selfsig=""; if [ "$sh" = "$ih" ] && { [ "$aki" = - ] || [ "$aki" = "$ski" ]; }; then selfsig=1; fi
      if [ -n "$selfsig" ] && [ "$src" = sent ]; then note=$([ -n "$first" ] && echo "self-signed" || echo "self-signed, not in store"); fi
      if [ -n "$first" ]; then printf '%s\t%s\tleaf\t%s\n' "$k" "$na" "$note" >> "$T/elems.tsv"
      else printf '%s\t%s\t%s\t%s\n' "$k" "$na" "$nm" "$note" >> "$T/elems.tsv"; fi
      first=""
      [ "$src" = store ] || [ -n "$selfsig" ] || [ "$depth" -ge 8 ] && break
      row=$(find_issuer "$ih" "$aki" "" "$STORE"); src=store
      [ -z "$row" ] && { row=$(find_issuer "$ih" "$aki" "$sh/$ski" "$T/sent.tsv"); src=sent; }
      if [ -z "$row" ]; then printf '?\t?\tissuer not found\t\n' >> "$T/elems.tsv"; break; fi
      IFS="$TAB" read -r sh ih ski aki k na nm <<< "$row"
      depth=$((depth + 1))
    done
    chain=$(awk -F'\t' '
      { item = ($3 == "issuer not found") ? "?(issuer not found)" : $3 ":" $1 "(" $2 (($4 != "") ? "," $4 : "") ")"
        s = s (NR > 1 ? " < " : "") item }
      END { print s }' "$T/elems.tsv")
    chain_pq=$(awk -F'\t' '
      $3 == "issuer not found" { next }
      { k = toupper($1)
        if (k ~ /^(ML-DSA|MLDSA|SLH-DSA|SLHDSA|LMS|HSS|XMSS)/) pq++
        else if (k ~ /^(RSA|EC-|ED25519|ED448|DSA)/) cl++
        else un++ }
      END { if (pq && !cl && !un) print "yes"; else if (pq) print "partial"; else if (cl && !un) print "no"; else if (cl) print "no (+unknown)"; else print "-" }' "$T/elems.tsv")
    vr=$(printf '%s\n' "$def_out" | sed -n 's/^ *Verify return code: //p' | tail -1)
  else
    vr="no certificate received (connection error)"   # a reset prints "0 (ok)" with NO certificate
  fi

  case "$proto" in SSLv*|TLSv1|TLSv1.1) legacy=1 ;; esac   # a local config that allows old TLS by default
  if [ -n "$legacy" ]; then verdict=LEGACY-TLS
  elif has_cert "$def_out"; then
    case "$group" in *MLKEM*) verdict=PQ ;; *) if [ "$pq" != none ]; then verdict=PQ-CAPABLE; else verdict=CLASSICAL; fi ;; esac
  elif [ "$pq" != none ]; then verdict=PQ-CAPABLE; vr="default handshake failed after retries; PQ-only handshake worked"
  else verdict=UNREACHABLE
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$label" "$pq" "${proto:--}" "${group:--}" "${csig:--}" "${ckey:--}" "${vr:--}" "${nafter:--}" "$chain" "$chain_pq" "$legacy_accepted" "$verdict"
done
