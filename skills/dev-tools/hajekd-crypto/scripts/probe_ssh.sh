#!/usr/bin/env bash
# probe_ssh.sh [user@]host[:port] | [user@][IPv6]:port  [...]
#
# Measures SSH key exchange (KEX) three ways — never inferred from versions:
#   CLIENT_FIRST   first KexAlgorithms entry THIS machine's effective config offers for the host
#                  (`ssh -G`). SSH picks the first CLIENT algorithm the server also supports, so a
#                  classical entry first (macOS /etc/ssh/crypto.conf puts ecdh-sha2-nistp256 first)
#                  means classical KEX even against a PQ-capable server.
#   SERVER_PQ      offer ONLY the PQ KEX methods the local ssh knows (mlkem768x25519-sha256,
#                  sntrup761x25519-sha512 and its pre-9.9 name sntrup761x25519-sha512@openssh.com):
#                  what the server picks, "none" if it supports none, "unreachable" if no answer.
#   NEGOTIATED     what a normal connection with the effective config negotiates today.
# No credentials are sent: PreferredAuthentications=none, BatchMode, throwaway known_hosts. Without
# user@ the probe logs in as "probe", so your local login name is not disclosed to the probed host.
# VERDICT: PQ (negotiated is PQ) | FIXABLE-CLIENT (server supports PQ, client config prevents it) |
#          CLASSICAL-SERVER (server offers no PQ KEX) | INCOMPLETE (one of the two probes kept failing —
#          no guess) | UNREACHABLE. Connection sharing, forwarding and LocalCommand are switched off so
#          every probe performs a fresh key exchange and nothing runs locally or remotely.
# Exit: 0 ok, 2 bad usage, 3 the local ssh knows no PQ KEX method (OpenSSH < 8.5 — cannot measure).
set -u
[ $# -ge 1 ] || { echo "usage: $0 [user@]host[:port] ..." >&2; exit 2; }
if command -v timeout >/dev/null 2>&1; then to() { timeout "$@"; }
elif command -v gtimeout >/dev/null 2>&1; then to() { gtimeout "$@"; }
elif command -v perl >/dev/null 2>&1; then to() { perl -e 'alarm shift; exec @ARGV' "$@"; }
else to() { shift; "$@"; }; echo "# warning: no timeout/gtimeout/perl — a hung server will hang this probe" >&2
fi
clean() { printf '%s' "$1" | LC_ALL=C tr -d '\000-\037\177'; }   # never echo control characters
is_pq() { case "$1" in mlkem*|sntrup*) return 0 ;; *) return 1 ;; esac; }

# The PQ methods THIS ssh supports — an unknown name makes ssh refuse the whole -o KexAlgorithms list.
known=$(ssh -Q kex 2>/dev/null)
PQ=""
for m in mlkem768x25519-sha256 sntrup761x25519-sha512 sntrup761x25519-sha512@openssh.com; do
  printf '%s\n' "$known" | grep -qx "$m" && PQ="${PQ:+$PQ,}$m"
done
[ -n "$PQ" ] || { echo "ERROR: local ssh ($(ssh -V 2>&1)) supports no PQ key exchange; need OpenSSH >= 8.5 (>= 9.9 for ML-KEM)" >&2; exit 3; }
echo "# ssh: $(ssh -V 2>&1); PQ methods offered in SERVER_PQ: $PQ" >&2

printf 'TARGET\tCLIENT_FIRST\tSERVER_PQ\tNEGOTIATED\tVERDICT\n'
for t in "$@"; do
  user=""; rest=$t
  case "$t" in *@*) user=${t%%@*}; rest=${t#*@} ;; esac
  port=""
  case "$rest" in
    \[*\]:*) host=${rest%%]*}; host=${host#[}; port=${rest##*]:} ;;
    \[*\])   host=${rest#[}; host=${host%]} ;;
    *:*:*)   host=$rest ;;                                  # bare IPv6
    *:*)     host=${rest%:*}; port=${rest##*:} ;;
    *)       host=$rest ;;
  esac
  # never let a target become an ssh option (-F, -o ProxyCommand=...): each part validated on its own
  bad=""
  case "$user" in -*|*[!A-Za-z0-9._-]*) bad=1 ;; esac
  case "$host" in ""|-*|*[!A-Za-z0-9.:_-]*) bad=1 ;; esac
  case "$port" in *[!0-9]*) bad=1 ;; esac
  if [ -n "$bad" ]; then printf '%s\t-\t-\t-\tUNREACHABLE (invalid target)\n' "$(clean "$t")"; continue; fi
  args=(-l "${user:-probe}"); [ -n "$port" ] && args+=(-p "$port")
  common=(-vv -o BatchMode=yes -o PreferredAuthentications=none -o ConnectTimeout=8
          -o UserKnownHostsFile=/dev/null -o StrictHostKeyChecking=no -o LogLevel=DEBUG2
          -o ControlMaster=no -o ControlPath=none -o ClearAllForwardings=yes -o ForwardAgent=no
          -o ForwardX11=no -o PermitLocalCommand=no -o RequestTTY=no)

  client_first=$(ssh -G "${args[@]}" -- "$host" 2>/dev/null | tr -d '\r' | awk '/^kexalgorithms /{split($2,a,","); print a[1]}')
  # tail -1: with ProxyJump the jump host's KEX is logged first, the target's last
  # ssh debug lines end in \r\n on a terminal-less run: strip CR or every comparison below fails.
  # tail -1: with ProxyJump the jump host's KEX is logged first, the target's last.
  probe_pq() {
    local out v
    out=$(to 15 ssh "${common[@]}" "${args[@]}" -o KexAlgorithms="$PQ" -- "$host" true 2>&1 | tr -d '\r')
    v=$(printf '%s\n' "$out" | sed -n 's/.*kex: algorithm: //p' | tail -1)
    if [ -z "$v" ] || [ "$v" = "(no match)" ]; then
      if printf '%s\n' "$out" | grep -qE 'no matching key exchange|kex: algorithm: \(no match\)'; then v=none; else v=unreachable; fi
    fi
    printf '%s' "$v"
  }
  probe_neg() {
    local v
    v=$(to 15 ssh "${common[@]}" "${args[@]}" -- "$host" true 2>&1 | tr -d '\r' | sed -n 's/.*kex: algorithm: //p' | tail -1)
    [ "$v" = "(no match)" ] && v=""
    printf '%s' "$v"
  }
  server_pq=$(probe_pq); neg=$(probe_neg)
  # one probe answered and the other did not: retry once each, then say INCOMPLETE rather than guess
  [ "$server_pq" = unreachable ] && [ -n "$neg" ] && { sleep 1; server_pq=$(probe_pq); }
  [ -z "$neg" ] && [ "$server_pq" != unreachable ] && { sleep 1; neg=$(probe_neg); }

  if [ "$server_pq" = unreachable ] && [ -z "$neg" ]; then verdict=UNREACHABLE
  elif is_pq "${neg:-x}"; then verdict=PQ
  elif [ "$server_pq" = unreachable ] || [ -z "$neg" ]; then verdict=INCOMPLETE
  elif is_pq "$server_pq"; then verdict=FIXABLE-CLIENT
  else verdict=CLASSICAL-SERVER
  fi
  printf '%s\t%s\t%s\t%s\t%s\n' "$(clean "$t")" "${client_first:--}" "$server_pq" "${neg:--}" "$verdict"
done
