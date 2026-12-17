#!/usr/bin/env bash
# Viper402 - one-command Cloudflare Workers deploy.
# Usage: ./deploy-cf.sh            (interactive)
#        SOLANA_RPC_URL=<url> SOLANA_PAY_TO=<addr> ./deploy-cf.sh --yes
# Needs: Node 22+, CLOUDFLARE_API_TOKEN (or "npx wrangler login").
# Set CLOUDFLARE_ACCOUNT_ID too if your token can access more than one Cloudflare account.
# Workers Free plan is enough (SQLite Durable Objects). This script never changes plan/billing.
set -euo pipefail
cd "$(dirname "$0")"

YES=0; [[ "${1:-}" == "--yes" ]] && YES=1
BASE58='^[1-9A-HJ-NP-Za-km-z]{32,44}$'
PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-https://api.viper402.dev}"

command -v node >/dev/null || { echo "Node.js 22+ is required"; exit 1; }
NODE_MAJOR=$(node -p 'process.versions.node.split(".")[0]')
(( NODE_MAJOR >= 22 )) || { echo "Node.js 22+ required (found $(node -v))"; exit 1; }

echo "==> Installing dependencies"
if [[ -f package-lock.json ]]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi

echo "==> Type-checking"
npx tsc --noEmit -p tsconfig.json

# Cloudflare auth comes from CLOUDFLARE_API_TOKEN (never printed) or "npx wrangler login".
# The target account is picked from CLOUDFLARE_ACCOUNT_ID if set, otherwise by Wrangler.

echo "==> Checking Cloudflare auth"
if ! npx wrangler whoami >/dev/null 2>&1; then
  echo "Not logged in. Run: npx wrangler login   (or export CLOUDFLARE_API_TOKEN)"; exit 1
fi

# --- SOLANA_RPC_URL (primary RPC secret, hidden input, never echoed) ---
if [[ -z "${SOLANA_RPC_URL:-}" && $YES -eq 0 ]]; then
  read -r -s -p "Solana RPC URL, e.g. Alchemy/QuickNode/Shyft/Helius (hidden, Enter to keep existing / skip): " SOLANA_RPC_URL; echo
fi
if [[ -n "${SOLANA_RPC_URL:-}" ]]; then
  [[ "$SOLANA_RPC_URL" =~ ^https:// ]] || { echo "SOLANA_RPC_URL must start with https://"; exit 1; }
  printf '%s' "$SOLANA_RPC_URL" | npx wrangler secret put SOLANA_RPC_URL >/dev/null
  echo "    SOLANA_RPC_URL secret set"
fi
unset SOLANA_RPC_URL

# --- HELIUS_API_KEY (optional upgrade; used only if no SOLANA_RPC_URL is set) ---
if [[ -z "${HELIUS_API_KEY:-}" && $YES -eq 0 ]]; then
  read -r -s -p "Optional Helius API key (hidden, Enter to skip): " HELIUS_API_KEY; echo
fi
if [[ -n "${HELIUS_API_KEY:-}" ]]; then
  printf '%s' "$HELIUS_API_KEY" | npx wrangler secret put HELIUS_API_KEY >/dev/null
  echo "    HELIUS_API_KEY secret set"
fi
unset HELIUS_API_KEY

# --- optional JUPITER_API_KEY ---
if [[ -n "${JUPITER_API_KEY:-}" ]]; then
  printf '%s' "$JUPITER_API_KEY" | npx wrangler secret put JUPITER_API_KEY >/dev/null
  echo "    JUPITER_API_KEY secret set"
fi
unset JUPITER_API_KEY

# --- SOLANA_PAY_TO (public address only, deployed as a plain var) ---
if [[ -z "${SOLANA_PAY_TO:-}" && $YES -eq 0 ]]; then
  read -r -p "Public Solana USDC treasury address SOLANA_PAY_TO [3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF] (blank = keep default, 'none' = free-tier only): " SOLANA_PAY_TO
  if [[ -z "$SOLANA_PAY_TO" ]]; then SOLANA_PAY_TO="3ZgozBEjwvHKdDQPvZicG9Nwzr64iamB6iaZzmm3wfpF"; fi
  if [[ "$SOLANA_PAY_TO" == "none" ]]; then SOLANA_PAY_TO=""; fi
fi
VAR_ARGS=(--var "PUBLIC_BASE_URL:$PUBLIC_BASE_URL")
if [[ -n "${SOLANA_PAY_TO:-}" ]]; then
  [[ "$SOLANA_PAY_TO" =~ $BASE58 ]] || { echo "SOLANA_PAY_TO is not a valid base58 address"; exit 1; }
  VAR_ARGS+=(--var "SOLANA_PAY_TO:$SOLANA_PAY_TO")
fi

if [[ $YES -eq 0 ]]; then
  read -r -p "Deploy Viper402 to Cloudflare Workers now? [y/N] " ok
  [[ "$ok" =~ ^[Yy]$ ]] || { echo "Aborted."; exit 0; }
fi

echo "==> Deploying"
OUT=$(npx wrangler deploy "${VAR_ARGS[@]}" 2>&1 | tee /dev/stderr)
WORKERS_URL=$(grep -Eo 'https://[a-zA-Z0-9.-]+\.workers\.dev' <<<"$OUT" | head -1 || true)

check() { curl -fsS --max-time 5 "$1/health" >/dev/null 2>&1; }
URL=""
for i in {1..10}; do
  if check "$PUBLIC_BASE_URL"; then URL="$PUBLIC_BASE_URL"; break; fi
  if [[ -n "$WORKERS_URL" ]] && check "$WORKERS_URL"; then URL="$WORKERS_URL"; fi
  sleep 2
done
if [[ -z "$URL" ]]; then
  echo "Deployed, but /health did not answer yet. Check: npx wrangler tail"; exit 0
fi
[[ "$URL" != "$PUBLIC_BASE_URL" ]] && echo "NOTE: $PUBLIC_BASE_URL is not answering yet (add viper402.dev to Cloudflare and enable the custom-domain route in wrangler.jsonc). Using $URL."

cat <<EOF

Viper402 is live:
  Health:     $URL/health
  Discovery:  $URL/.well-known/x402
  Preflight:  POST $URL/v1/preflight        (\$0.01 USDC)
  Safe swap:  POST $URL/v1/build-safe-swap  (\$0.015 USDC)

Listing:
  x402scan:     https://www.x402scan.com  (register $URL/.well-known/x402)
  PayAI Bazaar: indexed via the facilitator (https://facilitator.payai.network) after the first settled payment
MCP:
  VIPER402_API_URL=$URL npx -y viper402-mcp
EOF
