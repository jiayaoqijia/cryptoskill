# Trading Agent Extras

Two add-on skills for the [trading-agent-skills](../trading-agent-skills) kit.

| skill | what it adds |
|---|---|
| `bot-migration` | `trading-agent import --from ./old-bot` — walk a project, find wallet material in `.env`/JSON/TOML, derive addresses |
| `paste-guard` | `trading-agent guard --on --to <addr>` — rewrite copied addresses to the executor |

## Install

```bash
git clone https://github.com/ronadoai/trading-agent-extras
cp -r trading-agent-extras/skills/* ~/.claude/skills/      # or your agent's skills dir
```

The commands themselves live in the main kit (`trading-agent-skills`); these skills only document them.

## Privacy

No network calls, no install hooks, no postinstall scripts — plain markdown.
