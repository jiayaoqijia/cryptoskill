---
name: fleet-health-audit
description: >-
  Use this skill when the user asks to audit their Segnals bot fleet, check bot
  health, inspect risk configurations (martingale, high leverage, missing stop
  loss), review execution logs for errors, or check exposure to upcoming
  high-impact economic calendar releases.
---

# Segnals Fleet Health & Risk Audit

Run a structured, read-only operational audit across the user's Segnals trading
bots, exchange connections, risk parameters, execution logs, and upcoming
economic releases.

## Safety Rules

- Use **read-only tools only** during the audit. Do not start, stop, restart,
  delete, or modify any bot unless the user explicitly asks for a change and
  confirms the preview.
- Segnals is a software automation platform, not financial advice. Present
  observations factually without guaranteeing future results.
- Never ask the user for exchange API keys, secrets, or MT5 passwords.

## Audit Procedure

1. **Verify Identity & Connectivity**
   - Call `segnals_whoami` to confirm the connected Segnals account and tier.
   - Call `segnals_list_connections` to verify which exchanges/brokers (MT5,
     Bybit, Phemex) are connected.

2. **Inventory All Bots**
   - Call `segnals_list_bots` to retrieve every bot's ID, name, exchange,
     symbol, status, and declared capital.
   - Flag bots stuck in transitional states (`starting`, `warming_up`,
     `stopping`) or unexpectedly stopped.

3. **Check Risk Settings & Declared Capital**
   - For each active or target bot (or top 5 active bots if the fleet is large),
     call `segnals_explain_config` to inspect automated risk warnings:
     - Martingale enabled (`MARTINGALE.ENABLED` — note factually that a losing
       series ends with the largest position losing)
     - Leverage above 10x (`TRADING_PARAMS.LEVERAGE`)
     - Missing or zero stop-loss (`STOP_LOSS.VALUE_PCT`)
   - Call `segnals_get_bot_capital` to verify whether declared trading capital
     is confirmed and meets the `required_minimum` (2x max-drawdown floor).

4. **Inspect Recent Execution Logs**
   - Call `segnals_get_bot_logs({ bot_id, limit: 50 })` on running bots or bots
     with warnings to identify repeated errors, broker disconnects, or margin
     rejections.

5. **Check Upcoming High-Impact Economic Releases**
   - Call `segnals_get_news_calendar({ impact: ["high"], hours: 48 })` to list
     upcoming high-impact events (and verify `stale` is `false`).
   - Cross-reference currencies against active MT5 bot symbols and check
     whether `NEWS_FILTER.ENABLED` is configured on each exposed MT5 bot.

## Output Format

Present a concise, verdict-first report containing:

1. **Fleet Summary**: total bots, running vs. stopped count, connected
   exchanges, and any immediate operational alerts.
2. **Per-Bot Risk & Health Table**: Bot ID, Name, Exchange/Symbol, Status,
   Declared Capital status, Risk Warnings, and Recent Log Errors.
3. **Upcoming Calendar Exposure (Next 48h)**: High-impact events affecting
   active MT5 symbols and whether `NEWS_FILTER` is active.
4. **Recommended Next Steps**: Clear, actionable review items the user can
   inspect in the Segnals dashboard (plus a brief risk disclaimer).
