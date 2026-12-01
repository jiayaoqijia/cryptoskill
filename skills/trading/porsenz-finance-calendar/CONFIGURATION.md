# Configuration

Everything the skill needs is read from `.env` (see `.env.example`). This document explains each knob and the two scheduled jobs.

## Data source

**Forex Factory public JSON feed**

- URL: `https://nfs.faireconomy.media/ff_calendar_thisweek.json`
- Free, no API key, refreshed continuously
- Override with `FOREX_FACTORY_URL` in `.env` if the endpoint changes

Optional crypto sources (CoinMarketCal, Coindar) are enabled by filling in their API keys. Leave them empty and the skill runs on traditional finance only.

## Scheduled pushes

| Job | Cron (UTC) | Local time | Content |
|:---|:---|:---|:---|
| Morning | `30 23 * * *` | 07:30 Beijing | Today's high-importance events (max 5) + tomorrow preview (max 3) |
| Evening | `0 12 * * *` | 20:00 Beijing | All of tomorrow's high-importance events |

Register these in whichever scheduler you already run (cron, systemd timer, or your agent runtime). Both jobs call the same entry point:

```bash
python3 scripts/send_push.py --type morning --channels feishu,telegram
python3 scripts/send_push.py --type evening --channels feishu,telegram
```

## Push channels

### Feishu

- `FEISHU_CHANNEL=feishu`
- `FEISHU_TARGET` — the chat or user the bot should deliver to
- Delivery goes through your bot's webhook/API credentials, configured in your own runtime

### Telegram

- `TELEGRAM_CHANNEL=telegram`
- `TELEGRAM_TARGET` — numeric user id or channel/chat id

Both are optional. Use `--channels local --test` to render the briefing to stdout without sending anything.

## Agent integration

`scripts/daily_briefing_integration.py` prints a short digest that an assistant can fold into its daily briefing:

```bash
python3 scripts/daily_briefing_integration.py
```

Example output:

```
⚠️ 今日经济日历重点提醒

今天有 1 个高重要性事件需要注意：
1. 08:30 - RBA Press Conference 🇦🇺
```

To wire it into an existing briefing skill, call the script and append its stdout:

```python
import subprocess

result = subprocess.run(
    ["python3", "scripts/daily_briefing_integration.py"],
    capture_output=True,
    text=True,
)
if result.stdout.strip():
    briefing_lines.append("")
    briefing_lines.append(result.stdout)
```

## Scripts

| Script | Purpose |
|:---|:---|
| `forex_factory_calendar.py` | Main fetch + format for traditional finance |
| `coinmarketcal_calendar.py` | CoinMarketCal fetch (API key required) |
| `coindar_calendar.py` | Coindar fetch (API key required, backup) |
| `merged_calendar.py` | Merge and rank across sources |
| `economic_calendar.py` | Multi-source variant |
| `send_push.py` | Deliver briefings to Feishu / Telegram / local |
| `daily_briefing_integration.py` | Digest for agent daily briefings |
| `manual_calendar.py` | Manual event entry for dates the feed misses |

Generated files go to `OUTPUT_DIR` (default `out/`, git-ignored).

## Troubleshooting

**`403 Forbidden` when fetching the calendar**

Forex Factory occasionally rate-limits the public feed. Retry later, or fall back to `manual_calendar.py` for the affected week.

**`Unknown target` when pushing**

`FEISHU_TARGET` / `TELEGRAM_TARGET` is wrong or the bot is not in that chat. Verify the id and that the bot has been added.

**`今日无高重要性经济事件`**

Not an error — there genuinely are no high-importance events for that day.

## Related

- Forex Factory calendar: https://www.forexfactory.com/calendar
- CoinMarketCal API docs: https://coinmarketcal.com/en/doc
- Coindar API docs: https://coindar.org/zh-cn/api
