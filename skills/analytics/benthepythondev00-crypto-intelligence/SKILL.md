---
name: crypto-intelligence
description: Fetch live CoinGecko cryptocurrency market data through the Crypto Intelligence Apify Actor across six modes (prices, markets, coin_details, historical, trending, categories). Returns up to 28 market fields per coin including current_price, market_cap, market_cap_rank, total_volume, 24h/7d/30d change, supply, ATH/ATL, plus 31-field coin profiles, 1 to 365 day historical price series, trending coins and sector market caps. Includes a standard-library CLI with cost caps, --dry-run and local filters. Free pricing is $0.001 per result plus $0.00005 Actor Start through 2026-12-31 and $0.0035 per result plus $0.005 Actor Start from 2027-01-01.
license: MIT
---

# Crypto Intelligence (CoinGecko Market Data)

## What does this skill return?

The [Crypto Intelligence Apify Actor](https://apify.com/benthepythondev/crypto-intelligence) (Actor id `kCcQgR5ubWxmiqwbG`) turns CoinGecko's public `/api/v3` endpoints into structured JSON rows. Six modes cover current prices, the top coin markets table, deep coin profiles, historical price charts, trending coins and category market caps. No CoinGecko API key is required. An Apify API token is needed to run the Actor, or use the hosted MCP endpoint.

Live check on 2026-12-29 against build `1.0.14` (`CDEjChXeozQ01bHkX`): six live runs returned real rows for every mode. `mode: "markets"` with `maxResults: 3` (run `t82kXg1femv91OTPw`, dataset `Mul7h3Jyu2xlI0kjn`) returned 3 rows with 28 fields each: Bitcoin `current_price` 48021, rank 1, market cap 966,387,683,867; Ethereum 1536.02, rank 2; Tether 0.999304, rank 3. The run charged 3 `apify-default-dataset-item` events and 1 `apify-actor-start` event. The other five runs also returned rows: prices `8Fy2KNT1u2D2OI2zC` (2 rows), coin_details `iVvUdkzTyVglrt15f` (31 fields), historical `KwIqzRS2fqH6egg9g` (169 hourly points), trending `M968FNyc87qYFD41l` (15 rows) and categories `DD9Z996YdCHmfTTM8` (3 rows).

Use this skill for Bitcoin, Ethereum, Solana and altcoin price snapshots, market-cap screens, coin research profiles, historical price series, trending lists, sector comparisons and crypto data pipelines. The Actor returns market data only. It does not return exchange order books, DEX pool reserves, OHLCV candles or wallet data.

## Modes and row fields

| Mode | Source endpoint | Rows | Output keys |
| --- | --- | --- | --- |
| `prices` | `/simple/price` | one per found coin id | `coin_id`, `price_{cur}`, optional `market_cap_{cur}`, `24h_vol_{cur}`, `24h_change_{cur}`, `last_updated_at` |
| `markets` | `/coins/markets` | up to `maxResults` (1 to 500) | 28 fields: `id`, `symbol`, `name`, `image`, `current_price`, `market_cap`, `market_cap_rank`, `fully_diluted_valuation`, `total_volume`, `high_24h`, `low_24h`, `price_change_24h`, `price_change_percentage_1h/24h/7d/30d`, `market_cap_change_24h`, `market_cap_change_percentage_24h`, `circulating_supply`, `total_supply`, `max_supply`, `ath`, `ath_change_percentage`, `ath_date`, `atl`, `atl_change_percentage`, `atl_date`, `last_updated` |
| `coin_details` | `/coins/{id}` | one per valid coin id | 31 fields: `id`, `symbol`, `name`, `categories`, `description` (500 chars), `links`, `image`, `genesis_date`, sentiment votes, rank, USD market data, supply, `community_data`, `developer_data`, `last_updated` |
| `historical` | `/coins/{id}/market_chart` | one row for the first coin id | 11 fields: `coin_id`, `vs_currency`, `days`, `data_points`, `price_data`, `price_start`, `price_end`, `price_change`, `price_change_percentage`, `price_high`, `price_low` |
| `trending` | `/search/trending` | all 15 trending coins | 9 fields: `id`, `coin_id`, `name`, `symbol`, `market_cap_rank`, `thumb`, `large`, `score`, `price_btc` |
| `categories` | `/coins/categories` | up to `maxResults` (default 10) | 7 fields: `id`, `name`, `market_cap`, `market_cap_change_24h`, `volume_24h`, `top_3_coins`, `updated_at` |

Full field tables are in [references/output-fields.md](references/output-fields.md). Input details are in [references/actor-inputs.md](references/actor-inputs.md). Mode behavior, source endpoints and pricing are in [references/modes-and-pricing.md](references/modes-and-pricing.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`). The bundled CLI reads the token from the environment only and has no `--token` flag.
2. Install this skill:

```bash
npx skills add benthepythondev00/crypto-intelligence-skill --skill crypto-intelligence -y
```

3. Or connect through the Apify MCP endpoint:

`https://mcp.apify.com/?tools=benthepythondev/crypto-intelligence`

## How much does a run cost?

Live Store pricing checked on 2026-12-29. Two `PAY_PER_EVENT` records exist:

| Record | Effective since | Event | Free | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- | --- | --- |
| Current (created 2026-07-18) | `2026-08-02T08:39:49.000Z` | `apify-default-dataset-item` | `$0.001` | `$0.0009` | `$0.00085` | `$0.0008` |
| Current (created 2026-07-18) | `2026-08-02T08:39:49.000Z` | `apify-actor-start` | `$0.00005` | `$0.000045` | `$0.0000425` | `$0.00004` |
| Scheduled (created 2026-12-17) | `2027-01-01T00:00:00.000Z` | `apify-default-dataset-item` | `$0.0035` | `$0.0033` | `$0.0031` | `$0.0029` |
| Scheduled (created 2026-12-17) | `2027-01-01T00:00:00.000Z` | `apify-actor-start` | `$0.005` | `$0.00475` | `$0.0045` | `$0.00425` |

The live API lists Free, Bronze, Silver and Gold tiers; the Actor README states Platinum and Diamond match Gold. The Actor runs at 512 MB by default, so one run charges one Actor Start event (one event per started GB, minimum one). Cost examples on Free:

| Rows | Through 2026-12-31 | From 2027-01-01 |
| --- | --- | --- |
| 3 | `$0.00305` | `$0.0155` |
| 5 | `$0.00505` | `$0.0225` |
| 10 | `$0.01005` | `$0.040` |
| 15 (`trending`) | `$0.01505` | `$0.0575` |
| 100 | `$0.10005` | `$0.355` |

The live markdown twin showed `from $0.80 / 1,000 results` on 2026-12-29, the current Gold rate. Always state the estimate before the first paid run and cap every run with `maxTotalChargeUsd`. The bundled CLI picks the pricing record by date (`--as-of` overrides the date), defaults to `--max-results 10`, sends `memory=256` and sets `maxTotalChargeUsd` to the exact Free-rate estimate.

## Verified limits and traps

Checked against live build `1.0.14`, the live Store API, the Actor source and six live runs on 2026-12-29:

1. **Pricing changes on 2027-01-01.** The current record is `$0.001` per result plus `$0.00005` Actor Start on Free; the scheduled record created `2026-12-17T03:41:57.124Z` raises Free to `$0.0035` per result plus `$0.005` Actor Start. Both records are listed in live `pricingInfos`. Refresh the snapshot, tables and CLI constants after the switch.
2. **Actor Start is per started GB, minimum one.** At 256 MB or 512 MB a run charges 1 start event, and 1024 MB still charges 1. Verification runs at 256 MB recorded `chargedEventCounts` with 1 `apify-actor-start` event plus one `apify-default-dataset-item` per saved row.
3. **`maxResults` is 1 to 500 and only affects `markets` and `categories`.** The schema default and prefill are 10. The source falls back to 100 if `maxResults` is absent, so pass it explicitly. `prices` returns one row per found coin id, `coin_details` one row per valid coin id, `historical` one row, and `trending` always returns all 15 entries.
4. **`historical` uses only the first coin id.** `coinIds: ["bitcoin", "ethereum"]` returns one bitcoin row. `days` accepts 1 to 365. The live 7-day bitcoin run returned 169 hourly points; `market_caps` and `total_volumes` are fetched from CoinGecko but not emitted.
5. **Empty and error runs return a billed `no_results` row.** Any mode with zero rows, including an invalid coin id or an upstream non-200 such as HTTP 429, still ends `SUCCEEDED` and saves `{"status": "no_results", "message": "The run finished and found no results for this input."}`. That row is billed as one result. Check `row.get("status") == "no_results"` before reading metrics.
6. **`coin_id` type differs by mode.** It is a string in `prices` and `historical` (for example `"bitcoin"`) and an integer in `trending` (live example `54023`). In `categories`, `top_3_coins` is an array of coin image URLs, not symbols. `price_data` timestamps are milliseconds; `last_updated_at` in `prices` is Unix seconds.
7. **`coin_details` omits tickers and truncates description.** The Actor requests `tickers=true` from CoinGecko but does not emit tickers. `description` is cut to 500 characters. `links` carries `homepage`, the first 3 `blockchain_site` URLs, `repos_url`, `twitter_screen_name`, `telegram_channel` and `subreddit_url`. `community_data` and `developer_data` are mapped, but CoinGecko returned null values for bitcoin on 2026-12-29.
8. **Nullable upstream values pass through.** Live rows had `max_supply: null` for Ethereum and Tether, and `fully_diluted_valuation` can be null. Null means CoinGecko returned no value. `no_results` is the only sentinel row shape.
9. **Markets pagination paces requests.** `markets` reads up to 250 coins per page with `price_change_percentage=1h,24h,7d,30d` and sleeps 0.5 seconds between pages, so a 500-row run makes 2 page requests. The public CoinGecko endpoint is rate-limited; the Actor has no retry loop, so an upstream error surfaces as the `no_results` row.
10. **Local CLI filters run after the paid call.** `--min-price`, `--max-market-cap`, `--min-volume`, `--max-rank`, `--sort`, `--top` and the other local flags never lower the number of billed rows. Set `--max-results` to the exact number of rows needed before filtering.

## Quick start with the bundled script

The script uses only the Python standard library. Preview the request payload and cost cap without spending:

```bash
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py --dry-run
```

Fetch the top 3 coins by market cap:

```bash
export APIFY_TOKEN=...
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py \
  --mode markets --max-results 3
```

Quote bitcoin and ethereum in USD and EUR:

```bash
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py \
  --mode prices --coins bitcoin,ethereum --vs-currencies usd,eur
```

Screen large-cap gainers locally after an `markets` call:

```bash
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py \
  --mode markets --max-results 50 \
  --min-market-cap 1000000000 --max-rank 100 --min-change-24h 2 \
  --exclude-stablecoins --sort price_change_percentage_24h --desc --top 10
```

Other modes:

```bash
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py \
  --mode coin_details --coins bitcoin,ethereum
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py \
  --mode historical --coins bitcoin --vs-currency usd --days 30
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py --mode trending
python3 skills/crypto-intelligence/scripts/query_crypto_intelligence.py --mode categories --max-results 10
```

Run `--help` for all flags. `--as-of YYYY-MM-DD` prices a run under a chosen UTC date so you can see the pre- or post-2027-01-01 cap.

## Actor inputs

All 9 keys are optional. See [references/actor-inputs.md](references/actor-inputs.md) for the full table and defaults.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `mode` | string enum | `"markets"` | `prices`, `markets`, `coin_details`, `historical`, `trending` or `categories` |
| `coinIds` | array | `["bitcoin", "ethereum"]` | CoinGecko coin ids for `prices`, `coin_details` and `historical` |
| `vsCurrency` | string | `"usd"` | Quote currency for `markets` and `historical` |
| `vsCurrencies` | array | `["usd"]` | Quote currencies for `prices` |
| `category` | string | `""` | CoinGecko category slug filter for `markets` (for example `layer-1`) |
| `order` | string enum | `"market_cap_desc"` | `market_cap_desc`, `market_cap_asc`, `volume_desc`, `volume_asc`, `id_asc`, `id_desc` |
| `days` | integer | `7` | Historical window, 1 to 365 |
| `includeDetails` | boolean | `true` | Add market cap, 24h volume and 24h change in `prices` mode |
| `maxResults` | integer | `10` | Row cap (1 to 500) for `markets` and `categories` |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~crypto-intelligence/run-sync-get-dataset-items?timeout=300&memory=256&maxTotalChargeUsd=0.00305" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"mode":"markets","vsCurrency":"usd","order":"market_cap_desc","maxResults":3}'
```

## Workflow

1. Pick the mode that matches the task and confirm the output shape in the mode table.
2. Size `maxResults` or `coinIds` to the exact rows needed, because every saved row is billed.
3. Run `--dry-run` first to confirm the payload and `maxTotalChargeUsd` cap.
4. Run live, then check for the `no_results` sentinel before reading metrics.
5. Keep `id` or `coin_id` as the record key and note `last_updated` or `last_updated_at` in the answer.

## References

- [references/actor-inputs.md](references/actor-inputs.md): all 9 inputs, schema defaults, runtime rules and direct curl call.
- [references/output-fields.md](references/output-fields.md): every output key per mode, nullability, sentinel row and live sample values.
- [references/modes-and-pricing.md](references/modes-and-pricing.md): source endpoints, pagination, verified traps, live runs and both pricing records.
- [examples/input-markets-sample.json](examples/input-markets-sample.json): runnable top-coins input.
- [examples/input-prices-sample.json](examples/input-prices-sample.json): runnable multi-currency price input.
- [examples/input-historical-sample.json](examples/input-historical-sample.json): runnable 30-day bitcoin history input.
- [examples/real-sample-output.json](examples/real-sample-output.json): the 3 live rows from run `t82kXg1femv91OTPw` on 2026-12-29.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Crypto Intelligence on Apify](https://apify.com/benthepythondev/crypto-intelligence). Related Apify Actors: [CoinGecko Crypto Intelligence](https://apify.com/benthepythondev/coingecko-crypto-intelligence), [Binance Market Data Scraper](https://apify.com/benthepythondev/binance-market-data-scraper), [Yahoo Finance Scraper](https://apify.com/benthepythondev/yahoo-finance-scraper), [Stock Sentiment Intelligence](https://apify.com/benthepythondev/stock-sentiment-intelligence).
