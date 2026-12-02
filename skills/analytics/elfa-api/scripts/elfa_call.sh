#!/usr/bin/env bash
# elfa_call.sh — Make authenticated Elfa API calls from the command line.
#
# Authenticates with ELFA_API_KEY from the environment.
#
# Usage:
#   ./elfa_call.sh <endpoint> [options]
#
# Examples:
#   ./elfa_call.sh /v2/ping   # no auth required
#   ./elfa_call.sh /v3/events -q "from=$(( $(date +%s) - 86400 ))&limit=10"
#   ./elfa_call.sh /v2/aggregations/trending-tokens -q 'timeWindow=24h&pageSize=10'
#   ./elfa_call.sh /v2/data/top-mentions -q 'ticker=$SOL&timeWindow=24h'
#   ./elfa_call.sh /v2/chat -d '{"message":"What is trending?","analysisType":"chat"}'

set -euo pipefail

BASE_URL="https://api.elfa.ai"

usage() {
  cat <<'EOF'
elfa_call.sh — Make authenticated Elfa API calls from the command line.

Authenticates with ELFA_API_KEY from the environment.

Usage:
  ./elfa_call.sh <endpoint> [options]

Options:
  -q, --query <params>        Query string (e.g. 'timeWindow=24h&pageSize=10')
  -X, --method <METHOD>       HTTP method (default: GET, auto-set to POST with -d)
  -d, --data <json>           Request body (JSON). Implies -X POST unless -X is given.
  -h, --help                  Show this help

Auto endpoints:
  All /v2/auto/* routes authenticate with x-elfa-api-key alone.

  Cancel and delete are distinct operations:
    - POST /cancel: only on active queries (returns 409 if terminal)
    - DELETE: only on terminal queries — triggered/expired/cancelled/failed
      (returns 409 if active; you must cancel first)

Examples:
  # Start with events: the last day, then one asset (from in unix seconds)
  ./elfa_call.sh /v3/events -q "from=$(( $(date +%s) - 86400 ))&limit=10"
  ./elfa_call.sh /v3/entities -q 'q=btc&entityType=token&limit=1'
  ./elfa_call.sh /v3/events -q "entityIds=<id>&from=$(( $(date +%s) - 86400 ))&limit=10"

  # v2 (reads ELFA_API_KEY from env)
  ./elfa_call.sh /v2/ping
  ./elfa_call.sh /v2/aggregations/trending-tokens -q 'timeWindow=24h&pageSize=10'
  ./elfa_call.sh /v2/chat -d '{"message":"What is trending?","analysisType":"chat"}'

  # Verify: check one claim, 1 credit
  ./elfa_call.sh /v3/verify -d '{"statement":"Binance will list HYPE for spot trading."}'

  # Monitors: 2 credits per started hour live; delete when done
  ./elfa_call.sh /v3/monitors -d '{"query":"Binance announces it will delist a token","webhookUrl":"https://example.com/elfa-webhook"}'
  ./elfa_call.sh /v3/monitors
  ./elfa_call.sh /v3/monitors/<id>/events -q 'limit=100'
  ./elfa_call.sh /v3/monitors/<id> -X PATCH -d '{"query":"Binance announces a token delisting"}'
  ./elfa_call.sh /v3/monitors/<id> -X DELETE

  # Auto: validate a query
  ./elfa_call.sh /v2/auto/queries/validate -d '{"query":{...}}'

  # Auto: validate a stored draft
  ./elfa_call.sh /v2/auto/queries/drafts/d_123/validate -X POST

  # Auto: Builder Chat (produces drafts only)
  ./elfa_call.sh /v2/auto/chat -d '{"message":"Alert me when BTC breaks 100k"}'

  # Auto: create a query with notification action
  ./elfa_call.sh /v2/auto/queries -d '{"query":{"actions":[{"type":"notify",...}],...}}'

  # Auto: cancel an active query
  ./elfa_call.sh /v2/auto/queries/q_123/cancel -X POST

  # Auto: delete a terminal query
  ./elfa_call.sh /v2/auto/queries/q_123 -X DELETE  # only after status is terminal

  # Auto: upsert a draft
  ./elfa_call.sh /v2/auto/queries/drafts -d '{"query":{...}}'

  # Auto: convert a draft to active query
  ./elfa_call.sh /v2/auto/queries/drafts/d_123/convert -X POST

  # Auto: list executions
  ./elfa_call.sh /v2/auto/executions
EOF
  exit 0
}

die() { echo "error: $1" >&2; exit 1; }

# Format JSON — prefer jq, fall back to python3
fmt_json() {
  if command -v jq &>/dev/null; then
    jq .
  elif command -v python3 &>/dev/null; then
    python3 -m json.tool
  else
    cat
  fi
}

# Parse arguments
METHOD="GET"
METHOD_SET=false
QUERY=""
BODY=""

[[ $# -eq 0 ]] && usage
[[ "$1" == "-h" || "$1" == "--help" ]] && usage

ENDPOINT="$1"; shift

while [[ $# -gt 0 ]]; do
  case "$1" in
    -X|--method)        [[ $# -lt 2 ]] && die "-X requires a value"; METHOD="$2"; METHOD_SET=true; shift 2 ;;
    -q|--query)         [[ $# -lt 2 ]] && die "-q requires a value"; QUERY="$2"; shift 2 ;;
    -d|--data)          [[ $# -lt 2 ]] && die "-d requires a value"; BODY="$2"; [[ "$METHOD_SET" == true ]] || METHOD="POST"; shift 2 ;;
    -h|--help)          usage ;;
    *)                  die "unknown option: $1" ;;
  esac
done

# Normalize method to uppercase (use tr for bash 3.x / macOS compat)
METHOD=$(printf '%s' "$METHOD" | tr '[:lower:]' '[:upper:]')

# Validate
[[ "$ENDPOINT" == /* ]] || die "endpoint must start with / (e.g. /v2/ping)"

[[ -z "${ELFA_API_KEY:-}" ]] && die "ELFA_API_KEY is not set. Get a key at https://go.elfa.ai/claude-skills"

# Build URL
URL="${BASE_URL}${ENDPOINT}"
[[ -n "$QUERY" ]] && URL="${URL}?${QUERY}"

# Build curl args
CURL_ARGS=(-s --fail-with-body --max-time 30 -X "$METHOD")

CURL_ARGS+=(-H "x-elfa-api-key: ${ELFA_API_KEY}")

if [[ -n "$BODY" ]]; then
  CURL_ARGS+=(-H "Content-Type: application/json" -d "$BODY")
fi

# Execute
HTTP_BODY=$(curl "${CURL_ARGS[@]}" -w '\n%{http_code}' "$URL") || true

HTTP_CODE=$(echo "$HTTP_BODY" | tail -n1)
RESPONSE=$(echo "$HTTP_BODY" | sed '$d')

if [[ "$HTTP_CODE" -ge 200 && "$HTTP_CODE" -lt 300 ]] 2>/dev/null; then
  echo "$RESPONSE" | fmt_json
else
  echo "HTTP $HTTP_CODE" >&2
  echo "$RESPONSE" | fmt_json >&2
  exit 1
fi
