# CryptoGuard — Generic Agent Skills Integration (`agentskills.io`)

## Portable Standard Compliance

**CryptoGuard** adheres to the open Agent Skills specification (`https://agentskills.io`):
- Canonical root file: [SKILL.md](../SKILL.md)
- Portable frontmatter containing only standard fields (`name` and `description`)
- Lowercase alphanumeric identifier (`cryptoguard`, 11 characters)
- Concise body under 500 lines using relative links to Level 3 resources (`references/`, `workflows/`, `rules/`, `schemas/`, `scripts/`, `templates/`)
- Platform-specific metadata isolated in [agents/openai.yaml](../agents/openai.yaml)

## Generic Installation

Place this repository under any Agent Skills-compatible runtime directory named `cryptoguard/`:

```bash
# Example universal location
mkdir -p .agents/skills
cp -R /path/to/CryptoGuard .agents/skills/cryptoguard
python .agents/skills/cryptoguard/scripts/validate_skill.py \
  --root .agents/skills/cryptoguard
```

## Runtime Expectations & Limitations

- The host agent must support reading Markdown files and executing local Python 3.10+ scripts to leverage deterministic helpers (`scripts/*.py`).
- In read-only or scriptless agent runtimes, the AI agent can still apply all workflows and cryptographic references manually, while deterministic normalization/CBOM/redaction scripts require local execution.
