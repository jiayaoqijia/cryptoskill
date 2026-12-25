---
name: coingecko-crypto-intelligence
description: Fetch live CoinGecko cryptocurrency prices, market caps, 24h trading volumes, supply metrics, ATH/ATL data and deterministic 0-100 investment scores through the CoinGecko Crypto Intelligence Apify Actor. Use for Bitcoin, Ethereum and altcoin screening, crypto price snapshots, mover alerts, DeFi/category filtering, portfolio trackers and market intelligence pipelines.
license: MIT
---

# CoinGecko Crypto Intelligence

## What does this skill return?

CoinGecko Crypto Intelligence runs the public [CoinGecko Crypto Intelligence Apify Actor](https://apify.com/benthepythondev/coingecko-crypto-intelligence) (`benthepythondev~coingecko-crypto-intelligence`, ID `soKg1gKElicekiYuX`) and returns live cryptocurrency market data from CoinGecko's public `/api/v3/coins/markets` endpoint as structured JSON rows. No CoinGecko API key is required.

Each coin row includes 25 market fields plus an optional deterministic `investment_score` (0 to 100):

| Group | Fields |
| --- | --- |
| Identity | `id`, `symbol` (uppercased), `name`, `image` |
| Price & 24h range | `current_price`, `high_24h`, `low_24h`, `price_change_24h`, `price_change_percentage_24h` |
| Valuation & liquidity | `market_cap`, `market_cap_rank`, `fully_diluted_valuation`, `total_volume`, `market_cap_change_24h`, `market_cap_change_percentage_24h` |
| Supply | `circulating_supply`, `total_supply`, `max_supply` |
| Historical extremes | `ath`, `ath_change_percentage`, `ath_date`, `atl`, `atl_change_percentage`, `atl_date` |
| Metadata & score | `last_updated`, `investment_score` (when `includeInvestmentScore` is `true`) |

Use this skill when a task asks for live cryptocurrency prices, market-cap rankings, 24-hour movers, liquidity screens, supply metrics or coin scoring across Bitcoin, Ethereum and altcoins. Do not use it for historical OHLCV candles, exchange order books, DEX pool reserves or 7d/30d price change percentages (only 24h change is emitted).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/coingecko-crypto-intelligence-skill --skill coingecko-crypto-intelligence -y
```

3. Or connect directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/coingecko-crypto-intelligence`

## How much does a run cost?

Pricing checked live on 2026-12-25 (`PAY_PER_EVENT`, effective since `2026-08-02T09:42:00.000Z`):

- **Per returned coin (`apify-default-dataset-item`):** `$0.018` on Free (`$18.00` per 1,000 coins), `$0.0162` on Bronze, `$0.0153` on Silver, `$0.0144` on Gold.
- **Actor Start (`apify-actor-start`):** `$0.00005` on Free (`$0.000045` Bronze, `$0.0000425` Silver, `$0.00004` Gold) per GB, minimum 1 event (1 event at 256 MB or 512 MB).
- **Typical run totals (Free plan):** 5 coins = `$0.09005`, 10 coins = `$0.18005`, 25 coins = `$0.45005`, 100 coins (Actor default) = `$1.80005`.

Always state the estimated cost before the first paid run and cap every run with `maxTotalChargeUsd`. The bundled script defaults to `--max-results 10` (instead of 100) and automatically sets `maxTotalChargeUsd` to `maxResults * 0.018 + 0.00005` at 256 MB memory. See the [Actor page](https://apify.com/benthepythondev/coingecko-crypto-intelligence) for current pricing.

## Quick start with the bundled script

The script uses only the Python standard library.

Preview the exact request payload and cost cap without spending (no token required):

```bash
python3 skills/coingecko-crypto-intelligence/scripts/query_coingecko.py --dry-run
```

Pull specific coins (`btc`, `eth`, `sol`):

```bash
export APIFY_TOKEN=...
python3 skills/coingecko-crypto-intelligence/scripts/query_coingecko.py \
  --symbols btc,eth,sol --max-results 5
```

Screen large-cap gainers with server-side and local filters:

```bash
python3 skills/coingecko-crypto-intelligence/scripts/query_coingecko.py \
  --vs-currency usd --order market_cap_desc \
  --min-market-cap 1000000000 --min-volume 50000000 --max-rank 100 \
  --min-change-24h 2 --max-results 20 \
  --min-score 60 --exclude-stablecoins --sort investment_score --desc --top 10
```

Run `--help` to see all 13 Actor input flags plus local filters (`--min-score`, `--max-change-24h`, `--exclude-stablecoins`, `--sort`, `--desc`, `--top`, `--output`).

## What inputs does the Actor read?

All 13 keys are optional (full table in [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Default | Meaning |
| --- | --- | --- |
| `vsCurrency` | `"usd"` | Quote currency: `usd`, `eur`, `gbp`, `jpy`, `btc`, `eth` |
| `order` | `"market_cap_desc"` | Sort order: `market_cap_desc`, `market_cap_asc`, `volume_desc`, `volume_asc`, `id_asc`, `id_desc` |
| `category` | `""` | Optional CoinGecko category slug (e.g. `layer-1`, `decentralized-finance-defi`) |
| `symbols` | `[]` | Case-insensitive ticker filter, e.g. `["btc", "eth", "sol"]` |
| `minPrice` / `maxPrice` | `0` / `0` | Price range (`maxPrice: 0` means no upper limit) |
| `minMarketCap` / `minVolume` | `0` / `0` | Minimum market cap and 24h trading volume |
| `minRank` / `maxRank` | `1` / `999999` | Market-cap rank window |
| `minPriceChange24h` | `-999999` | Minimum 24h percent change (negative values allow dips) |
| `maxResults` | `100` | Row cap (1 to 2,500) |
| `includeInvestmentScore` | `true` | Include deterministic 0 to 100 `investment_score` |

Direct synchronous API example (`maxTotalChargeUsd` and `memory` belong in the URL query string):

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~coingecko-crypto-intelligence/run-sync-get-dataset-items?maxTotalChargeUsd=0.09005&memory=256&timeout=300" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"vsCurrency":"usd","order":"market_cap_desc","symbols":["btc","eth","sol"],"maxResults":5,"includeInvestmentScore":true}'
```

## Data quirks and limits

- **`maxPrice: 0` means unlimited:** passing `0` turns off the upper price bound.
- **2,500-coin scan ceiling:** the Actor fetches up to 10 CoinGecko pages of 250 coins (1 second between pages) and filters `symbols` and thresholds client-side. Narrow with `category` if searching for a small-cap coin outside the top 2,500.
- **Deterministic score:** `investment_score` is a transparent rule-based 0 to 100 heuristic (market position, 24h performance + ATH distance, volume/market-cap liquidity, supply + cap tier), not an LLM call or financial advice.
- **Sentinel row on empty runs:** zero matches (or an upstream HTTP 429 on page 1) return `[{"status": "no_results", "message": "..."}]` with run status `SUCCEEDED`. Always check `status != "no_results"` before parsing coin metrics.
- **Nullable fields:** `max_supply` (e.g. Ethereum) and `fully_diluted_valuation` can be `null`.
- **24h change only:** CoinGecko is queried with `24h,7d,30d`, but only `price_change_percentage_24h` is written to the dataset.

## Workflow

1. Confirm the request needs live CoinGecko market metrics (not historical candles or order books).
2. Size `--max-results` to the exact number of coins needed and filter server-side (`--symbols`, `--category`, `--min-market-cap`, `--max-rank`) so you do not pay for unwanted rows.
3. Run `--dry-run` first to verify the payload and `maxTotalChargeUsd` cap, then run live.
4. Check for `status == "no_results"` before summarizing results, and note `vsCurrency` plus `last_updated` in your answer.

## References

- [references/actor-inputs.md](references/actor-inputs.md): all 13 inputs, upstream pagination, client-side filtering and direct curl call.
- [references/output-fields.md](references/output-fields.md): all 26 output fields, nullability and the `no_results` sentinel row.
- [references/scoring-and-limits.md](references/scoring-and-limits.md): exact `investment_score` point brackets, live tier pricing table and cost-control recipes.
- [examples/input-top-coins.json](examples/input-top-coins.json): runnable large-cap screening input.
- [examples/input-symbols-btc-eth-sol.json](examples/input-symbols-btc-eth-sol.json): runnable specific-symbol input.
- [examples/real-sample-output.json](examples/real-sample-output.json): five live top-coin rows mapped with the exact Actor schema and score formula on 2026-12-25.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [CoinGecko Crypto Intelligence on Apify](https://apify.com/benthepythondev/coingecko-crypto-intelligence). Related Apify Actors: [Crypto Intelligence](https://apify.com/benthepythondev/crypto-intelligence), [Binance Market Data Scraper](https://apify.com/benthepythondev/binance-market-data-scraper), [Yahoo Finance Scraper](https://apify.com/benthepythondev/yahoo-finance-scraper).
