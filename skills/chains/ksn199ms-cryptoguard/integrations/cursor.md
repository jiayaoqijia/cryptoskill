# CryptoGuard — Cursor Integration Guide

## Installation Paths

Cursor natively supports the open Agent Skills standard across both `.cursor/skills/` and the universal `.agents/skills/` path:

| Scope | Cursor Path | Universal Cross-Tool Path |
|---|---|---|
| **Project (Repository)** | `.cursor/skills/cryptoguard/` | `.agents/skills/cryptoguard/` |
| **User (Global)** | `~/.cursor/skills/cryptoguard/` | `~/.agents/skills/cryptoguard/` |

## Install Steps

```bash
# Project-local install (universal path works across Cursor & Codex)
git clone https://github.com/ksn199ms/CryptoGuard.git \
  .agents/skills/cryptoguard

# Or Cursor-specific path
git clone https://github.com/ksn199ms/CryptoGuard.git \
  .cursor/skills/cryptoguard
```

Validate after installation:

```bash
python .agents/skills/cryptoguard/scripts/validate_skill.py \
  --root .agents/skills/cryptoguard
```

## Usage & Limitations

- **Skills vs. `.cursor/rules`:** Cursor separates portable Agent Skills (`SKILL.md`, loaded on demand) from project-always-on `.cursor/rules/*.mdc` files. Keep this project under `.cursor/skills/` or `.agents/skills/` so progressive disclosure preserves context window tokens.
- **Runtime behavior:** Cursor discovers `SKILL.md` frontmatter automatically; verify Agent Skills support is enabled in your Cursor version settings.
- **No model lock-in:** Works regardless of which underlying LLM Cursor routes requests through, provided terminal/file tools are enabled for script execution.
