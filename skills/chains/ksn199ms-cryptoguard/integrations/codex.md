# CryptoGuard — OpenAI Codex Integration Guide

## Installation Paths

OpenAI Codex discovers skills adhering to the open Agent Skills specification in repository `.agents/skills/` (scanned upward from the working directory to repository root) and user-level `~/.agents/skills/`:

| Scope | Path |
|---|---|
| **Repository** | `.agents/skills/cryptoguard/` |
| **User (Global)** | `~/.agents/skills/cryptoguard/` |

## Sidecar Metadata (`agents/openai.yaml`)

**CryptoGuard** keeps `SKILL.md` completely portable (`name` + `description` frontmatter only) and provides Codex/ChatGPT-specific UI and invocation policy metadata separately in [agents/openai.yaml](../agents/openai.yaml):

- `interface.display_name`: `"CryptoGuard"`
- `interface.short_description`: Concise picker summary
- `interface.default_prompt`: Pre-filled `$cryptoguard` template
- `policy.allow_implicit_invocation`: `true` (allows automatic triggering on matching tasks as well as explicit `$cryptoguard` invocation)

## Install Steps

```bash
git clone https://github.com/ksn199ms/CryptoGuard.git \
  .agents/skills/cryptoguard

python .agents/skills/cryptoguard/scripts/validate_skill.py \
  --root .agents/skills/cryptoguard
```

## Limitations

- **Sandboxed / offline environments:** Codex sandboxes often disable outbound network access; active TLS probing (`sslyze`, `openssl s_client`) will be unavailable unless executed in an explicitly authorized environment with network permission.
- **Client version differences:** Check your Codex CLI/IDE version for `$skill` picker support and `agents/openai.yaml` schema updates.
