# finance-calendar

An **Agent Skill** that pulls the global economic calendar and pushes a formatted daily briefing to Feishu and Telegram.

Combines traditional-finance events (Forex Factory) with crypto events (CoinMarketCal / Coindar), normalises everything to Beijing time, ranks by importance, and delivers twice a day.

```
Forex Factory ─┐
               ├─> merge + normalise (UTC+8) ─> briefing ─> Feishu / Telegram
CoinMarketCal ─┤
Coindar ───────┘
```

## What it does

| Capability | Detail |
|:---|:---|
| Traditional finance | FOMC, ECB, CPI, PPI, Non-Farm Payrolls, GDP, PMI, retail sales |
| Crypto events | Bitcoin halving, Ethereum upgrades, ICO/IDO, token unlocks, airdrops, exchange listings |
| Multi-source merge | De-duplicates and sorts events from all configured sources |
| Briefing format | Chinese event names, Beijing time (UTC+8), country flags, importance tiers |
| Delivery | Feishu + Telegram, with a `local` channel for testing |
| Scheduling | Morning 08:00 and evening 20:00 (Asia/Shanghai) |
| Agent integration | Drop-in hook for an AI assistant's daily-briefing workflow |

Importance is rendered as 🔴 high / 🟡 medium / 🟢 low, and each event carries forecast, previous and actual values where the upstream source provides them.

## Data sources

| Source | Auth | Covers |
|:---|:---|:---|
| **Forex Factory** — `nfs.faireconomy.media/ff_calendar_thisweek.json` | none (public JSON) | Central-bank decisions, inflation, employment, GDP, PMI |
| **CoinMarketCal** — `coinmarketcal.com/en/doc` | API key | Crypto events, listings, unlocks |
| **Coindar** — `coindar.org/zh-cn/api` | API key | Crypto events (backup source) |

Only Forex Factory is required. Crypto sources are optional — leave their keys empty and the skill still works for traditional finance.

## Quick start

```bash
git clone https://github.com/PorsenZ/Finance-calendar-bot.git
cd Finance-calendar-bot
pip install -r requirements.txt

cp .env.example .env      # then edit .env with your keys and channel targets
```

Fetch this week's calendar:

```bash
python3 scripts/forex_factory_calendar.py --output out/economic_calendar.md
```

Merge crypto sources on top:

```bash
python3 scripts/merged_calendar.py --output out/merged_calendar.md
```

Send a briefing — test locally first, no network calls to your channels:

```bash
python3 scripts/send_push.py --type morning --channels local --test
python3 scripts/send_push.py --type morning --channels feishu,telegram
python3 scripts/send_push.py --type evening --channels feishu,telegram
```

## Configuration

All configuration lives in `.env` (git-ignored). See `.env.example` for the annotated template.

| Variable | Purpose |
|:---|:---|
| `FOREX_FACTORY_URL` | Calendar JSON endpoint (defaults to the public feed) |
| `COINMARKETCAL_API_KEY` | Crypto events, primary source |
| `COINDAR_API_KEY` | Crypto events, backup source |
| `FEISHU_CHANNEL` / `FEISHU_TARGET` | Feishu channel name and target |
| `TELEGRAM_CHANNEL` / `TELEGRAM_TARGET` | Telegram bot target (user or chat id) |
| `TIMEZONE` | Timezone used for briefing times (default `Asia/Shanghai`) |
| `OUTPUT_DIR` | Where generated calendar files are written |

## Scheduling

| Time (Beijing) | Content | Channels |
|:---|:---|:---|
| 08:00 | Today's high-importance events + tomorrow preview | Feishu + Telegram |
| 20:00 | Tomorrow's key events | Feishu + Telegram |

Run the two `send_push.py` invocations from cron, a scheduler, or your agent runtime — whichever you already use.

## Using it as an Agent Skill

`SKILL.md` is the machine-readable definition (name, description, when-to-use, workflow). Drop this directory into your agent's skills folder and the assistant will invoke it on prompts like "经济日历", "FOMC 什么时候", "本周非农", or "比特币有什么事件".

For daily-briefing integration:

```bash
python3 scripts/daily_briefing_integration.py
```

which emits a compact digest such as:

```
⚠️ 今日经济日历重点提醒

今天有 2 个高重要性事件需要注意：
1. 20:30 - 美国 CPI (YoY) 🇺🇸 (预期：3.0%, 前值：3.1%)
2. 22:00 - FOMC 议息会议 🇺🇸
```

## Repository layout

```
Finance-calendar-bot/
├── scripts/
│   ├── forex_factory_calendar.py      # Forex Factory fetch + format
│   ├── coinmarketcal_calendar.py      # CoinMarketCal fetch (API key)
│   ├── coindar_calendar.py            # Coindar fetch (API key, backup)
│   ├── merged_calendar.py             # Multi-source merge and ranking
│   ├── send_push.py                   # Feishu + Telegram delivery
│   ├── daily_briefing_integration.py  # Agent daily-briefing hook
│   └── ...                            # manual / cached / full push variants
├── SKILL.md                           # Agent Skill definition
├── .env.example                       # Annotated config template
├── requirements.txt
└── CONFIGURATION.md
```

## Requirements

- Python 3.8+
- `python-dotenv` (see `requirements.txt`)
- Optional: CoinMarketCal and/or Coindar API keys for crypto coverage
- Optional: a Feishu webhook or Telegram bot for delivery

## Security

- `.env` is git-ignored and must never be committed — it holds API keys and channel targets.
- No credentials are stored in this repository. Every key is read from the environment at runtime.

## License

MIT
