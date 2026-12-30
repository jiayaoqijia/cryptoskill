# Output fields

Every standard [Stock Sentiment Intelligence](https://apify.com/benthepythondev/stock-sentiment-intelligence) row has 13 keys. Field names, formulas and edge rows below come from the live build `1.0.21` (`sPjEZw5MawhAfDLd6`) source and from live run datasets fetched on 2026-12-29.

| Field | Type | Source and rules |
| --- | --- | --- |
| `ticker` | string | Upstream `ticker`. Stock examples: `NVDA`, `SPY`. Crypto tickers carry the `.X` suffix: `BTC.X`, `ETH.X`. |
| `name` | string or null | Upstream `name` with every `&amp;` replaced by `&`; `null` on `NOT_FOUND` rows. |
| `rank` | integer | Upstream `rank` in the selected filter; `1` is the most mentioned ticker. |
| `mentions_24h` | integer | Upstream `mentions` (last 24 hours). |
| `upvotes_24h` | integer | Upstream `upvotes` (last 24 hours). |
| `rank_24h_ago` | integer or null | Upstream `rank_24h_ago`; can be `0` or `null` for newly tracked tickers. |
| `mentions_24h_ago` | integer or null | Upstream `mentions_24h_ago`; can be `null`. |
| `mention_change_pct` | number | `round(((mentions_24h - mentions_24h_ago) / mentions_24h_ago) * 100, 2)` when `mentions_24h_ago > 0`, otherwise `0`. |
| `rank_change` | integer | `rank_24h_ago - rank` when `rank_24h_ago > 0`, otherwise `0`. Positive values mean the ticker moved up the ranking. |
| `engagement_ratio` | number | `round(upvotes_24h / mentions_24h, 2)` when `mentions_24h > 0`, otherwise `0`. |
| `sentiment_signal` | string | `STRONG_BULLISH`, `BULLISH`, `NEUTRAL`, `BEARISH`, `STRONG_BEARISH` or `NOT_FOUND`. Rules below. |
| `source` | string | Filter or subreddit that produced the row (`all-stocks`, `wallstreetbets`, `stocks`, `all-crypto`, ...), or `not_found`. |
| `scraped_at` | string | ISO 8601 UTC timestamp written by the Actor for each row, for example `2026-12-29T21:40:56.903936+00:00`. |

The schema built into the Actor describes one dataset with a single object type. Rows are flat JSON objects with no nested fields.

## Sentiment signal rules

Evaluated in this exact order (the first match wins):

1. `mention_change_pct > 50` and `rank_change > 0`: `STRONG_BULLISH`
2. `mention_change_pct > 20` and `rank_change >= 0`: `BULLISH`
3. `mention_change_pct < -50` and `rank_change < 0`: `STRONG_BEARISH`
4. `mention_change_pct < -20` and `rank_change <= 0`: `BEARISH`
5. Otherwise: `NEUTRAL`

Consequences worth knowing:

- A big mention jump with a falling rank is `NEUTRAL`. Live run `BvGiab3jyoVeUvEh7` row `NVDA` had `mentions_24h: 180`, `mentions_24h_ago: 48`, `mention_change_pct: 275`, `rank_change: -1` and `sentiment_signal: NEUTRAL`.
- A rank that did not change (`rank_change: 0`) can still be `BULLISH` once mention growth exceeds 20 percent. Live sample row `SPY` had +40.38% mentions, `rank_change: 0` and `BULLISH`.
- Newly tracked tickers whose earlier mention count is `null` get `mention_change_pct: 0`. Live run `K4ZAD5IU2T2SPaI1U` row `VOO` had `mentions_24h_ago: null`, `mention_change_pct: 0`, `rank_change: 84` and `NEUTRAL`.
- A ticker whose mentions fell more than 20 percent with a worse rank reads `BEARISH`, as in live sample row `NVDA` (-27.96%, `rank_change: -1`).

## Edge rows

**`NOT_FOUND` ticker row (6 keys)** appears in `specific_tickers` mode when a symbol is not on page 1 of `all-stocks` or page 1 of `all-crypto`. Verified in run `ieZxtAOGuHP4H8ubx`:

```json
{
  "ticker": "ZZZZNOTREAL",
  "name": null,
  "mentions_24h": 0,
  "sentiment_signal": "NOT_FOUND",
  "source": "not_found",
  "scraped_at": "2026-12-29T21:41:02.315670+00:00"
}
```

The row omits `rank`, `upvotes_24h`, `rank_24h_ago`, `mentions_24h_ago`, `mention_change_pct`, `rank_change` and `engagement_ratio`. It is still billed as one dataset item. Crypto symbols need the `.X` suffix: run `Y56MouE7mYydzqR9Y` returned `NOT_FOUND` for `BTC` and a full row for `BTC.X`.

**`no_results` sentinel row (2 keys)** appears when the Actor pushed zero rows (for example `multi_source` with only unknown or empty sources, or a filter with no upstream results). Verified in runs `RzArChgQvOgBKNLg7` (unknown source) and `wMtZ4FNQMho7cu6NA` (empty sources list):

```json
{
  "status": "no_results",
  "message": "The run finished and found no results for this input."
}
```

The run ends `SUCCEEDED` with exit code 0 and the sentinel row is billed as one dataset item. Local filters such as `--signal` drop sentinel rows because they have no `sentiment_signal`.

## Live sample statistics

The committed 10-row sample comes from run `iluf4lMlqAP9oocfg` (dataset `FJ2cHeetTohdgnEdt`, input `{"mode":"trending","filterType":"all-stocks","maxResults":10,"includeCrypto":false}`, 2026-12-29):

- Tickers in rank order: `SPY`, `MU`, `NVDA`, `XRX`, `QQQ`, `GOOGL`, `GOOG`, `SPCX`, `DTE`, `VOO`. All 10 are unique and all rows have `source: all-stocks`.
- Signal counts: `STRONG_BULLISH` 5, `BULLISH` 3, `NEUTRAL` 1, `BEARISH` 1, `STRONG_BEARISH` 0.
- `mentions_24h` ranges from 33 (`VOO`, rank 10) to 299 (`SPY`, rank 1); `upvotes_24h` includes `SPY` at 1004 and `MU` at 447.
- `mention_change_pct` ranges from -27.96 (`NVDA`) to 230 (`VOO`).
- `engagement_ratio` ranges from 1.65 (`XRX`) to 8 (`DTE`).
- `name` for `SPY` is decoded from upstream `SPDR S&amp;P 500 ETF Trust` to `SPDR S&P 500 ETF Trust`.
- `scraped_at` values span `2026-12-29T21:40:56.903936+00:00` to `2026-12-29T21:40:57.362076+00:00`.

## Sample row

Row 1 of the committed sample:

```json
{
  "ticker": "SPY",
  "name": "SPDR S&P 500 ETF Trust",
  "rank": 1,
  "mentions_24h": 299,
  "upvotes_24h": 1004,
  "rank_24h_ago": 1,
  "mentions_24h_ago": 213,
  "mention_change_pct": 40.38,
  "rank_change": 0,
  "engagement_ratio": 3.36,
  "sentiment_signal": "BULLISH",
  "source": "all-stocks",
  "scraped_at": "2026-12-29T21:40:56.903936+00:00"
}
```

`scraped_at` changes on every run. All other fields come from the upstream ApeWisdom response and the Actor's deterministic formulas above. Upstream values like `mentions` and `upvotes` can differ between calls as Reddit chatter moves.

## Null and numeric rules

- `mentions_24h_ago` and `rank_24h_ago` can be `null` in live responses (observed for `all-crypto` row `LTC.X` and `stocks` row `VOO` on 2026-12-29). Formulas treat both `null` and `0` as "no earlier baseline".
- `upvotes_24h` and `mentions_24h` are never `null` on standard rows; missing values become `0` in the Actor.
- `mention_change_pct` and `engagement_ratio` are rounded to at most 2 decimals.
- `rank_change` is a difference of ranks, not a percentage; positive is up.
- All times are UTC; parse `scraped_at` as ISO 8601.
