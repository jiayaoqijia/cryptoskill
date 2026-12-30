# ApeWisdom data notes

The [Stock Sentiment Intelligence Actor](https://apify.com/benthepythondev/stock-sentiment-intelligence) reads the public [ApeWisdom API](https://apewisdom.io/api/) with no login, API key or cookie. This page records the upstream shape, pagination, coverage and limits observed on 2026-12-29 so agents can interpret rows and avoid the Actor's known traps.

## Endpoint and response shape

- Base call: `GET https://apewisdom.io/api/v1.0/filter/{filter}` with `User-Agent: StockSentimentIntelligence/1.0` and `Accept: application/json`, 30 second timeout.
- Response JSON keys: `count` (total tickers), `pages` (page count), `current_page`, `results`.
- Each result has 7 upstream keys: `rank`, `ticker`, `name`, `mentions`, `upvotes`, `rank_24h_ago`, `mentions_24h_ago`. The Actor maps `mentions` to `mentions_24h` and `upvotes` to `upvotes_24h`, decodes `&amp;` in `name`, and adds `mention_change_pct`, `rank_change`, `engagement_ratio`, `sentiment_signal`, `source` and `scraped_at`.
- Upstream counts can be integers or numeric strings and `mentions_24h_ago` can be `null`; the Actor normalises missing values to `0` and computes growth only when the earlier count is greater than `0`.
- Rows are ranked by mentions in the last 24 hours for the chosen filter. Crypto tickers from `all-crypto` end with `.X` (`BTC.X`, `ETH.X`, `SOL.X`).

## Pagination trap

The API documentation states that responses are 100 rows per page and to navigate with `https://apewisdom.io/api/v1.0/filter/{filter}/page/{pageNbr}`. In direct probes on 2026-12-29:

| Probe | Response | Rows | First to last ticker |
| --- | --- | --- | --- |
| `/filter/all-stocks` | HTTP 200, count 633, pages 7, current 1 | 100 | `SPY` to `API` |
| `/filter/all-stocks?page=1` | HTTP 200, count 633, pages 7, current 1 | 100 | `SPY` to `API` |
| `/filter/all-stocks?page=2` | HTTP 200, current 1 | 100 | `SPY` to `API` (same rows) |
| `/filter/all-stocks?page=3` | HTTP 200, current 1 | 100 | `SPY` to `API` (same rows) |
| `/filter/all-stocks?page=7` | HTTP 200, current 1 | 100 | `SPY` to `API` (same rows) |
| `/filter/all-stocks/page/2` | HTTP 200, current 2 | 100 | `LZM` to `WU` |
| `/filter/all-stocks?page=2&limit=100` | HTTP 200, current 1 | 100 | `SPY` to `API` |
| `/filter/all-stocks/NVDA` | HTTP 200, current 1 | 100 | `SPY` to `API` (not a single ticker) |

The Actor builds `?page={page}` for `trending` pages above 1, so the live API returns page 1 again and the Actor repeats rows once `maxResults` exceeds 100. Its loop still stops at `maxResults` or when `page >= pages`. Keep `trending` runs at `maxResults` 100 or below, or run separate filters per slice. `specific_tickers` does not rely on pagination: it checks page 1 of `all-stocks` (top 100) and page 1 of `all-crypto` (99 rows), so deeper symbols come back `NOT_FOUND`.

## Filters and coverage

- Schema `filterType` enum (11 values): `all-stocks`, `all-crypto`, `wallstreetbets`, `stocks`, `investing`, `cryptocurrency`, `pennystocks`, `options`, `daytrading`, `robinhood`, `stockmarket`.
- Actor source `FILTERS` map also includes `satoshistreetbets` and `spacs`. Direct probe `/filter/spacs` returned HTTP 200 with count 22 and 22 rows on 2026-12-29. The CLI accepts all 13 values; the Console dropdown shows only the 11 schema values.
- Direct probe `/filter/all-crypto` returned HTTP 200 with count 99, pages 1, 99 rows from `BTC.X` to `TACO.X`.
- Direct probe `/filter/wallstreetbets` returned HTTP 200 with count 492, pages 5, 100 rows starting at `SPY`.
- Direct probe `/filter/notarealfilter` returned HTTP 200 with `{"count": 0, "pages": 0, "current_page": 1, "results": []}`; the Actor would then push its `no_results` sentinel row. An unknown `multi_source` source name is skipped by the Actor before any request.
- The public site page `https://apewisdom.io/` and documentation page `https://apewisdom.io/api/` both answered HTTP 200 and describe ApeWisdom as Reddit and WallStreetBets mention tracking for stocks and crypto boards.

## Rates, freshness and attribution

- Upstream values are rolling 24-hour mention and upvote aggregates for boards such as r/wallstreetbets, r/stocks and r/investing; `rank_24h_ago` and `mentions_24h_ago` compare against the prior day. Data can lag or change between calls.
- The Actor pauses 0.5 seconds after each ticker in `specific_tickers` and after each source in `multi_source`; it does not pause between `trending` pages.
- There is no authentication, no API key and no documented quota on the public ApeWisdom endpoint; do not hammer it. Use the Actor's `maxTotalChargeUsd` cap and keep verification runs modest.
- Attribution: cite ApeWisdom (`https://apewisdom.io/`) as the upstream mention source and Reddit as the communities measured when publishing rows. The Actor and this skill are independent and not affiliated with ApeWisdom, Reddit or any exchange. Rows are social attention data, not financial or investment advice.
- Review the ApeWisdom [API page](https://apewisdom.io/api/) and terms before high-volume or commercial reuse; the endpoint details above were verified on 2026-12-29 and may change.

## Monitoring recipe

1. Save a fixed trending input such as `{"mode":"trending","filterType":"all-stocks","maxResults":100}` with an Apify Task or schedule.
2. Save each run's rows with their `scraped_at` timestamp to your own table; do not expect a historical endpoint from the Actor.
3. Compare `rank`, `mentions_24h`, `mention_change_pct`, `rank_change` and `sentiment_signal` against the previous snapshot to spot new entrants and signal flips.
4. Use `specific_tickers` on the watchlist symbols that appear on page 1 of `all-stocks` or `all-crypto`; for others rely on `trending` filters.
5. Alert only after checking the signal rule that fired, and keep the 24-hour rolling window in mind before reading a single run as a trend.
