---
name: crypto-swap-quotes
description: Read live crypto conversion rates from zcash swap. Use it when someone asks what an amount of one coin converts to in another, what a coin is worth in USDT or USDC right now, how a rate compares between networks, or what the smallest amount for a pair is. Covers 600+ coins and tokens on 60+ networks. Read-only, with no orders and no transactions.
---

# Crypto Swap Quotes

This skill answers questions about crypto conversion rates with live data from zcash swap, through the plugin's `crypto-swap-quotes` connector.

## Tools

| Tool | Takes | Returns |
|---|---|---|
| `find_coins` | `query`, optional `limit` | Coins and tokens that match, each with its `code`, symbol, name and network |
| `get_quote` | `from`, `to`, `amount` | `receive`, what the amount converts to, and `rate` for one unit |
| `get_limits` | `from`, `to` | `min` and `max` for the pair, in the `from` coin |

## Answering a question

1. **Find the codes.** Call `find_coins` with words like `bitcoin`, `usdt tron` or `eth base`. A token on several networks has one code per network: `USDT-TRX` is USDT on Tron and `USDT-ETH` is USDT on Ethereum. If the person did not name a network and the answer depends on it, ask, or say which one you used.
2. **Read the rate.** Call `get_quote` with the two codes and the amount.
3. **Answer with the numbers.** Give the amount, what it converts to, the rate for one unit, and the network of each token.

## Common questions

- **What is a coin worth in dollars?** Quote 1 unit to `USDT-ETH` or `USDC-ETH` and call it an approximate dollar value. If 1 unit is below the minimum, quote a larger amount and divide.
- **How much of X do I need for a given amount of Y?** Divide the wanted amount by `rate`, then quote that figure once to confirm it.
- **Does the network change the rate?** Quote the same amount for each network's code and put the results in a small table.
- **Is my amount large enough?** Compare it with `min` from `get_limits`. An empty `max` means no upper limit was given.

## Rules

1. Present every quote as an estimate at the time it was read. Rates float, so read a new one when the person comes back to the question.
2. Name the source. This is the rate of one service, zcash swap, and it can differ from a market index or another exchange.
3. Stay with reading. This plugin cannot place an order, build a transaction or move funds. If someone asks for that, say it is outside what the plugin does.
4. Never ask for a wallet address, a seed phrase or a private key. No tool here takes one.
5. Report rates without advising anyone to buy, sell or hold.

## When a call fails

- **Unknown coin code:** look the coin up again with `find_coins` and use the exact `code`.
- **Below the minimum:** the message gives the minimum. Quote at or above it.
- **The exchange did not answer:** wait a minute and try once more, then tell the person the rate is not available right now.
