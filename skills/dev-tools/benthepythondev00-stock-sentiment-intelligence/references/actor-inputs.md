# Actor inputs

The [Stock Sentiment Intelligence Actor](https://apify.com/benthepythondev/stock-sentiment-intelligence) (`benthepythondev/stock-sentiment-intelligence`, Actor id `KzHVThgkTQP46fASS`) reads 6 optional keys. Bounds and defaults below come from live build `1.0.21` (`sPjEZw5MawhAfDLd6`, finished 2026-12-11), the live Store API record and the Actor source in the `api_selling` checkout, checked on 2026-12-29.

| Key | Type | Default | Live bounds and behavior |
| --- | --- | --- | --- |
| `mode` | string | `trending` | One of `trending`, `specific_tickers`, `multi_source`. Schema enum lists those 3 values. |
| `filterType` | string | `all-stocks` | Trending filter. Schema enum has 11 values: `all-stocks`, `all-crypto`, `wallstreetbets`, `stocks`, `investing`, `cryptocurrency`, `pennystocks`, `options`, `daytrading`, `robinhood`, `stockmarket`. The Actor source `FILTERS` map also accepts `satoshistreetbets` and `spacs` through the API. Trending passes the raw value to `GET /filter/{filterType}`. |
| `tickers` | array of strings | none | Symbols for `specific_tickers`. The Actor uppercases and trims each entry and does not enforce a maximum length. Crypto symbols need the `.X` suffix from ApeWisdom, e.g. `BTC.X`. |
| `sources` | array of strings | `["wallstreetbets", "stocks", "investing"]` | Subreddit filters compared in `multi_source`. Unknown entries are skipped with a log warning. |
| `maxResults` | integer | `10` (prefill `10`) | Schema bounds: minimum `1`, maximum `500`. Used in `trending` and `multi_source`; ignored by `specific_tickers`. The Actor source does not clamp the value itself. |
| `includeCrypto` | boolean | `false` | In `trending` with `filterType` `all-stocks`, appends the first 20 rows of `all-crypto` after the stock rows, even when that exceeds `maxResults`. |

The schema lists no required keys (`required` is absent). There are no other input keys. Signal, mention count, ticker filter, sort and output size are not Actor inputs; unknown keys are ignored.

## Runtime defaults and platform behavior

- **Schema defaults observed through the API:** a live run with input `{"mode": "trending"}` stored `{"mode": "trending", "filterType": "all-stocks", "sources": ["wallstreetbets", "stocks", "investing"], "maxResults": 10, "includeCrypto": false}` and saved 10 rows (run `CkcbHRyVpMtSVWPrH`, dataset `hwTwdC5B3YEccenLT`, 2026-12-29). Pass every value explicitly in scripts so intent is visible.
- **`maxResults` in `specific_tickers`:** ignored. Each ticker produces exactly one row whether or not `maxResults` is smaller (verified with `tickers: ["NVDA", "ZZZZNOTREAL"], maxResults: 2` returning 2 rows in run `ieZxtAOGuHP4H8ubx`).
- **`maxResults` in `multi_source`:** each known source contributes `maxResults // len(sources)` rows from page 1, where `len(sources)` counts every entry in the input array, including unknown ones. With `sources: ["wallstreetbets", "stocks"]` and `maxResults: 4`, 2 rows came from each source (run `K4ZAD5IU2T2SPaI1U`). When the division is below 1, no source returns rows and the Actor pushes its `no_results` sentinel row instead.
- **`includeCrypto`:** run `RgNWzIYpDg0S7xold` (dataset `LPFguxZHHdaxlAveL`) used `{"mode":"trending","filterType":"all-stocks","maxResults":1,"includeCrypto":true}` and saved 21 rows: 1 `all-stocks` row plus 20 `all-crypto` rows. It runs only when `filterType` is `all-stocks`.
- **Empty or skipped run:** when zero rows are pushed, the Actor wraps its result in `_no_results_row()` and saves one sentinel row `{"status": "no_results", "message": "The run finished and found no results for this input."}`; the run still ends `SUCCEEDED` (runs `RzArChgQvOgBKNLg7` with `sources: ["notasubreddit"]` and `wMtZ4FNQMho7cu6NA` with `sources: []`).
- **Invalid `mode`:** the source has no `else` branch for an unknown mode, so an unknown value pushes zero rows and produces the same `no_results` sentinel row. The CLI rejects unknown modes.

## Request mapping and upstream behavior

1. The Actor creates one `httpx.AsyncClient` with a 30 second timeout, `User-Agent: StockSentimentIntelligence/1.0` and `Accept: application/json`, and calls `https://apewisdom.io/api/v1.0/filter/{filter}` with no authentication.
2. **`trending`:** starts at page 1, pushes rows until `maxResults` is reached or the API returns no results. While `page < data["pages"]`, it requests `?page={page+1}`. The live API ignores the `?page=` query parameter and returns `current_page: 1` every time; the documented pagination path is `/filter/{filter}/page/{N}`. The Actor never uses that path, so any `maxResults` above 100 repeats page 1 rows. Keep `trending` requests at 100 rows or below.
3. **`specific_tickers`:** for each symbol it fetches page 1 of `all-stocks` (100 rows) and scans for an exact ticker match, then fetches page 1 of `all-crypto` (99 rows) if not found. Found rows get `source` `all-stocks` or `all-crypto`. Missing symbols get the 6-key `NOT_FOUND` row with `source: not_found`. The loop sleeps 0.5 seconds after each ticker.
4. **`multi_source`:** for each known source it fetches page 1 of that filter, pushes `results[: maxResults // len(sources)]` rows tagged with `source`, and sleeps 0.5 seconds between sources. Unknown source names are skipped before any request.
5. **`trending` with `includeCrypto`:** after the stock loop, it fetches page 1 of `all-crypto` and pushes the first 20 results tagged `all-crypto`, without checking `maxResults`.
6. The Actor needs no Reddit or ApeWisdom login, API key or cookie. Its run permission is `LIMITED_PERMISSIONS` with `datasets.write` only.

## Live runs on 2026-12-29 (build `1.0.21`, 512 MB)

| Label | Run | Dataset | Input | Rows | Status | Charged events |
| --- | --- | --- | --- | --- | --- | --- |
| sample trending | `iluf4lMlqAP9oocfg` | `FJ2cHeetTohdgnEdt` | `{"mode":"trending","filterType":"all-stocks","maxResults":10,"includeCrypto":false}` | 10 | `SUCCEEDED` | start 1, item 10 |
| default input | `CkcbHRyVpMtSVWPrH` | `hwTwdC5B3YEccenLT` | `{"mode":"trending"}` (stored with schema defaults) | 10 | `SUCCEEDED` | start 1, item 10 |
| tickers | `ieZxtAOGuHP4H8ubx` | `XvJOSAoPrxkfuRxcH` | `{"mode":"specific_tickers","tickers":["NVDA","ZZZZNOTREAL"],"maxResults":2}` | 2 | `SUCCEEDED` | start 1, item 2 |
| tickers crypto | `Y56MouE7mYydzqR9Y` | `v0lzUpZsPVUE389Jm` | `{"mode":"specific_tickers","tickers":["BTC","BTC.X"],"maxResults":2}` | 2 | `SUCCEEDED` | start 1, item 2 |
| multi-source | `K4ZAD5IU2T2SPaI1U` | `63ETZrIrEu6GKLekJ` | `{"mode":"multi_source","sources":["wallstreetbets","stocks"],"maxResults":4}` | 4 | `SUCCEEDED` | start 1, item 4 |
| empty source | `RzArChgQvOgBKNLg7` | `3AZAnsk5JX8ZbwOCy` | `{"mode":"multi_source","sources":["notasubreddit"],"maxResults":3}` | 1 sentinel | `SUCCEEDED` | start 1, item 1 |
| empty sources array | `wMtZ4FNQMho7cu6NA` | `KNDios7XXillkaZLD` | `{"mode":"multi_source","sources":[],"maxResults":3}` | 1 sentinel | `SUCCEEDED` | start 1, item 1 |
| include crypto | `RgNWzIYpDg0S7xold` | `LPFguxZHHdaxlAveL` | `{"mode":"trending","filterType":"all-stocks","maxResults":1,"includeCrypto":true}` | 21 | `SUCCEEDED` | start 1, item 21 |
| earlier 5-row run | `BvGiab3jyoVeUvEh7` | `JCC8Ap5Lg1zwvtDlG` | `{"mode":"trending","filterType":"all-stocks","maxResults":5,"includeCrypto":false}` | 5 | `SUCCEEDED` | start 1, item 5 |

Run durations on 2026-12-29 ranged from 2.1 to 6.0 seconds. All eight verification runs ended with exit code 0 and every pushed row, including the sentinel row, was billed as an `apify-default-dataset-item` event. `sources: []` did not crash because the loop over sources never executed.

Direct ApeWisdom probes on 2026-12-29 confirmed the pagination trap:

- `GET /filter/all-stocks` returned HTTP 200 with `count: 633`, `pages: 7`, `current_page: 1` and 100 rows from `SPY` to `API`.
- `GET /filter/all-stocks?page=2` and `?page=3` returned `current_page: 1` and the same 100 rows (`SPY` to `API`).
- `GET /filter/all-stocks/page/2` returned `current_page: 2` with 100 rows from `LZM` to `WU`.
- `GET /filter/all-stocks/NVDA` returned the full page 1 list starting with `SPY`, so the ticker path is not a single-symbol lookup.

## Pricing and cost math

The Actor is `PAY_PER_EVENT` effective `2026-12-17T21:29:08.000Z`.

| Plan | `apify-default-dataset-item` | `apify-actor-start` |
| --- | --- | --- |
| Free | `$0.004` | `$0.005` |
| Bronze | `$0.0036` | `$0.0045` |
| Silver | `$0.0034` | `$0.00425` |
| Gold | `$0.0032` | `$0.004` |
| Platinum (`PLATINUM` in owner record) | `$0.0032` | `$0.004` |
| Diamond (`DIAMOND` in owner record) | `$0.0032` | `$0.004` |

The public Store API and markdown twin expose the Free through Gold tiers; the authenticated owner pricing record also declares Platinum and Diamond at the Gold rates. The Store markdown shows `from $3.20 / 1,000 results`. The default run memory is 512 MB, so one start event is billed per run.

Free-plan worst-case cost is `rows * $0.004 + $0.005`:

| Request | Max rows | Estimate | CLI cap (`+$0.001`) |
| --- | --- | --- | --- |
| `trending`, `maxResults: 10` | 10 | `$0.045` | `$0.046` |
| `trending`, `maxResults: 1`, `includeCrypto: true` | 21 | `$0.089` | `$0.090` |
| `specific_tickers`, 2 tickers | 2 | `$0.013` | `$0.014` |
| `multi_source`, 2 sources, `maxResults: 4` | 4 | `$0.021` | `$0.022` |
| `multi_source`, 3 sources, `maxResults: 2` | 1 sentinel | `$0.009` | `$0.010` |
| empty source or empty list | 1 sentinel | `$0.009` | `$0.010` |

State the estimate before the first run and pass `maxTotalChargeUsd` in the URL query string, never in the JSON body. Failed API requests that never start the Actor cost nothing; a run that starts and saves zero rows still saves the sentinel row and costs `$0.009`.

## CLI behavior

`skills/stock-sentiment-intelligence/scripts/query_stock_sentiment.py` builds minimal payloads per mode: `trending` sends `mode`, `filterType`, `maxResults` and `includeCrypto`; `specific_tickers` sends `mode` and uppercased `tickers`; `multi_source` sends `mode`, `sources` and `maxResults`. The CLI validates `maxResults` 1 to 500 to match the published schema, validates filter types and sources against the 13 values the Actor code knows, rejects empty ticker lists, computes the worst-case charged rows above, and adds a `$0.001` buffer to `maxTotalChargeUsd` unless `--max-charge-usd` is set. Local filters run after the paid call.
