---
name: strategy-performance-review
description: >-
  Use this skill when the user asks to review Segnals trading performance,
  analyze PnL, win rate, or drawdown over a period (24h, 7d, 30d, or custom
  dates), compare bots, inspect recent trades, or benchmark against published
  strategy marketplace configurations.
---

# Segnals Strategy Performance Review

Produce a factual, data-backed performance review of the user's Segnals
portfolio and individual bots using read-only analytics tools.

## Safety & Compliance Rules

- State all figures strictly from tool output; never extrapolate or promise
  future returns.
- Clearly distinguish **live** vs. **demo/backtest** performance whenever
  comparing configurations.
- Note sample-size limits explicitly: when a bot has fewer than 20 closed
  trades, state that win rate and profit metrics carry low statistical
  significance.
- Segnals is a software tool, not financial advice. Do not frame martingale as
  "loss recovery."

## Review Procedure

1. **Confirm Account & Period**
   - Call `segnals_whoami` to verify the active account.
   - Confirm the requested period (`"24h"`, `"7d"`, `"30d"`, `"all"`, or custom
     `start_date`/`end_date` in ISO 8601 — note that a bare `end_date` stops at
     `00:00`, so use the next day to include the end date).

2. **Pull Portfolio Overview**
   - Call `segnals_get_dashboard` and/or `segnals_get_pnl_summary` for the
     selected period to get total PnL, win rate, trade count, active/total bot
     counts, and equity curve data.

3. **Break Down Per-Bot Performance**
   - Call `segnals_list_bots` to identify all bots.
   - For active bots (or user-specified bots), call:
     - `segnals_get_bot_performance({ bot_id })` for net PnL, win rate, total
       trades, and drawdown.
     - `segnals_get_bot_capital({ bot_id })` to contextualize returns and
       drawdown against declared trading capital.
   - Identify the top-performing bot and the highest-drawdown bot.

4. **Inspect Recent Trades & Risk Config for Outliers**
   - For the highest-drawdown bot (or any bot with notable losses), call:
     - `segnals_get_trades({ bot_id, limit: 25 })` to inspect recent closed
       trades, symbols, and loss clustering.
     - `segnals_explain_config({ bot_id })` to check stop-loss, leverage, and
       martingale settings.

5. **Optional Marketplace Comparison**
   - Only if the user asks to explore alternative configurations, call
     `segnals_browse_marketplace` (filtered by exchange if relevant) and
     present listings neutrally as **configurations to copy** (not "traders to
     mirror"), highlighting whether metrics are live or backtest.

## Output Format

Present a concise, structured summary:

1. **Period Summary**: Timeframe, Total PnL, Win Rate, Closed Trade Count, and
   Active/Total Bots.
2. **Per-Bot Breakdown Table**: Bot ID, Name, Exchange/Symbol, Status, Net PnL,
   Win Rate, Trade Count (flagging `< 20` trades), Max Drawdown, and Declared
   Capital.
3. **Outlier Diagnosis**: Concrete findings from trade history and risk config
   for the highest-drawdown or most active bot.
4. **Factual Observations & Disclaimer**: Non-advisory configuration questions
   to consider in the Segnals dashboard, closing with the standard risk notice
   that past performance does not guarantee future results.
