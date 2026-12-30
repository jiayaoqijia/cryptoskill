# Output fields

Every mode writes plain JSON objects to the default dataset. Live values below come from the six runs on 2026-12-29 against build `1.0.14` (`CDEjChXeozQ01bHkX`). Missing or null upstream values pass through as `null`.

## `prices` mode

One row per found coin id. Base keys are `coin_id` (string) and `last_updated_at` (Unix seconds, integer). For each quote currency `<cur>` in `vsCurrencies` the row carries `price_<cur>`, and with `includeDetails: true` (the default) also `market_cap_<cur>`, `24h_vol_<cur>` and `24h_change_<cur>`. With `includeDetails: false` only `coin_id`, `price_<cur>` and `last_updated_at` are written.

Live row from run `8Fy2KNT1u2D2OI2zC` (`coinIds: ["bitcoin","ethereum"]`, `vsCurrencies: ["usd","eur"]`, `includeDetails: true`, 10 keys):

| Field | Type | Live value |
| --- | --- | --- |
| `coin_id` | string | `"bitcoin"` |
| `price_usd` | number | `48022` |
| `market_cap_usd` | number | `966391786546.8268` |
| `24h_vol_usd` | number | `20754614132.718838` |
| `24h_change_usd` | number | `-2.033205344513233` |
| `price_eur` | number | `45187` |
| `market_cap_eur` | number | `909343746603.3945` |
| `24h_vol_eur` | number | `19529427751.23618` |
| `24h_change_eur` | number | `-1.614241325536411` |
| `last_updated_at` | integer | `1798588541` |

The second row was `coin_id: "ethereum"` with `price_usd: 1536.14` and `price_eur: 1445.46`. Unknown coin ids are omitted by CoinGecko. If no requested coin is found the Actor writes the `no_results` sentinel row.

## `markets` mode

28 keys per coin. The committed `examples/real-sample-output.json` holds the exact three live rows from run `t82kXg1femv91OTPw`.

| Field | Type | Live Bitcoin value | Notes |
| --- | --- | --- | --- |
| `id` | string | `"bitcoin"` | CoinGecko coin id, stable dedupe key |
| `symbol` | string | `"btc"` | lowercase ticker |
| `name` | string | `"Bitcoin"` | display name |
| `image` | string | `https://coin-images.coingecko.com/coins/images/1/large/bitcoin.png?1696501400` | large coin image URL |
| `current_price` | number | `48021` | in `vsCurrency` |
| `market_cap` | number | `966387683867` | in `vsCurrency` |
| `market_cap_rank` | integer | `1` | can be null upstream |
| `fully_diluted_valuation` | number or null | `966387683867` | can be null |
| `total_volume` | number | `20754789445` | 24h volume in `vsCurrency` |
| `high_24h` | number or null | `49237` | 24h high |
| `low_24h` | number or null | `47720` | 24h low |
| `price_change_24h` | number or null | `-1023.5814398720831` | absolute change in quote currency |
| `price_change_percentage_24h` | number or null | `-2.08705` | percent |
| `price_change_percentage_1h` | number or null | `-0.0386` | mapped from `*_in_currency` |
| `price_change_percentage_7d` | number or null | `0.1938` | mapped from `*_in_currency` |
| `price_change_percentage_30d` | number or null | `-19.1517` | mapped from `*_in_currency` |
| `market_cap_change_24h` | number or null | `-20598952732.485718` | in quote currency |
| `market_cap_change_percentage_24h` | number or null | `-2.08705` | percent |
| `circulating_supply` | number or null | `20124390.625` | coin units |
| `total_supply` | number or null | `20124390.625` | coin units |
| `max_supply` | number or null | `21000000` | `null` for Ethereum and Tether in the live run |
| `ath` | number or null | `126080` | all-time high in quote currency |
| `ath_change_percentage` | number or null | `-61.91247` | percent from ATH |
| `ath_date` | string or null | `2025-10-06T10:57:42.000Z` | ISO-8601 |
| `atl` | number or null | `67.81` | all-time low in quote currency |
| `atl_change_percentage` | number or null | `70717.61689` | percent from ATL |
| `atl_date` | string or null | `2013-07-05T16:00:00.000Z` | ISO-8601 |
| `last_updated` | string or null | `2026-12-29T23:54:56.000Z` | ISO-8601 |

## `coin_details` mode

31 keys per valid coin id. Live row from run `iVvUdkzTyVglrt15f` for `bitcoin`:

| Field | Type | Live value or note |
| --- | --- | --- |
| `id` | string | `"bitcoin"` |
| `symbol` | string | `"btc"` |
| `name` | string | `"Bitcoin"` |
| `categories` | array of strings | `["Smart Contract Platform", "Layer 1 (L1)", "FTX Holdings", "Proof of Work (PoW)", "Bitcoin Ecosystem", "GMCI 30 Index", "GMCI Index", "Coinbase 50 Index"]` |
| `description` | string | English text cut to 500 characters |
| `links` | object | `homepage`, `blockchain_site` (first 3 URLs), `repos_url` (array of GitHub URLs), `twitter_screen_name`, `telegram_channel`, `subreddit_url` |
| `image` | string or null | large coin image URL |
| `genesis_date` | string or null | `"2009-01-03"` |
| `sentiment_votes_up_percentage` | number or null | `71.54` |
| `sentiment_votes_down_percentage` | number or null | `28.46` |
| `market_cap_rank` | integer or null | `1` |
| `current_price_usd` | number or null | `48021` |
| `market_cap_usd` | number or null | USD market cap |
| `total_volume_usd` | number or null | USD 24h volume |
| `high_24h_usd` | number or null | USD 24h high |
| `low_24h_usd` | number or null | USD 24h low |
| `price_change_24h` | number or null | USD absolute change |
| `price_change_percentage_24h` | number or null | percent |
| `price_change_percentage_7d` | number or null | percent |
| `price_change_percentage_30d` | number or null | percent |
| `price_change_percentage_1y` | number or null | percent |
| `ath_usd` | number or null | all-time high in USD |
| `ath_date` | string or null | ISO-8601 |
| `atl_usd` | number or null | all-time low in USD |
| `atl_date` | string or null | ISO-8601 |
| `circulating_supply` | number or null | coin units |
| `total_supply` | number or null | coin units |
| `max_supply` | number or null | coin units |
| `community_data` | object | `twitter_followers`, `reddit_subscribers`, `telegram_channel_user_count`; all three were `null` for bitcoin on 2026-12-29 |
| `developer_data` | object | `forks`, `stars`, `subscribers`, `total_issues`, `pull_requests_merged`, `commit_count_4_weeks`; all six were `null` for bitcoin on 2026-12-29 |
| `last_updated` | string or null | ISO-8601 |

The Actor requests `tickers=true` from CoinGecko but does not emit a `tickers` field. `links` is always present with those six keys. `description` is truncated to 500 characters in Python.

## `historical` mode

11 keys in one row for the first coin id. Live row from run `KwIqzRS2fqH6egg9g` (`bitcoin`, `usd`, `days: 7`):

| Field | Type | Live value |
| --- | --- | --- |
| `coin_id` | string | `"bitcoin"` |
| `vs_currency` | string | `"usd"` |
| `days` | integer | `7` |
| `data_points` | integer | `169` |
| `price_data` | array of objects | 169 items shaped `{"timestamp": 1797984000000, "price": 48022.25674403499}` |
| `price_start` | number or null | `48022.25674403499` |
| `price_end` | number or null | `48029.62541501622` |
| `price_change` | number or null | `7.368670981231844` |
| `price_change_percentage` | number or null | `0.015344283007164448` |
| `price_high` | number or null | `50412.064202949594` |
| `price_low` | number or null | `46533.807068838396` |

`price_data` timestamps are milliseconds since the Unix epoch. `market_caps` and `total_volumes` are fetched from CoinGecko but not written.

## `trending` mode

9 keys, always 15 rows when CoinGecko responds. Live rows from run `M968FNyc87qYFD41l`:

| Field | Type | Live first row | Notes |
| --- | --- | --- | --- |
| `id` | string | `"venice-token"` | CoinGecko coin id |
| `coin_id` | integer | `54023` | numeric CoinGecko id; integer here, string in `prices` and `historical` |
| `name` | string | `"Venice Token"` | display name |
| `symbol` | string | `"VVV"` | uppercase ticker |
| `market_cap_rank` | integer or null | `43` | can be null |
| `thumb` | string | image URL | small image |
| `large` | string | image URL | large image |
| `score` | integer or null | `0` | trending order score from CoinGecko, increases down the list |
| `price_btc` | number or null | `0.0007421710652131652` | price in BTC |

The next two live rows were `magma-finance` (`coin_id` 71100, `MAGMA`, score 1) and `starknet` (`coin_id` 26433, `STRK`, score 2).

## `categories` mode

7 keys per sector, sliced to `maxResults`. Live first row from run `DD9Z996YdCHmfTTM8` (`maxResults: 3`):

| Field | Type | Live value |
| --- | --- | --- |
| `id` | string | `"smart-contract-platform"` |
| `name` | string | `"Smart Contract Platform"` |
| `market_cap` | number or null | `1432883626338.6448` |
| `market_cap_change_24h` | number or null | `-1.8175313655939007` |
| `volume_24h` | number or null | `35368398592.9419` |
| `top_3_coins` | array of strings | three coin image URLs (not symbols) |
| `updated_at` | string or null | `"2026-12-29T23:48:40.000Z"` |

The three live rows were `smart-contract-platform`, `layer-1` and `proof-of-work-pow`.

## Sentinel row

Any mode with zero rows writes exactly one row with two keys and the run finishes `SUCCEEDED`:

```json
{"status": "no_results", "message": "The run finished and found no results for this input."}
```

That row is saved to the dataset and billed as one `apify-default-dataset-item` event. Always check `row.get("status") == "no_results"` before reading metrics. The bundled CLI prints a note to stderr and returns the sentinel row unchanged.

## Record keys

Use `id` for `markets`, `coin_details` and `categories`; `coin_id` for `prices` and `historical`; and `id` (string) for `trending`. Include `last_updated` or `last_updated_at` in answers so the snapshot time is explicit.
