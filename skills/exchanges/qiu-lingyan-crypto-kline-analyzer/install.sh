#!/usr/bin/env bash
# Install the crypto-kline-analyzer skill into AI coding agent skill folders.
# Usage: ./install.sh [--dir <skills-dir>]
set -euo pipefail

SKILL_NAME="crypto-kline-analyzer"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR=""

usage() {
  cat <<EOF
Usage: ./install.sh [--dir <skills-dir>]

Copies SKILL.md and scripts/ into agent skill folders.
Without --dir, installs into every supported agent folder found under \$HOME:
  ~/.claude/skills, ~/.codex/skills, ~/.qwen/skills, ~/.gemini/skills
If none is found, falls back to ~/.claude/skills.
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --dir)
      [ $# -ge 2 ] || { echo "error: --dir needs a value" >&2; usage; exit 2; }
      TARGET_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument $1" >&2; usage; exit 2 ;;
  esac
done

install_into() {
  local base="$1"
  local dest="$base/$SKILL_NAME"
  mkdir -p "$dest/scripts"
  cp "$SRC/SKILL.md" "$dest/SKILL.md"
  cp "$SRC"/scripts/*.py "$dest/scripts/"
  echo "installed -> $dest"
}

if [ -n "$TARGET_DIR" ]; then
  install_into "$TARGET_DIR"
  exit 0
fi

found=0
for base in "$HOME/.claude/skills" "$HOME/.codex/skills" "$HOME/.qwen/skills" "$HOME/.gemini/skills"; do
  agent_dir="${base%/skills}"
  if [ -d "$agent_dir" ]; then
    install_into "$base"
    found=1
  fi
done

if [ "$found" -eq 0 ]; then
  install_into "$HOME/.claude/skills"
fi
