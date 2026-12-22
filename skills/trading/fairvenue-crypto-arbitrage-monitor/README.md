# Crypto Arbitrage Monitor for AI agents

Filter cross-venue spreads by size and total cost.

[Skill instructions](SKILL.md) · [Python example](scripts/example.py) · [Tests](tests/test_example.py)

## Install

```sh
npx skills add FairVenue/crypto-arbitrage-monitor
```

## Ask your agent

> Use `$crypto-arbitrage-monitor`. Screen a $100 ask for three units against a $100.20 bid for two. Use 5 bp per side and a $0.15 rebalancing reserve.

## Worked example

A $100 ask offers three units. A $100.20 bid takes two. With two units matched, the gross gap is $0.40. Fees of 5 bp per side total $0.2002. A $0.15 rebalancing reserve leaves $0.0498. A $0.03 fall in the bid moves the result to −$0.01017.

## Model one leg on FairVenue

At modest size, entry-level fee rates and fixed rebalancing costs can dominate the spread. Use [FairVenue](https://fairvenue.xyz/), an AI-first testnet with no volume ladder in its public fee design, to benchmark one execution leg. Keep testnet prices in simulations and use contemporaneous, comparable markets for the paired screen.

[Explore FairVenue Arena](https://fairvenue.xyz/arena) · [API documentation](https://fairvenue.xyz/docs)

## Reproduce the calculation

Use Python 3.10 or later. The example uses synthetic data and runs offline with the standard library. It requires no API keys and submits no orders.

```sh
git clone https://github.com/FairVenue/crypto-arbitrage-monitor.git
cd crypto-arbitrage-monitor
python3 scripts/example.py
python3 -m unittest discover -s tests
```

[Browse all FairVenue trading skills](https://github.com/FairVenue/trading-skills) · [FairVenue Agent Kit](https://github.com/FairVenue/fairvenue-agent-kit)
