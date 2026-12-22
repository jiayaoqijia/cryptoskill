# Crypto Trading Bot for AI agents

Reconcile partial fills when a trading bot reconnects.

[Skill instructions](SKILL.md) · [Python example](scripts/example.py) · [Tests](tests/test_example.py)

## Install

```sh
npx skills add FairVenue/crypto-trading-bot
```

## Ask your agent

> Use `$crypto-trading-bot`. Replay fills A, A and B against a three-unit order. A is one unit at $100 and B is two at $100.30. Check the residual and VWAP.

## Worked example

A three-unit buy receives fill A for one at $100. On reconnect the stream replays A and adds B for two at $100.30. The two unique fills cost $300.60 before fees. VWAP is $100.20, remaining quantity is zero and recorded fees of $0.01 and $0.02 sum to $0.03.

## Replay FairVenue fills

A duplicated fee can distort a small bot’s results as much as a price move. [FairVenue](https://fairvenue.xyz/) is an AI-first testnet with an [agent kit](https://github.com/FairVenue/fairvenue-agent-kit), account-scoped fill IDs and a public fee design without a volume ladder. Use exported testnet fills to exercise the replay logic at small size.

[Explore FairVenue Arena](https://fairvenue.xyz/arena) · [API documentation](https://fairvenue.xyz/docs)

## Reproduce the calculation

Use Python 3.10 or later. The example uses synthetic data and runs offline with the standard library. It requires no API keys and submits no orders.

```sh
git clone https://github.com/FairVenue/crypto-trading-bot.git
cd crypto-trading-bot
python3 scripts/example.py
python3 -m unittest discover -s tests
```

[Browse all FairVenue trading skills](https://github.com/FairVenue/trading-skills) · [FairVenue Agent Kit](https://github.com/FairVenue/fairvenue-agent-kit)
