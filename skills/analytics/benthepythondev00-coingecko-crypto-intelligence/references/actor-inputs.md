# Actor Inputs and Request Behavior

The [CoinGecko Crypto Intelligence Apify Actor](https://apify.com/benthepythondev/coingecko-crypto-intelligence) (`benthepythondev~coingecko-crypto-intelligence`, Actor ID `soKg1gKElicekiYuX`) accepts 13 optional input keys. Every field has a default, so an empty JSON object `{}` is valid (though it defaults to `maxResults: 100`, which costs `$1.80005` on the Apify Free plan).

## Input schema reference

| Key | Type | Default | Limits / Enum | Notes |
| --- | --- | --- | --- | --- |
| `vsCurrency` | string | `"usd"` | `usd`, `eur`, `gbp`, `jpy`, `btc`, `eth` | Target quote currency passed to CoinGecko `vs_currency`. |
| `order` | string | `"market_cap_desc"` | `market_cap_desc`, `market_cap_asc`, `volume_desc`, `volume_asc`, `id_asc`, `id_desc` | Sort order passed to CoinGecko `order`. |
| `category` | string | `""` | Any valid CoinGecko category slug | Optional CoinGecko category filter (for example `layer-1`, `decentralized-finance-defi`, `stablecoins`). Empty means all coins. |
| `symbols` | array of strings | `[]` | Lowercase or uppercase tickers | Case-insensitive match against each coin's `symbol`, e.g. `["btc", "eth", "sol"]`. Empty means all coins. |
| `minPrice` | number | `0` | `>= 0` | Keep coins with `current_price >= minPrice`. |
| `maxPrice` | number | `0` | `>= 0` | Keep coins with `current_price <= maxPrice`. **Important:** `0` disables the upper bound (treated as unlimited). |
| `minMarketCap` | number | `0` | `>= 0` | Keep coins with `market_cap >= minMarketCap`. |
| `minVolume` | number | `0` | `>= 0` | Keep coins with `total_volume >= minVolume`. |
| `minRank` | integer | `1` (schema) / `0` (runtime) | `>= 1` | Keep coins with `market_cap_rank >= minRank`. |
| `maxRank` | integer | `999999` | `>= 1` | Keep coins with `market_cap_rank <= maxRank`. Coins with `null` rank are treated as `999999`. |
| `minPriceChange24h` | number | `-999999` | Any finite number | Minimum 24-hour percent change (`price_change_percentage_24h`). Negative values find dips or losers. |
| `maxResults` | integer | `100` | `1` to `2500` | Maximum dataset rows to write. Size this carefully to control pay-per-event spend. |
| `includeInvestmentScore` | boolean | `true` | `true` or `false` | Adds the deterministic `investment_score` (0 to 100) to each coin row. |

## Upstream request and pagination

The Actor calls CoinGecko's public markets endpoint without requiring an API key:

```text
GET https://api.coingecko.com/api/v3/coins/markets
    ?vs_currency=<vsCurrency>
    &order=<order>
    &per_page=250
    &page=<1..10>
    &sparkline=false
    &price_change_percentage=24h,7d,30d
    [&category=<category>]
```

Key runtime behaviors verified from `src/main.py`:

1. **10-page scan ceiling:** The Actor fetches at most 10 pages of 250 coins (2,500 coins total) with a 1-second pause between pages.
2. **Client-side filtering:** `symbols`, `minPrice`, `maxPrice`, `minMarketCap`, `minVolume`, `minRank`, `maxRank` and `minPriceChange24h` are applied in Python after each page is fetched. If you search for a small-cap symbol outside the top 2,500 in the chosen `order`, pass `category` to narrow the upstream pages first.
3. **Duplicate ticker symbols:** Multiple CoinGecko coins can share a ticker symbol. When filtering by `symbols`, set `maxResults` slightly higher than the number of symbols (or add `minMarketCap` / `maxRank`) if you want to inspect collisions.
4. **Empty results and upstream HTTP errors:** If 0 coins match (or if CoinGecko returns HTTP 429 or another non-200 status on page 1), the Actor writes one sentinel row `{"status": "no_results", "message": "The run finished and found no results for this input."}` and finishes with status `SUCCEEDED`.

## Direct synchronous API call

Pass `maxTotalChargeUsd` and `memory` in the URL query string, never inside the JSON body:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~coingecko-crypto-intelligence/run-sync-get-dataset-items?maxTotalChargeUsd=0.09005&memory=256&timeout=300" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"vsCurrency":"usd","order":"market_cap_desc","symbols":["btc","eth","sol"],"maxResults":5,"includeInvestmentScore":true}'
```

At 256 MB (or 512 MB), Apify bills 1 Actor Start event (`$0.00005` on Free). Each returned dataset item costs `$0.018` on Free (`$0.0162` Bronze, `$0.0153` Silver, `$0.0144` Gold). Five rows cost `$0.09005` on Free.
