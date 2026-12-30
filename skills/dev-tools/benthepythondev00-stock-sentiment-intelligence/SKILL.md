---
name: stock-sentiment-intelligence
description: Track which stocks and crypto tickers Reddit is talking about through the Stock Sentiment Intelligence Apify Actor. Returns one flat JSON row per ticker with 24-hour mentions, upvotes, rank and rank change, mention growth percent, engagement ratio and a STRONG_BULLISH to STRONG_BEARISH signal aggregated from ApeWisdom across WallStreetBets, r/stocks, r/investing and other Reddit communities. Use for retail sentiment monitoring, trending ticker scans, watchlist checks, quant research, dashboards and agent workflows with a bundled standard-library Python CLI.
license: MIT
---

# Stock Sentiment Intelligence

## What does this skill return?

[Stock Sentiment Intelligence](https://apify.com/benthepythondev/stock-sentiment-intelligence) is an Apify Actor that reads the public [ApeWisdom API](https://apewisdom.io/api/) (`https://apewisdom.io/api/v1.0/filter/{filter}`) and returns one flat JSON row per Reddit-trending stock or crypto ticker. Each row reports 24-hour mentions, upvotes, rank and rank change, mention growth percent, engagement ratio, a sentiment signal and a run timestamp. It supports three modes: a ranked leaderboard (`trending`), a per-symbol lookup (`specific_tickers`) and a side-by-side community comparison (`multi_source`). Verified against live Actor id `KzHVThgkTQP46fASS` and build `1.0.21` on 2026-12-29.

The `sentiment_signal` is a mention-momentum and rank-momentum label computed from Reddit mention and upvote counts. It is not a language-model reading of post text and it does not use price data.

## When to use this skill

- Find which stocks or crypto tickers Reddit talked about most in the last 24 hours for a filter such as `all-stocks`, `all-crypto`, `wallstreetbets`, `stocks` or `investing`.
- Look up one or more symbols and get one row per ticker, including a `NOT_FOUND` row when a symbol is outside the current top page.
- Compare communities such as `wallstreetbets`, `stocks` and `investing` in one run with the `source` column tagging every row.
- Feed a dashboard, spreadsheet, database or agent workflow with clean JSON rows and monitor `mentions_24h`, `mention_change_pct`, `rank_change` and `sentiment_signal` between runs.

## When not to use it

- **Post or comment text sentiment:** the Actor never reads Reddit posts or comments; it aggregates ApeWisdom mention and upvote counts. Use a text-scraping Actor when you need the wording of posts.
- **Price, volume or fundamentals:** rows contain no prices, candles, market caps or financials. They measure attention, not valuation.
- **Historical time series:** every run returns the current 24-hour snapshot of the upstream API. Save rows yourself (each row has `scraped_at`) to build a history.
- **Symbols outside the top 100:** `specific_tickers` scans page 1 of `all-stocks` (100 rows) and page 1 of `all-crypto` (99 rows) only. A ticker that is not on those pages returns `NOT_FOUND` even when ApeWisdom tracks it deeper in the ranking.
- **More than 100 leaderboard rows per run:** `trending` asks the API for `?page=N`, but the live API ignores that parameter and returns page 1 again (it paginates at `/page/N`). Values above 100 loop the same 100 rows. Use `maxResults` at or below 100 or run several filters.
- **Investment advice:** rows are aggregated social attention signals and can lag or change. They are not a recommendation.

## Output fields

Every standard row has 13 keys (see [references/output-fields.md](references/output-fields.md)):

| Field | Type | Meaning |
| --- | --- | --- |
| `ticker` | string | Symbol as published by ApeWisdom, e.g. `NVDA`, `SPY` or `BTC.X` |
| `name` | string or null | Company or asset name with `&amp;` decoded to `&` |
| `rank` | integer | Current rank in the selected filter (1 is highest) |
| `mentions_24h` | integer | Mentions in the last 24 hours (upstream `mentions`) |
| `upvotes_24h` | integer | Upvotes in the last 24 hours (upstream `upvotes`) |
| `rank_24h_ago` | integer or null | Rank 24 hours earlier; `0` and `null` are possible |
| `mentions_24h_ago` | integer or null | Mentions 24 hours earlier |
| `mention_change_pct` | number | Percent growth in mentions; `0` when the earlier count is `0` or `null` |
| `rank_change` | integer | `rank_24h_ago - rank`; positive means the ticker moved up; `0` when `rank_24h_ago` is `0` or `null` |
| `engagement_ratio` | number | `round(upvotes / mentions, 2)`, or `0` when mentions are `0` |
| `sentiment_signal` | string | `STRONG_BULLISH`, `BULLISH`, `NEUTRAL`, `BEARISH`, `STRONG_BEARISH` or `NOT_FOUND` |
| `source` | string | Filter or subreddit that produced the row, or `not_found` |
| `scraped_at` | string | ISO 8601 UTC timestamp written by the Actor for each row |

Edge rows have fewer keys:

- **`NOT_FOUND` ticker row (6 keys):** `ticker`, `name` (`null`), `mentions_24h` (`0`), `sentiment_signal` (`NOT_FOUND`), `source` (`not_found`), `scraped_at`.
- **Empty-run sentinel row (2 keys):** `status` (`no_results`) and `message`. The run still ends `SUCCEEDED`.

## How the sentiment signal is calculated

Signals are evaluated in this order on the row values, so a large mention jump with a falling rank is not bullish:

| Rule | `sentiment_signal` |
| --- | --- |
| `mention_change_pct > 50` and `rank_change > 0` | `STRONG_BULLISH` |
| `mention_change_pct > 20` and `rank_change >= 0` | `BULLISH` |
| `mention_change_pct < -50` and `rank_change < 0` | `STRONG_BEARISH` |
| `mention_change_pct < -20` and `rank_change <= 0` | `BEARISH` |
| Anything else | `NEUTRAL` |

Verified on 2026-12-29 in live dataset `JCC8Ap5Lg1zwvtDlG` (run `BvGiab3jyoVeUvEh7`): `NVDA` rose 275% in mentions and still returned `NEUTRAL` because its rank slipped by 1. In the committed 10-row sample from run `iluf4lMlqAP9oocfg`, `QQQ` gained 34.78% in mentions with `rank_change` -1 and returned `NEUTRAL`.

## Actor inputs

The Actor reads 6 optional keys (full schema, defaults and cost math in [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `mode` | string | `trending` | `trending`, `specific_tickers` or `multi_source` |
| `filterType` | string | `all-stocks` | Trending filter: `all-stocks`, `all-crypto`, `wallstreetbets`, `stocks`, `investing`, `cryptocurrency`, `pennystocks`, `options`, `daytrading`, `robinhood`, `stockmarket`; the code also accepts `satoshistreetbets` and `spacs` through the API |
| `tickers` | array of strings | none | Symbols for `specific_tickers`, uppercased and trimmed by the Actor; crypto tickers carry the `.X` suffix, e.g. `BTC.X` |
| `sources` | array of strings | `["wallstreetbets", "stocks", "investing"]` | Filters compared in `multi_source`; unknown names are skipped |
| `maxResults` | integer | `10` | Schema bounds 1 to 500, applied in `trending` and `multi_source` only |
| `includeCrypto` | boolean | `false` | In `trending` with `filterType` `all-stocks`, appends up to 20 `all-crypto` rows beyond `maxResults` |

## What does a run cost?

The Actor is pay per event, effective `2026-12-17T21:29:08.000Z`. The public Store API and markdown twin list four plan tiers:

| Plan | Per saved row | Per Actor Start |
| --- | --- | --- |
| Free | `$0.004` | `$0.005` |
| Bronze | `$0.0036` | `$0.0045` |
| Silver | `$0.0034` | `$0.00425` |
| Gold | `$0.0032` | `$0.004` |

The authenticated owner pricing record also declares Platinum and Diamond at the Gold rates, and the Store markdown shows `from $3.20 / 1,000 results`. The default run memory is 512 MB, so a run bills one start event. Free-plan ceiling examples:

- 10-row `trending` run: 10 x `$0.004` + `$0.005` = `$0.045`; the bundled CLI sends `maxTotalChargeUsd=0.046`.
- `specific_tickers` with 2 tickers: 2 rows (found or `NOT_FOUND`), `$0.013`; cap `$0.014`.
- `trending`, `maxResults: 1`, `includeCrypto: true`: 1 stock row plus 20 crypto rows = 21 rows, `$0.089`; cap `$0.090`. Verified in run `RgNWzIYpDg0S7xold`.
- Empty or skipped run: one `no_results` sentinel row, `$0.009`; verified in run `RzArChgQvOgBKNLg7`.
- `multi_source` with 2 sources and `maxResults: 4`: `4 // 2 = 2` rows per source, 4 rows, `$0.021`.

Put `maxTotalChargeUsd` in the URL query string, never in the JSON body, and state the estimate before the first paid call. A run above 100 rows in `trending` mode repeats page 1 because of the pagination trap above.

## Install and CLI quick start

```bash
npx skills add benthepythondev00/stock-sentiment-intelligence-skill --skill stock-sentiment-intelligence -y
export APIFY_TOKEN=<your Apify API token>
```

Preview the exact request and cap without spending:

```bash
python3 skills/stock-sentiment-intelligence/scripts/query_stock_sentiment.py \
  --mode trending --filter-type all-stocks --max-results 10 --dry-run
```

Run it live and filter rows locally after the paid call:

```bash
python3 skills/stock-sentiment-intelligence/scripts/query_stock_sentiment.py \
  --mode trending --filter-type wallstreetbets --max-results 10 --dry-run
python3 skills/stock-sentiment-intelligence/scripts/query_stock_sentiment.py \
  --mode trending --filter-type wallstreetbets --max-results 10 \
  --signal STRONG_BULLISH,BULLISH --min-mentions 20 \
  --sort mentions-desc --top 5 --output rows.json
```

More CLI examples:

```bash
# Specific tickers, one row each (a missing symbol returns NOT_FOUND)
python3 skills/stock-sentiment-intelligence/scripts/query_stock_sentiment.py \
  --mode specific_tickers --tickers NVDA TSLA BTC.X --dry-run

# Compare two communities, 2 rows per source
python3 skills/stock-sentiment-intelligence/scripts/query_stock_sentiment.py \
  --mode multi_source --sources wallstreetbets stocks --max-results 4 --dry-run
```

Useful flags: `--mode`, `--filter-type`, `--tickers`, `--sources`, `--max-results` (1 to 500, default 10), `--include-crypto`, `--signal` (comma-separated), `--exclude-not-found`, `--min-mentions`, `--min-upvotes`, `--min-mentions-change`, `--source`, `--ticker` (local ticker filter), `--dedupe-by-ticker`, `--sort` (`source`, `ticker`, `rank-asc`, `mentions-desc`, `mentions-change-desc`, `engagement-desc`), `--top`, `--max-charge-usd`, `--timeout`, `--output`, `--dry-run`. Local filters run after the Actor returns rows and do not lower its charge.

## Direct synchronous API example

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~stock-sentiment-intelligence/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.046&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"mode":"trending","filterType":"all-stocks","maxResults":10,"includeCrypto":false}'
```

## Verified limits and traps (2026-12-29)

1. **Pagination path mismatch:** the Actor requests `/filter/{filter}?page=N`; direct probes of `?page=2` and `?page=3` returned `current_page: 1` with the same 100 rows (`SPY` to `API`), while `/filter/all-stocks/page/2` returned page 2 (`LZM` to `WU`). Keep `trending` `maxResults` at 100 or below; runs of 10, 5 and 1 returned the expected row counts.
2. **`maxResults` is ignored in `specific_tickers` and is not clamped in source:** every ticker produces exactly one row (sentiment or `NOT_FOUND`), and the CLI validates 1 to 500 to match the published schema.
3. **`includeCrypto` overflows `maxResults`:** run `RgNWzIYpDg0S7xold` with `maxResults: 1` and `includeCrypto: true` saved 21 rows (1 `all-stocks` row plus 20 `all-crypto` rows) and charged 21 item events.
4. **Crypto tickers need the `.X` suffix:** run `Y56MouE7mYydzqR9Y` with `["BTC", "BTC.X"]` returned `BTC` as `NOT_FOUND` and `BTC.X` as a normal `all-crypto` row (`rank` 1, 77 mentions).
5. **`multi_source` divides `maxResults` by the full `sources` length:** 2 sources with `maxResults: 4` gave 2 rows per source (run `K4ZAD5IU2T2SPaI1U`). When the division rounds to 0, or every source is unknown or empty, the Actor saves one `no_results` sentinel row and still ends `SUCCEEDED` (runs `RzArChgQvOgBKNLg7` and `wMtZ4FNQMho7cu6NA`).
6. **`maxResults` default is 10 through the platform:** an API run with input `{"mode": "trending"}` stored `{"mode": "trending", "filterType": "all-stocks", "sources": ["wallstreetbets", "stocks", "investing"], "maxResults": 10, "includeCrypto": false}` and saved 10 rows (run `CkcbHRyVpMtSVWPrH`).
7. **Sentinel and `NOT_FOUND` rows are billed items:** both appear in the default dataset and both count toward `apify-default-dataset-item` events.
8. **`specific_tickers` scans page 1 only and waits 0.5 seconds per ticker:** each ticker checks page 1 of `all-stocks` and then page 1 of `all-crypto`. Long ticker lists cost one row each and take a few seconds.

## Workflow

1. Pick a mode and filter. Start with `--dry-run` to read the exact payload, row ceiling and cap.
2. State the cost estimate, then run with `maxTotalChargeUsd` set by the CLI.
3. Check for edge rows: `status: no_results` means nothing matched that input; `sentiment_signal: NOT_FOUND` means the ticker was not on the scanned page.
4. Filter locally by signal, mentions, upvotes, mention growth, source or ticker, and deduplicate repeated tickers from multi-page loops.
5. Save rows with `scraped_at` to build a time series, and compare `mentions_24h`, `mention_change_pct`, `rank` and `sentiment_signal` between runs.
6. Cite [ApeWisdom](https://apewisdom.io/) as the upstream mention source and keep the attribution to [Stock Sentiment Intelligence](https://apify.com/benthepythondev/stock-sentiment-intelligence) when sharing rows.

## References

- [references/actor-inputs.md](references/actor-inputs.md): all 6 input keys, schema defaults, runtime behavior, pagination trap, retries, live pricing tiers, cost math, cap behavior and dated live runs.
- [references/output-fields.md](references/output-fields.md): all 13 fields, the 6-key `NOT_FOUND` row, the 2-key sentinel row, formulas, null rules and live sample statistics.
- [references/apewisdom-notes.md](references/apewisdom-notes.md): upstream endpoint, response shape, filters, pagination, ticker suffixes, rates, freshness, attribution and monitoring recipe.
- [examples/input-sample.json](examples/input-sample.json): runnable Actor input for the committed 10-row sample.
- [examples/real-sample-output.json](examples/real-sample-output.json): 10 live rows from run `iluf4lMlqAP9oocfg`.
- [scripts/query_stock_sentiment.py](scripts/query_stock_sentiment.py): standard-library CLI with dry-run, cost caps, local filters and sorted JSON output.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Stock Sentiment Intelligence on Apify](https://apify.com/benthepythondev/stock-sentiment-intelligence). Connect through MCP: https://mcp.apify.com/?tools=benthepythondev/stock-sentiment-intelligence. API tokens: https://console.apify.com/account/integrations.

Related Apify Actors: [Reddit Buying Intent Radar](https://apify.com/benthepythondev/reddit-buying-intent-radar), [Reddit Scraper](https://apify.com/benthepythondev/reddit-scraper), [CoinGecko Trending Search Scraper](https://apify.com/benthepythondev/coingecko-trending-search-scraper), [Binance Market Data Scraper](https://apify.com/benthepythondev/binance-market-data-scraper).

The Actor and this skill are independent and not affiliated with ApeWisdom, Reddit or any exchange. ApeWisdom aggregates public Reddit mention and upvote counts; review the ApeWisdom [API page](https://apewisdom.io/api/) before high-volume or commercial reuse. Rows are social attention data, not financial advice, and they are not investment advice either.
