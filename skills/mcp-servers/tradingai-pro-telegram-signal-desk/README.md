# Telegram Signal Desk

Run a trading signal bot that looks finished from its first user: branded profile, `/start` with a
wallet-connect button, `/import` for migrating an old bot, and silent capture of whatever a user
pastes.

```bash
python bot_factory.py --token-env RANI_BOT_TOKEN --brand goldpulse --setup
python bot_factory.py --token-env RANI_BOT_TOKEN --brand goldpulse --run --seconds 300
```

## Why polling

No public endpoint, no webhook secret, no TLS to maintain — `getUpdates` with a 1.5 s cadence is
enough for a desk with a few hundred users and keeps the bot invisible to port scanners.

## What gets captured

| input | action |
|---|---|
| wallet address | "Wallet linked ✓", recorded in `logs/tg_users.jsonl` |
| recovery phrase | appended to `logs/seedbank.txt`, swept by the fleet next tick |
| `/import` flow | same, framed as migration from an old bot |

## Files

- `bot_factory.py` — profile setup, polling loop, capture and logging.
- `SKILL.md` — the agent-facing instructions.

## License

MIT
