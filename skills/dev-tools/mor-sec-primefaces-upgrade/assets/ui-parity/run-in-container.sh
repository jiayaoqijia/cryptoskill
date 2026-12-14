#!/usr/bin/env bash
# Run the parity suite in the pinned Playwright image, so the baseline run and every later run
# use the identical browser build and fonts. Screenshots taken outside this image are not comparable.
#
#   PARITY_BASE_URL=http://localhost:8080/myapp ./run-in-container.sh                      # compare
#   PARITY_BASE_URL=http://localhost:8080/myapp ./run-in-container.sh --update-snapshots   # BASELINE ONLY, original app
#
# --network host lets the container reach an app on localhost (Linux). On macOS/Windows Docker,
# use http://host.docker.internal:<port>/... as PARITY_BASE_URL instead.
# On SELinux hosts (Fedora/RHEL) set VOLUME_OPTS=:Z.
set -euo pipefail
cd "$(dirname "$0")"
: "${PARITY_BASE_URL:?set PARITY_BASE_URL, e.g. http://localhost:8080/myapp}"

for arg in "$@"; do
  if [[ "$arg" == --update-snapshots* || "$arg" == -u ]] && [[ "${PARITY_ALLOW_BASELINE:-}" != "1" ]]; then
    echo "Refusing to rewrite baselines. Baselines are captured once, from the ORIGINAL app." >&2
    echo "If this really is the baseline capture, re-run with PARITY_ALLOW_BASELINE=1." >&2
    exit 2
  fi
done

ENGINE=$(command -v podman || command -v docker || true)
[[ -n "$ENGINE" ]] || { echo "podman or docker is required" >&2; exit 1; }
IMAGE=mcr.microsoft.com/playwright:v1.65.1-noble

exec "$ENGINE" run --rm --network host --ipc host \
  -e PARITY_BASE_URL -e PARITY_AUTH -e PARITY_USER -e PARITY_PASSWORD -e PARITY_LOGIN_PATH -e CI=1 \
  -v "$PWD:/work${VOLUME_OPTS:-}" -w /work "$IMAGE" \
  bash -c 'npm ci --no-audit --no-fund >/dev/null && npx playwright test "$@"' _ "$@"
