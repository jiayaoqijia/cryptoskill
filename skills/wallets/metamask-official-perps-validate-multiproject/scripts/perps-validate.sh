#!/usr/bin/env bash
#
# perps-validate.sh — deterministic helper for validating a Core
# @metamask/perps-controller change inside a client checkout (Mobile or
# Extension) via yalc.
#
# Direction is always: a CLIENT validates a CORE controller change.
#   owner  = the Core checkout that holds the perps-controller change
#   client = the Mobile/Extension checkout that consumes it
#
# Run subcommands in this order:
#   1. prestate <client-dir> [client-dir...]   # snapshot before touching anything
#   2. build    <core-dir> [--full]            # build the package (freshness gate)
#   3. push     <core-dir> <client-dir> [...]  # yalc publish + push into clients
#   4. verify   <client-dir>                   # confirm version + new symbols landed
#   5. restore  <client-dir> [client-dir...]   # put the client back to its snapshot
#
# Helper subcommands:
#   resolve-node [dir]                         # print the resolved node binary
#   resolve-yalc                               # print the resolved yalc invocation
#   doctor <core-dir> <client-dir>             # quick environment sanity check
#
# Design goals:
#   - No assumption about the Node manager (asdf / nvm / fnm / volta / brew / none).
#   - Resilient to .nvmrc aliases such as `lts/*` and broken version-manager shims.
#   - No hardcoded paths. Everything is derived or passed in.
#   - Pre-state aware: if a client was ALREADY on a yalc link, restore brings
#     that exact link back instead of nuking the user's dev setup.
#
# Env overrides:
#   NODE_BIN   explicit node executable path. Skips .nvmrc / auto Node resolution.
#   YALC_BIN   explicit yalc invocation (e.g. "/opt/homebrew/bin/yalc"
#              or "node /path/to/yalc/src/yalc.js"). Skips auto-resolution.
#   PKG        package name (default: @metamask/perps-controller)
#   STATE_DIR  where snapshots live (default: <client>/tmp/.perps-validate)

set -euo pipefail

PKG="${PKG:-@metamask/perps-controller}"
# perps-controller lives at packages/<leaf> in the Core monorepo.
PKG_LEAF="${PKG##*/}"          # perps-controller
PKG_SCOPE="${PKG%/*}"         # @metamask

# ---------------------------------------------------------------------------
# Node / .nvmrc resolution
#
# Core's .nvmrc uses `lts/*` (an alias, not a literal semver). Version-manager
# shims (e.g. asdf) or naive string checks can fail on `lts/*`, while `nvm`
# resolves aliases to a concrete version. We resolve concrete node executables
# without sourcing nvm.sh into this strict-mode shell, and fall back gracefully
# to a working node on PATH (or a real installed node if PATH holds a broken
# shim).
# ---------------------------------------------------------------------------
_looks_like_version() { printf '%s' "$1" | grep -Eq '^[0-9]+\.[0-9]+'; }

_node_version_of() {
  local bin="${1:-}"
  [ -n "$bin" ] && [ -x "$bin" ] || return 1
  local raw
  raw="$("$bin" -v 2>/dev/null | head -n 1 | tr -d '\r' || true)"
  local norm="${raw#v}"
  _looks_like_version "$norm" || return 1
  printf 'v%s' "$norm"
}

_read_nvmrc() {
  local dir="${1:-}"
  [ -n "$dir" ] || return 1
  local rcfile=""
  if [ -f "$dir/.nvmrc" ]; then
    rcfile="$dir/.nvmrc"
  elif [ -f "$dir/.node-version" ]; then
    rcfile="$dir/.node-version"
  else
    return 1
  fi
  local line
  while IFS= read -r line || [ -n "$line" ]; do
    line="$(printf '%s' "$line" | tr -d '\r' | sed -E 's/#.*$//; s/^[[:space:]]+//; s/[[:space:]]+$//')"
    if [ -n "$line" ]; then
      printf '%s' "$line"
      return 0
    fi
  done < "$rcfile"
  return 1
}

_is_nvmrc_alias() {
  ! printf '%s' "${1:-}" | grep -Eq '^v?[0-9]+(\.[0-9]+)*$'
}

_version_matches_spec() {
  local ver="${1#v}"
  local spec="${2#v}"
  [ "$ver" = "$spec" ] && return 0
  case "$ver" in
    "${spec}."*) return 0 ;;
    *) return 1 ;;
  esac
}

# Reads candidate node executable paths on stdin and prints the highest working
# semver node path. Uses pure bash padded keys for macOS/Linux portability.
_pick_highest_node() {
  local best="" best_key="" cand ver norm key maj min pat
  while IFS= read -r cand; do
    [ -n "$cand" ] && [ -x "$cand" ] || continue
    ver="$(_node_version_of "$cand" || true)"
    [ -n "$ver" ] || continue
    norm="${ver#v}"
    IFS='.' read -r maj min pat _ <<<"$norm"
    pat="${pat%%-*}"
    maj="${maj:-0}"; min="${min:-0}"; pat="${pat:-0}"
    case "$maj$min$pat" in
      ''|*[!0-9]*) continue ;;
    esac
    printf -v key '%06d.%06d.%06d' "$((10#$maj))" "$((10#$min))" "$((10#$pat))"
    if [ -z "$best_key" ] || [[ "$key" > "$best_key" ]]; then
      best_key="$key"
      best="$cand"
    fi
  done
  [ -n "$best" ] && printf '%s' "$best"
}

_resolve_nvm_alias_file() {
  local nvm_dir="$1" cur="$2" depth=0 next
  while [ "$depth" -lt 8 ]; do
    # Quote "$cur" so aliases like `lts/*` match the literal alias file and never glob.
    if [ -f "$nvm_dir/alias/$cur" ]; then
      next="$(tr -d '\r' < "$nvm_dir/alias/$cur" | head -n 1 | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//')"
      [ -n "$next" ] || break
      cur="$next"
      depth=$((depth + 1))
    else
      break
    fi
  done
  printf '%s' "$cur"
}

_find_installed_node_for_version() {
  local spec="${1#v}"
  local nvm_dir="${NVM_DIR:-$HOME/.nvm}"
  local cand
  {
    for cand in \
      "$nvm_dir"/versions/node/v"$spec"/bin/node \
      "$nvm_dir"/versions/node/v"$spec".*/bin/node \
      "$HOME"/.asdf/installs/nodejs/"$spec"/bin/node \
      "$HOME"/.asdf/installs/nodejs/"$spec".*/bin/node \
      "$HOME"/.volta/tools/image/node/"$spec"/bin/node \
      "$HOME"/.volta/tools/image/node/"$spec".*/bin/node \
      "$HOME"/.fnm/node-versions/v"$spec"/installation/bin/node \
      "$HOME"/.fnm/node-versions/v"$spec".*/installation/bin/node ; do
      [ -x "$cand" ] && printf '%s\n' "$cand"
    done
  } | _pick_highest_node
}

_manager_which_node() {
  local spec="$1"
  local nvm_dir="${NVM_DIR:-$HOME/.nvm}"
  local cand=""

  # 1. nvm (isolated subshell so nvm.sh cannot trip set -euo pipefail)
  if [ -s "$nvm_dir/nvm.sh" ]; then
    cand="$(bash -c '
      export NVM_DIR="$1"
      # shellcheck disable=SC1091
      . "$NVM_DIR/nvm.sh" --no-use >/dev/null 2>&1 || exit 1
      nvm which "$2" 2>/dev/null | tail -n 1
    ' _ "$nvm_dir" "$spec" 2>/dev/null || true)"
    if [ -n "$cand" ] && [ -x "$cand" ] && _node_version_of "$cand" >/dev/null; then
      printf '%s' "$cand"
      return 0
    fi
  fi

  # 2. nvm alias files directly (handles lts/* -> lts/<codename> -> vX.Y.Z even without nvm.sh)
  if [ -d "$nvm_dir/alias" ]; then
    local resolved
    resolved="$(_resolve_nvm_alias_file "$nvm_dir" "$spec")"
    if [ -n "$resolved" ] && ! _is_nvmrc_alias "$resolved"; then
      cand="$(_find_installed_node_for_version "$resolved" || true)"
      if [ -n "$cand" ]; then
        printf '%s' "$cand"
        return 0
      fi
    fi
  fi

  # 3. fnm (supports lts/* and concrete versions)
  if command -v fnm >/dev/null 2>&1; then
    cand="$(fnm exec --using="$spec" -- which node 2>/dev/null | tail -n 1 || true)"
    if [ -n "$cand" ] && [ -x "$cand" ] && _node_version_of "$cand" >/dev/null; then
      printf '%s' "$cand"
      return 0
    fi
  fi

  return 1
}

_find_any_working_node() {
  local path_node
  path_node="$(command -v node 2>/dev/null || true)"
  if [ -n "$path_node" ] && _node_version_of "$path_node" >/dev/null; then
    printf '%s' "$path_node"
    return 0
  fi

  local nvm_dir="${NVM_DIR:-$HOME/.nvm}"
  local cand
  cand="$({
    for cand in \
      /opt/homebrew/bin/node \
      /usr/local/bin/node \
      "$nvm_dir"/versions/node/*/bin/node \
      "$HOME"/.asdf/installs/nodejs/*/bin/node \
      "$HOME"/.volta/tools/image/node/*/bin/node \
      "$HOME"/.fnm/node-versions/*/installation/bin/node ; do
      [ -x "$cand" ] && printf '%s\n' "$cand"
    done
  } | _pick_highest_node)"
  [ -n "$cand" ] && { printf '%s' "$cand"; return 0; }
  return 1
}

resolve_node() {
  local dir="${1:-}"

  if [ -n "${NODE_BIN:-}" ]; then
    if _node_version_of "$NODE_BIN" >/dev/null; then
      printf '%s' "$NODE_BIN"
      return 0
    fi
    echo "ERROR: NODE_BIN='$NODE_BIN' is not a working node executable" >&2
    return 1
  fi

  local path_node path_ver=""
  path_node="$(command -v node 2>/dev/null || true)"
  if [ -n "$path_node" ]; then
    path_ver="$(_node_version_of "$path_node" || true)"
  fi

  local spec=""
  if [ -n "$dir" ]; then
    spec="$(_read_nvmrc "$dir" || true)"
  fi

  if [ -n "$spec" ]; then
    local resolved=""
    if _is_nvmrc_alias "$spec"; then
      # Aliases like `lts/*` or `lts/krypton`: ask nvm/fnm first; if unavailable,
      # keep a working node on PATH instead of tripping on the alias.
      resolved="$(_manager_which_node "$spec" || true)"
      if [ -n "$resolved" ]; then
        printf '%s' "$resolved"
        return 0
      fi
    else
      # Concrete numeric version/prefix (e.g. `24.22.1`, `v26.13.1`, `22`).
      if [ -n "$path_ver" ] && _version_matches_spec "$path_ver" "$spec"; then
        printf '%s' "$path_node"
        return 0
      fi
      resolved="$(_manager_which_node "$spec" || true)"
      if [ -n "$resolved" ]; then
        printf '%s' "$resolved"
        return 0
      fi
      resolved="$(_find_installed_node_for_version "$spec" || true)"
      if [ -n "$resolved" ]; then
        printf '%s' "$resolved"
        return 0
      fi
    fi
  fi

  if [ -n "$path_ver" ]; then
    printf '%s' "$path_node"
    return 0
  fi

  local fallback
  fallback="$(_find_any_working_node || true)"
  if [ -n "$fallback" ]; then
    printf '%s' "$fallback"
    return 0
  fi

  echo "ERROR: no working node found on PATH or standard install locations (set NODE_BIN)" >&2
  return 1
}

_use_dir_node() {
  local dir="$1"
  local nb cur_node
  nb="$(resolve_node "$dir" 2>/dev/null || true)"
  [ -n "$nb" ] || return 0
  cur_node="$(command -v node 2>/dev/null || true)"
  # If PATH already resolves `node` to the chosen binary, leave PATH untouched so
  # we never reorder earlier entries (e.g. a user-installed `yarn` earlier on PATH).
  [ "$cur_node" = "$nb" ] && return 0
  local ndir
  ndir="$(dirname "$nb")"
  case ":$PATH:" in
    ":$ndir:"*) ;;
    *) PATH="$ndir:$PATH"; export PATH ;;
  esac
}

_run_node() {
  local dir="$1"; shift
  local nb
  nb="$(resolve_node "$dir")" || return 1
  "$nb" "$@"
}

# ---------------------------------------------------------------------------
# package.json + semver helpers
# ---------------------------------------------------------------------------
_read_pkg_field() {
  local file="$1" field="$2"
  [ -f "$file" ] || return 1
  _run_node "$(dirname "$file")" -e '
    const fs = require("fs");
    const pkg = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
    const val = pkg[process.argv[2]];
    if (val !== undefined && val !== null) process.stdout.write(String(val));
  ' "$file" "$field" 2>/dev/null
}

_read_dep_from_file() {
  local file="$1" dep="$2"
  [ -f "$file" ] || return 1
  _run_node "$(dirname "$file")" -e '
    const fs = require("fs");
    const pkg = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
    const dep = process.argv[2];
    const val =
      (pkg.dependencies && pkg.dependencies[dep]) ||
      (pkg.devDependencies && pkg.devDependencies[dep]) ||
      (pkg.resolutions && pkg.resolutions[dep]) ||
      "";
    if (val) process.stdout.write(String(val));
  ' "$file" "$dep" 2>/dev/null
}

_read_dep_from_git_head() {
  local client="$1" dep="$2"
  local raw
  raw="$(git -C "$client" show HEAD:package.json 2>/dev/null || true)"
  [ -n "$raw" ] || return 1
  printf '%s' "$raw" | _run_node "$client" -e '
    const fs = require("fs");
    const pkg = JSON.parse(fs.readFileSync(0, "utf8"));
    const dep = process.argv[1];
    const val =
      (pkg.dependencies && pkg.dependencies[dep]) ||
      (pkg.devDependencies && pkg.devDependencies[dep]) ||
      (pkg.resolutions && pkg.resolutions[dep]) ||
      "";
    if (val) process.stdout.write(String(val));
  ' "$dep" 2>/dev/null
}

_is_yalc_spec() {
  case "${1:-}" in
    file:.yalc/*|file:./.yalc/*|link:*) return 0 ;;
    *) return 1 ;;
  esac
}

state_dir() {
  if [ -n "${STATE_DIR:-}" ]; then
    printf '%s' "$STATE_DIR"
  else
    printf '%s/tmp/.perps-validate' "$1"
  fi
}

_client_pinned_version() {
  local client="$1"
  local current=""
  current="$(_read_dep_from_file "$client/package.json" "$PKG" || true)"
  if [ -n "$current" ] && ! _is_yalc_spec "$current"; then
    printf '%s' "$current"
    return 0
  fi

  local sd; sd="$(state_dir "$client")"
  local from_bak=""
  if [ -f "$sd/package.json.bak" ]; then
    from_bak="$(_read_dep_from_file "$sd/package.json.bak" "$PKG" || true)"
    if [ -n "$from_bak" ] && ! _is_yalc_spec "$from_bak"; then
      printf '%s' "$from_bak"
      return 0
    fi
  fi

  local from_head=""
  from_head="$(_read_dep_from_git_head "$client" "$PKG" || true)"
  if [ -n "$from_head" ] && ! _is_yalc_spec "$from_head"; then
    printf '%s' "$from_head"
    return 0
  fi

  if [ -n "$current" ]; then
    printf '%s' "$current"
  else
    printf 'none'
  fi
}

_semver_major() {
  local raw="${1:-}"
  raw="$(printf '%s' "$raw" | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//')"

  # Unwrap Yarn patch: locators such as:
  #   patch:@metamask/perps-controller@npm%3A28.0.0#~/.yarn/patches/...
  case "$raw" in
    patch:*)
      raw="${raw#patch:}"
      raw="${raw%%#*}"
      raw="$(printf '%s' "$raw" | sed -E 's/%3[aA]/:/g; s/%5[eE]/^/g; s/%7[eE]/~/g; s/%3[cC]/</g; s/%3[dD]/=/g; s/%3[eE]/>/g; s/%20/ /g')"
      case "$raw" in
        *@npm:*) raw="npm:${raw#*@npm:}" ;;
        @*/*@*)  raw="${raw##*@}" ;;
        @*)      return 0 ;;
        *@*)     raw="${raw##*@}" ;;
        *)       return 0 ;;
      esac
      ;;
  esac

  # Unwrap npm: alias or protocol specs such as:
  #   npm:@metamask/perps-controller@^25.0.0
  #   npm:other-pkg@~25.1.0
  #   npm:^25.0.0
  case "$raw" in
    npm:*)
      raw="${raw#npm:}"
      case "$raw" in
        @*/*@*) raw="${raw##*@}" ;;
        @*)     return 0 ;;
        *@*)    raw="${raw##*@}" ;;
      esac
      ;;
  esac

  case "$raw" in
    ''|none|MISSING|'*'|latest|next|file:*|link:*|workspace:*) return 0 ;;
  esac
  local cleaned
  cleaned="$(printf '%s' "$raw" | sed -E 's/^[[:space:]]*([~^=<>]+[[:space:]]*)*v?//')"
  if printf '%s' "$cleaned" | grep -Eq '^[0-9]+(\.|$|[[:space:]]|-)'; then
    printf '%s' "$cleaned" | sed -E 's/^([0-9]+).*/\1/'
  fi
}

_warn_if_major_diff() {
  local pinned="${1:-}" target="${2:-}" label="${3:-pushed}"
  local target_major
  target_major="$(_semver_major "$target")"
  [ -n "$target_major" ] || return 0

  # Handle OR ranges like `^26.0.0 || ^28.0.0`: only warn if no branch matches target_major.
  local first_pinned_major="" matched=0 part m
  local remaining="$pinned"
  while [ -n "$remaining" ]; do
    case "$remaining" in
      *'||'*)
        part="${remaining%%||*}"
        remaining="${remaining#*||}"
        ;;
      *)
        part="$remaining"
        remaining=""
        ;;
    esac
    m="$(_semver_major "$part")"
    [ -n "$m" ] || continue
    [ -z "$first_pinned_major" ] && first_pinned_major="$m"
    if [ "$m" = "$target_major" ]; then
      matched=1
      break
    fi
  done

  [ -n "$first_pinned_major" ] || return 0
  if [ "$matched" -eq 0 ]; then
    echo "WARNING: major version mismatch for $PKG — client pinned ${pinned} (major ${first_pinned_major}) vs ${label} ${target} (major ${target_major})."
    echo "         Expect major-jump breaking type/API differences in addition to PR-specific changes."
  fi
}

# ---------------------------------------------------------------------------
# yalc resolution — the single most fragile thing across machines.
#
# A version-manager shim (notably asdf) can SUCCEED with exit 0 yet do nothing,
# printing "No version is set for command yalc". So we never trust exit code
# alone: a working yalc must print a semver to stdout. If the shim is broken we
# fall back to locating yalc's own yalc.js and running it through a real node.
# ---------------------------------------------------------------------------
resolve_yalc() {
  if [ -n "${YALC_BIN:-}" ]; then printf '%s' "$YALC_BIN"; return 0; fi

  # 1. plain yalc on PATH, but only if it actually reports a version.
  #    Use `command yalc` so we hit the real binary, never the run_yalc wrapper.
  if command -v yalc >/dev/null 2>&1; then
    local v; v="$(command yalc --version 2>/dev/null || true)"
    if _looks_like_version "$v"; then printf 'yalc'; return 0; fi
  fi

  # 2. a real working node to run yalc.js with (any working node is fine).
  local node_bin; node_bin="$(resolve_node 2>/dev/null || true)"
  [ -z "$node_bin" ] && { echo "ERROR: no working node on PATH to run yalc" >&2; return 1; }

  # 3. hunt for yalc's entrypoint across the common install layouts.
  local npm_g=""
  if command -v npm >/dev/null 2>&1; then
    npm_g="$(npm root -g 2>/dev/null || true)"
  fi
  local nvm_dir="${NVM_DIR:-$HOME/.nvm}"
  local cand
  for cand in \
    "${npm_g:+$npm_g/yalc/src/yalc.js}" \
    "${npm_g:+$npm_g/yalc/yalc.js}" \
    "$HOME"/.asdf/installs/nodejs/*/lib/node_modules/yalc/src/yalc.js \
    "$nvm_dir"/versions/node/*/lib/node_modules/yalc/src/yalc.js \
    "$HOME"/.volta/tools/image/packages/yalc/lib/node_modules/yalc/src/yalc.js \
    /opt/homebrew/lib/node_modules/yalc/src/yalc.js \
    /usr/local/lib/node_modules/yalc/src/yalc.js ; do
    [ -n "$cand" ] && [ -f "$cand" ] && { printf '%s %s' "$node_bin" "$cand"; return 0; }
  done

  echo "ERROR: could not resolve yalc. Install it (npm i -g yalc) or set YALC_BIN." >&2
  return 1
}

# Run yalc regardless of how it resolved (binary or "node yalc.js").
# NOT named `yalc` on purpose — a function named `yalc` would shadow the real
# binary and make resolve_yalc recurse forever.
# The resolved value is split into an argv array and invoked directly — never
# eval'd — so a value like YALC_BIN="node /path/to/yalc.js" stays two words but
# cannot inject shell. The first token must resolve to a real executable.
run_yalc() {
  local y; y="$(resolve_yalc)" || return 1
  local -a cmd; read -ra cmd <<<"$y"
  command -v "${cmd[0]}" >/dev/null 2>&1 || {
    echo "ERROR: yalc invocation '${cmd[0]}' is not an executable" >&2; return 1; }
  "${cmd[@]}" "$@"
}

# ===========================================================================
cmd_resolve_node() {
  local dir="${1:-}"
  if [ -n "$dir" ]; then
    dir="$(cd "$dir" && pwd)"
  fi
  local nb; nb="$(resolve_node "$dir")" || return 1
  local nv; nv="$(_node_version_of "$nb")"
  local spec=""
  [ -n "$dir" ] && spec="$(_read_nvmrc "$dir" || true)"
  if [ -n "$spec" ]; then
    echo "node => $nb ($nv, .nvmrc=$spec)"
  else
    echo "node => $nb ($nv)"
  fi
}

cmd_resolve_yalc() {
  local y; y="$(resolve_yalc)" || return 1
  echo "yalc => $y"
  run_yalc --version
}

# ---------------------------------------------------------------------------
cmd_prestate() {
  [ "$#" -ge 1 ] || { echo "usage: prestate <client-dir> [client-dir...]" >&2; exit 2; }
  for client in "$@"; do
    client="$(cd "$client" && pwd)"
    local sd; sd="$(state_dir "$client")"; mkdir -p "$sd"
    echo "=== prestate: $client ==="
    git -C "$client" status --short --branch | tee "$sd/git-status.txt" >/dev/null
    cp "$client/package.json" "$sd/package.json.bak" 2>/dev/null || true
    cp "$client/yalc.lock"    "$sd/yalc.lock.bak"    2>/dev/null || true

    local pinned; pinned="$(_client_pinned_version "$client")"
    echo "  client pinned version: $pinned"

    local linkdir="$client/.yalc/$PKG"
    if [ -d "$linkdir" ]; then
      # Client was ALREADY on a yalc link — back it up byte-for-byte so restore
      # reproduces the exact pre-existing dev setup, not a clean registry state.
      echo "mode=PREEXISTING_YALC" > "$sd/mode"
      tar -czf "$sd/yalc-pkg.tgz" -C "$client/.yalc/$PKG_SCOPE" "$PKG_LEAF"
      cat "$linkdir/yalc.sig" 2>/dev/null > "$sd/yalc.sig" || true
      local yalc_ver; yalc_ver="$(_read_pkg_field "$linkdir/package.json" version || echo unknown)"
      echo "  was already yalc-linked: version=$yalc_ver sig=$(cat "$sd/yalc.sig" 2>/dev/null)"
    else
      echo "mode=REGISTRY" > "$sd/mode"
      echo "  no prior yalc link (registry baseline)"
    fi
    echo "  snapshot -> $sd"
  done
}

# ---------------------------------------------------------------------------
# Build the controller package. The package CANNOT build standalone in a fresh
# Core checkout: its referenced packages have no dist yet and tsc fails with
# TS6305. That is expected — the supported fix is a full monorepo build first,
# followed by `yarn workspace @metamask/perps-controller build` so JS output is
# emitted (root `yarn build` in Core may emit only types).
cmd_build() {
  local core="${1:?usage: build <core-dir> [--full]}"; shift || true
  local full=0; [ "${1:-}" = "--full" ] && full=1
  core="$(cd "$core" && pwd)"
  local log="$core/tmp/perps-build.log"; mkdir -p "$core/tmp"

  if [ "$full" -eq 1 ]; then
    echo "=== full monorepo build (nice) — builds all referenced dists/types ==="
    ( cd "$core" && _use_dir_node "$core" && nice -n 10 yarn build ) 2>&1 | tee "$log"
    echo "=== package build: yarn workspace $PKG build (JS + types output) ==="
    ( cd "$core" && _use_dir_node "$core" && yarn workspace "$PKG" build ) 2>&1 | tee -a "$log"
  else
    echo "=== package build: yarn workspace $PKG build ==="
    local rc=0
    ( cd "$core" && _use_dir_node "$core" && yarn workspace "$PKG" build ) 2>&1 | tee "$log" || rc=$?
    if [ "$rc" -ne 0 ]; then
      if grep -q "TS6305" "$log"; then
        echo ""
        echo "BLOCKED: TS6305 — referenced package dists are missing (fresh checkout)."
        echo "Do NOT use 'workspaces foreach -R' (cycle can delete dist)."
        echo "Re-run with --full to build the whole monorepo first:"
        echo "    perps-validate.sh build $core --full"
        exit 3
      fi
      echo "ERROR: yarn workspace $PKG build failed (exit $rc)" >&2
      exit "$rc"
    fi
  fi

  # Freshness gate: prove the built dist actually carries JS + type output.
  # Modern @metamask/perps-controller is ESM-only ("type": "module") and emits
  # dist/index.js + dist/index.d.ts. Legacy pre-ESM branches emit dist/index.cjs
  # (+ dist/index.d.cts or dist/index.d.ts).
  local pkgjson="$core/packages/$PKG_LEAF/package.json"
  local dist="$core/packages/$PKG_LEAF/dist"
  local pkg_type; pkg_type="$(_read_pkg_field "$pkgjson" type || true)"
  local built_ver; built_ver="$(_read_pkg_field "$pkgjson" version || echo unknown)"

  if [ "$pkg_type" = "module" ]; then
    [ -f "$dist/index.js" ] || {
      echo "ERROR: no dist/index.js produced (run 'yarn workspace $PKG build' for JS output)" >&2
      exit 3
    }
    [ -f "$dist/index.d.ts" ] || {
      echo "ERROR: no dist/index.d.ts produced" >&2
      exit 3
    }
    echo ""
    echo "built version: $built_ver (ESM)"
    echo "dist OK -> $dist (index.js + index.d.ts)"
  else
    if [ -f "$dist/index.js" ] && [ -f "$dist/index.d.ts" ]; then
      echo ""
      echo "built version: $built_ver"
      echo "dist OK -> $dist (index.js + index.d.ts)"
    elif [ -f "$dist/index.cjs" ] && { [ -f "$dist/index.d.cts" ] || [ -f "$dist/index.d.ts" ]; }; then
      echo ""
      echo "built version: $built_ver (legacy CJS)"
      echo "dist OK -> $dist (index.cjs + types)"
    else
      echo "ERROR: missing expected build output in $dist (expected dist/index.js and dist/index.d.ts)" >&2
      exit 3
    fi
  fi
}

# ---------------------------------------------------------------------------
cmd_push() {
  local core="${1:?usage: push <core-dir> <client-dir> [client-dir...]}"; shift
  [ "$#" -ge 1 ] || { echo "need at least one client dir" >&2; exit 2; }
  core="$(cd "$core" && pwd)"
  local pkgdir="$core/packages/$PKG_LEAF"
  local pushed_ver; pushed_ver="$(_read_pkg_field "$pkgdir/package.json" version || echo unknown)"

  echo "=== yalc publish $PKG ($pushed_ver) from $pkgdir ==="
  ( cd "$pkgdir" && _use_dir_node "$core" && run_yalc publish --private )

  for client in "$@"; do
    client="$(cd "$client" && pwd)"
    local pinned_ver; pinned_ver="$(_client_pinned_version "$client")"
    echo "=== push into client: $client ==="
    echo "client pinned version: $pinned_ver"
    echo "pushed version:        $pushed_ver"
    _warn_if_major_diff "$pinned_ver" "$pushed_ver" "pushed"
    if [ -d "$client/.yalc/$PKG" ] || grep -q "$PKG" "$client/yalc.lock" 2>/dev/null; then
      ( cd "$client" && _use_dir_node "$client" && run_yalc update "$PKG" )   # advance an existing link
    else
      ( cd "$client" && _use_dir_node "$client" && run_yalc add "$PKG" && yarn install --mode=skip-build )
    fi
  done
}

# ---------------------------------------------------------------------------
cmd_verify() {
  local client="${1:?usage: verify <client-dir>}"
  client="$(cd "$client" && pwd)"
  local inst="$client/node_modules/$PKG"
  local pinned_ver; pinned_ver="$(_client_pinned_version "$client")"
  local inst_ver; inst_ver="$(_read_pkg_field "$inst/package.json" version || echo MISSING)"
  local yalc_ver; yalc_ver="$(_read_pkg_field "$client/.yalc/$PKG/package.json" version || echo none)"
  echo "=== verify $PKG in $client ==="
  echo "client pinned version: $pinned_ver"
  echo "installed version:     $inst_ver"
  echo "yalc link version:     $yalc_ver"
  echo "yalc sig:              $(cat "$client/.yalc/$PKG/yalc.sig" 2>/dev/null || echo none)"
  local active_ver="$yalc_ver"
  [ "$active_ver" = "none" ] && active_ver="$inst_ver"
  _warn_if_major_diff "$pinned_ver" "$active_ver" "pushed"
  echo "--- next: run the client's own proof (type-check + the affected tests) ---"
}

# ---------------------------------------------------------------------------
# Restore is pre-state aware. PREEXISTING_YALC clients get their exact link
# back; REGISTRY clients are fully un-yalc'd.
cmd_restore() {
  [ "$#" -ge 1 ] || { echo "usage: restore <client-dir> [client-dir...]" >&2; exit 2; }
  for client in "$@"; do
    client="$(cd "$client" && pwd)"
    local sd; sd="$(state_dir "$client")"
    local mode; mode="$(cut -d= -f2 "$sd/mode" 2>/dev/null || echo UNKNOWN)"
    echo "=== restore: $client (mode=$mode) ==="
    case "$mode" in
      PREEXISTING_YALC)
        rm -rf "$client/.yalc/$PKG"
        tar -xzf "$sd/yalc-pkg.tgz" -C "$client/.yalc/$PKG_SCOPE"
        cp "$sd/yalc.lock.bak"   "$client/yalc.lock"   2>/dev/null || true
        cp "$sd/package.json.bak" "$client/package.json" 2>/dev/null || true
        echo "  restored prior link: sig now=$(cat "$client/.yalc/$PKG/yalc.sig" 2>/dev/null) expected=$(cat "$sd/yalc.sig" 2>/dev/null)"
        echo "  run 'yarn install --mode=skip-build' if node_modules needs to match"
        ;;
      REGISTRY)
        ( cd "$client" && _use_dir_node "$client" && ( run_yalc remove "$PKG" || true ) )
        git -C "$client" checkout -- package.json 2>/dev/null || cp "$sd/package.json.bak" "$client/package.json" 2>/dev/null || true
        git -C "$client" checkout -- yarn.lock 2>/dev/null || true
        rm -rf "$client/.yalc" "$client/yalc.lock"
        echo "  un-yalc'd; package.json/yarn.lock reverted"
        ;;
      *)
        echo "  no snapshot found ($sd) — nothing to restore. Run prestate next time." ;;
    esac
    git -C "$client" status --short --branch | sed 's/^/  /'
  done
}

# ---------------------------------------------------------------------------
cmd_doctor() {
  local core="${1:?usage: doctor <core-dir> <client-dir>}"; local client="${2:?need client dir}"
  core="$(cd "$core" && pwd)"
  client="$(cd "$client" && pwd)"
  echo "=== doctor ==="
  local cur_node; cur_node="$(resolve_node 2>/dev/null || true)"
  echo "node: ${cur_node:-MISSING} $([ -n "$cur_node" ] && _node_version_of "$cur_node" || true)"
  echo -n "core node:   "; cmd_resolve_node "$core" || echo "MISSING"
  echo -n "client node: "; cmd_resolve_node "$client" || echo "MISSING"
  echo -n "yalc: "; cmd_resolve_yalc || echo "MISSING"
  echo "core:   $core ($(git -C "$core" rev-parse --abbrev-ref HEAD 2>/dev/null))"
  echo "client: $client ($(git -C "$client" rev-parse --abbrev-ref HEAD 2>/dev/null))"
  local pkgdir="$core/packages/$PKG_LEAF"
  echo "package: $PKG  ($pkgdir $( [ -d "$pkgdir" ] && echo found || echo MISSING ))"
  if [ -f "$pkgdir/package.json" ]; then
    local core_ver; core_ver="$(_read_pkg_field "$pkgdir/package.json" version || echo unknown)"
    local core_type; core_type="$(_read_pkg_field "$pkgdir/package.json" type || true)"
    local pinned_ver; pinned_ver="$(_client_pinned_version "$client")"
    echo "core pkg version:      $core_ver (type=${core_type:-cjs})"
    echo "client pinned version: $pinned_ver"
    _warn_if_major_diff "$pinned_ver" "$core_ver" "core"
  fi
  echo "client links pkg already: $( [ -d "$client/.yalc/$PKG" ] && echo yes || echo no )"
}

# ===========================================================================
sub="${1:-}"; shift || true
case "$sub" in
  resolve-node) cmd_resolve_node "$@" ;;
  resolve-yalc) cmd_resolve_yalc "$@" ;;
  prestate)     cmd_prestate "$@" ;;
  build)        cmd_build "$@" ;;
  push)         cmd_push "$@" ;;
  verify)       cmd_verify "$@" ;;
  restore)      cmd_restore "$@" ;;
  doctor)       cmd_doctor "$@" ;;
  *) cat >&2 <<EOF
perps-validate.sh — validate a Core perps-controller change in a client via yalc

Usage:
  perps-validate.sh prestate     <client-dir> [client-dir...]
  perps-validate.sh build        <core-dir> [--full]
  perps-validate.sh push         <core-dir> <client-dir> [client-dir...]
  perps-validate.sh verify       <client-dir>
  perps-validate.sh restore      <client-dir> [client-dir...]
  perps-validate.sh resolve-node [dir]
  perps-validate.sh resolve-yalc
  perps-validate.sh doctor       <core-dir> <client-dir>

Env: NODE_BIN, YALC_BIN, PKG (default @metamask/perps-controller), STATE_DIR
EOF
     exit 2 ;;
esac
