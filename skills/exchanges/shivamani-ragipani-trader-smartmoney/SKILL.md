---
name: trader-smartmoney
description: Optional on-chain smart-money signals (BSC/Solana) with hard quality filters and Binance spot liquidity cross-check. Discovery/context only, never a buy call.
---

# trader-smartmoney

> Educational tool, not financial advice. No profit guarantees, no price predictions stated as fact. Probabilities and invalidation always shown. Waiting is a position — a no-trade result is a valid output. Paper trading / testnet is the default.

## When to use
Optional 12th skill. Discovery/context beside trader-scanner and
trader-whale: what are tracked on-chain wallets buying on BSC/Solana, and
is any of it even listed on Binance spot with real liquidity? It does not
help BTC/ETH futures timing.

## Run
```bash
python3 skills/trader-smartmoney/smartmoney.py [--chain bsc|solana] [--show-rejected] [--json]
```
Public feed, no API key. Clean-room Python client for the public Binance
Web3 smart-money endpoint documented by
[binance/binance-skills-hub](https://github.com/binance/binance-skills-hub)
(trading-signal skill) — no upstream code copied.

## Rules
- This is the highest-risk corner of crypto. Most signals are dead on
  arrival: by the time you see them, smart money may have exited.
- Hard filters: status active, >= 3 smart wallets, exitRate < 50%,
  age <= 120 minutes, no High Tax / Wash Trading / Insider / honeypot tags.
  Every rejection is explained (`--show-rejected` audits the filter).
- Spot cross-check: listed on Binance spot with >= 10M USDT 24h volume =
  scanner candidate. DEX-only or illiquid = outside the day-trader
  workflow, whatever the signal says.
- Survivors still pass trader-analyst -> trader-entry -> trader-exit ->
  trader-risk. This skill never outputs a buy call.
- Copying visible wallet trades late, at the wrong size, without their
  stop/hedge, is how exit liquidity is made. See trader-whale.

## Workflow position
scanner -> analyst -> entry -> exit -> risk -> budget -> broker, with news,
alerts, timemachine, whale and smartmoney as context/verification. A
failure at any gate means no trade.

## Example output
Real, dated sample runs live in `../../examples/` (captured from the live
feed, never invented). Re-run the command above for current signals —
this feed turns over in minutes.

## Edge cases
- Meme-token rugs, honeypots, high-tax tokens and wash trading are common;
  the tag filter exists because the feed itself flags them.
- A signal's maxGain is history, not a promise. exitRate near 100% means
  the trade is over.
- If the feed is geo-blocked or down, the skill says so. Never invent signals.
