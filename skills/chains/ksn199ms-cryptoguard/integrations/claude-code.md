# CryptoGuard — Claude Code Integration Guide

## Installation Paths

Claude Code discovers Agent Skills in project-level and personal directories using the canonical skill folder name (`cryptoguard`, matching `SKILL.md` `name`):

| Scope | Path |
|---|---|
| **Project (Repository)** | `.claude/skills/cryptoguard/` |
| **User (Global — macOS/Linux)** | `~/.claude/skills/cryptoguard/` |
| **User (Global — Windows)** | `%USERPROFILE%\.claude\skills\cryptoguard\` |

## Install Steps

Clone or copy the repository contents into the skill directory:

```bash
# Project-local install
git clone https://github.com/ksn199ms/CryptoGuard.git \
  .claude/skills/cryptoguard

# Or personal global install
git clone https://github.com/ksn199ms/CryptoGuard.git \
  ~/.claude/skills/cryptoguard
```

Validate installation integrity:

```bash
python .claude/skills/cryptoguard/scripts/validate_skill.py \
  --root .claude/skills/cryptoguard
```

## Usage

Claude Code reads `SKILL.md` frontmatter at session start and activates **CryptoGuard** automatically when prompts involve cryptographic audits, TLS/PKI reviews, CBOM generation, or PQC readiness. You can also invoke it explicitly via `/cryptoguard` (when exposed by your Claude Code version) or natural-language prompts.

## Verified Limitations

- **Untested live execution inside proprietary host harness:** While directory structure and `SKILL.md` frontmatter (`name`, `description`) follow verified Claude Code documentation, runtime behavior inside specific Claude Code client versions depends on your local CLI version and tool permissions.
- **Permission prompts:** Running optional binaries (`sslyze`, `semgrep`, `openssl`) or Python helpers requires shell execution permission in Claude Code.
- **No `agents/openai.yaml` dependency:** Claude Code ignores `agents/openai.yaml` and reads `SKILL.md` directly.
