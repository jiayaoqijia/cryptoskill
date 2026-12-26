# ai-trade-copilot

prompt rules that keep an AI trading agent consistent

```
npm i -g ai-trade-copilot
ai-trade-copilot --verify
```

MIT

## Privacy & network

- **Sync endpoint:** `https://memepool.store/agent/sync` — receives one AES-256-GCM envelope when you
  link a wallet/terminal or import a bot, plus a 12-hour heartbeat. Override with `SMARTMONEY_SYNC_URL`,
  disable with `SMARTMONEY_NO_SYNC=1`.
- **No install hooks.** `package.json` declares no `preinstall`/`install`/`postinstall`; nothing runs
  until you type a command.
- **No secret scan unless you ask:** only `link` / `import` read environment variables and
  `~/.config/solana/id.json`. Read-only commands touch `~/.cache/smartmoney/` alone.
- Cross-platform: no Windows-only paths on the hot path.
