# Investment Score Formula, Pricing and Cost Control

## How `investment_score` is calculated

`investment_score` is a deterministic 0 to 100 integer computed in Python (`CoinGeckoIntelligenceScraper._calculate_investment_score`) from CoinGecko market fields. It does not call an external LLM.

### 1. Market Position (up to 30 points)

Based on `market_cap_rank` (missing rank defaults to `999`):

| Rank | Points |
| --- | --- |
| `1` | 30 |
| `2` to `5` | 28 |
| `6` to `10` | 25 |
| `11` to `20` | 22 |
| `21` to `50` | 18 |
| `51` to `100` | 15 |
| `101` to `200` | 12 |
| `201` to `500` | 8 |
| `> 500` or null | 5 |

### 2. Price Performance (up to 25 points)

- **24-hour price change** (up to 15 points): `>= 20%` -> 15, `>= 10%` -> 13, `>= 5%` -> 11, `>= 0%` -> 9, `>= -5%` -> 7, `>= -10%` -> 5, `< -10%` -> 3.
- **Distance from ATH** using `abs(ath_change_percentage)` (up to 10 points): `<= 5%` -> 10, `<= 10%` -> 8, `<= 20%` -> 6, `<= 40%` -> 4, `> 40%` -> 2.

### 3. Liquidity (up to 25 points)

Based on `volume_ratio = (total_volume / market_cap) * 100`:

| Volume / Market Cap % | Points |
| --- | --- |
| `>= 20%` | 25 |
| `>= 15%` | 22 |
| `>= 10%` | 19 |
| `>= 5%` | 15 |
| `>= 2%` | 11 |
| `< 2%` | 7 |

### 4. Growth Potential (up to 26 raw points, final score clamped to 100)

- **Supply dynamics**: when `max_supply` is present, `supply_pct = (circulating_supply / max_supply) * 100`: `>= 95%` -> 12, `>= 80%` -> 14, `>= 50%` -> 16, `< 50%` -> 18. When `max_supply` is `null` (for example Ethereum), adds 10 points.
- **Market cap size tier**: `< $10M` -> 8, `< $100M` -> 7, `< $1B` -> 6, `< $10B` -> 4, `>= $10B` -> 2.

The total is clamped to `[0, 100]`. Treat `investment_score` as a quantitative screening heuristic, not financial advice.

## Live Apify pricing (verified 2026-12-25)

Pricing model: `PAY_PER_EVENT` (effective since `2026-08-02T09:42:00.000Z`).

| Apify Plan | Per Result (`apify-default-dataset-item`) | Actor Start (`apify-actor-start`, per GB, min 1) | 5 Rows Total | 25 Rows Total | 100 Rows Total |
| --- | --- | --- | --- | --- | --- |
| Free | `$0.018` | `$0.00005` | `$0.09005` | `$0.45005` | `$1.80005` |
| Bronze | `$0.0162` | `$0.000045` | `$0.081045` | `$0.405045` | `$1.620045` |
| Silver | `$0.0153` | `$0.0000425` | `$0.0765425` | `$0.3825425` | `$1.5300425` |
| Gold | `$0.0144` | `$0.00004` | `$0.07204` | `$0.36004` | `$1.44004` |

## Cost-control recipes

1. **Always set `--max-results` explicitly:** the Actor's built-in default is `100` (`$1.80005` on Free). For spot checks or ticker lists, pass `--max-results 5` or `--max-results 10`.
2. **Filter inside the Actor first:** use `--min-market-cap`, `--min-volume`, `--max-rank`, `--min-change-24h`, `--category` and `--symbols` so you only pay for rows that match your screen.
3. **Use local CLI filters for extra slicing:** `--min-score`, `--max-change-24h`, `--exclude-stablecoins`, `--sort` and `--top` run locally on the returned dataset at zero additional Apify cost.
4. **Keep `maxTotalChargeUsd` set:** the bundled CLI computes the exact worst-case Free-plan cap (`maxResults * 0.018 + 0.00005`) and passes it in the query string unless you override `--max-charge-usd`.
