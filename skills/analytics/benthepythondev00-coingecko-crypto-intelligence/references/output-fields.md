# Output Fields and Sentinel Row

When `includeInvestmentScore` is `true` (the default), each coin row contains 26 keys. When `includeInvestmentScore` is `false`, `investment_score` is omitted (25 keys).

## Coin row fields

| Field | Type | Nullable | Meaning |
| --- | --- | --- | --- |
| `id` | string | no | CoinGecko slug ID, e.g. `bitcoin`, `ethereum`, `solana`. |
| `symbol` | string | no | Uppercased ticker symbol, e.g. `BTC`, `ETH`, `SOL`. |
| `name` | string | no | Display name, e.g. `Bitcoin`. |
| `image` | string | yes | Coin logo image URL hosted by CoinGecko. |
| `current_price` | number | yes | Live price in the requested `vsCurrency`. |
| `market_cap` | number | yes | Market capitalization in `vsCurrency`. |
| `market_cap_rank` | integer | yes | Global market-cap rank (`1` = largest). |
| `fully_diluted_valuation` | number | yes | Fully diluted valuation in `vsCurrency` (may be `null` for coins without a fixed or reported total supply). |
| `total_volume` | number | yes | 24-hour trading volume in `vsCurrency`. |
| `high_24h` | number | yes | 24-hour high price in `vsCurrency`. |
| `low_24h` | number | yes | 24-hour low price in `vsCurrency`. |
| `price_change_24h` | number | yes | Absolute 24-hour price change in `vsCurrency`. |
| `price_change_percentage_24h` | number | yes | 24-hour price change in percent (`-1.5` means -1.5%, not -150%). |
| `market_cap_change_24h` | number | yes | Absolute 24-hour market-cap change in `vsCurrency`. |
| `market_cap_change_percentage_24h` | number | yes | 24-hour market-cap change in percent. |
| `circulating_supply` | number | yes | Circulating token supply. |
| `total_supply` | number | yes | Total minted supply (may be `null`). |
| `max_supply` | number | yes | Hard supply cap (for example `21000000` for BTC; `null` for uncapped tokens like ETH). |
| `ath` | number | yes | All-time high price in `vsCurrency`. |
| `ath_change_percentage` | number | yes | Percent distance from ATH (negative when below ATH). |
| `ath_date` | string | yes | ISO 8601 UTC timestamp of ATH. |
| `atl` | number | yes | All-time low price in `vsCurrency`. |
| `atl_change_percentage` | number | yes | Percent gain since ATL. |
| `atl_date` | string | yes | ISO 8601 UTC timestamp of ATL. |
| `last_updated` | string | yes | ISO 8601 UTC timestamp reported by CoinGecko. |
| `investment_score` | integer | optional | Deterministic 0 to 100 composite score (present only when `includeInvestmentScore` is `true`). |

## What is not emitted

- Although the Actor queries CoinGecko with `price_change_percentage=24h,7d,30d`, `_format_coin` emits only `price_change_percentage_24h`. Seven-day and 30-day percent changes are not included in the output rows.
- Sparkline arrays are disabled (`sparkline=false`).

## Empty-run sentinel row

If no coins match the input filters or if CoinGecko's public API rate-limits page 1, the Actor pushes a single sentinel row and exits `SUCCEEDED`:

```json
{
  "status": "no_results",
  "message": "The run finished and found no results for this input."
}
```

Always check for `row.get("status") == "no_results"` before assuming a row is a coin record. The bundled CLI script detects this automatically and reports it cleanly.

## Live sample row

See [examples/real-sample-output.json](../examples/real-sample-output.json) for five live top-market-cap rows formatted with the exact Actor field mapping and investment score formula on 2026-12-25.
