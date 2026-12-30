# Actor inputs

The Crypto Intelligence Apify Actor (`benthepythondev~crypto-intelligence`, Actor id `kCcQgR5ubWxmiqwbG`) accepts 9 optional keys. The live build `1.0.14` (`CDEjChXeozQ01bHkX`) input schema has no required keys.

## Input table

| Key | Type | Default | Bounds and enum | Used by |
| --- | --- | --- | --- | --- |
| `mode` | string | `"markets"` | `prices`, `markets`, `coin_details`, `historical`, `trending`, `categories` | all modes |
| `coinIds` | array of strings | `["bitcoin", "ethereum"]` | CoinGecko coin ids such as `bitcoin`, `ethereum`, `solana` | `prices`, `coin_details`, `historical` (first id only) |
| `vsCurrency` | string | `"usd"` | single quote currency such as `usd`, `eur`, `gbp`, `jpy` | `markets`, `historical` |
| `vsCurrencies` | array of strings | `["usd"]` | one or more quote currencies such as `["usd", "eur", "btc"]` | `prices` |
| `category` | string | `""` | CoinGecko category slug such as `layer-1`, `decentralized-finance-defi`, `meme-token` | `markets` |
| `order` | string | `"market_cap_desc"` | `market_cap_desc`, `market_cap_asc`, `volume_desc`, `volume_asc`, `id_asc`, `id_desc` | `markets` |
| `days` | integer | `7` | 1 to 365 | `historical` |
| `includeDetails` | boolean | `true` | `true` adds market cap, 24h volume and 24h change fields to price rows | `prices` |
| `maxResults` | integer | `10` | 1 to 500 (schema default and prefill 10) | `markets`, `categories` |

## Schema and runtime rules

- The build input schema title is `CoinGecko Crypto Intelligence`. The schema sets `maxResults` default and prefill to 10 with minimum 1 and maximum 500; `days` minimum 1 and maximum 365.
- The Actor source reads `actor_input.get("maxResults", 100)`, so a run that bypasses schema defaults without `maxResults` falls back to 100. The bundled CLI always sends `maxResults` explicitly and defaults to 10.
- `mode` falls back to `markets`. An unknown mode value produces no rows and returns the `no_results` sentinel row.
- `coinIds` defaults to `["bitcoin", "ethereum"]` in both the schema and the source. The bundled CLI accepts up to 50 comma-separated coin ids.
- `vsCurrencies` entries are lowercased when price output keys are built (`price_usd`, `market_cap_eur`, `24h_vol_usd`, `24h_change_eur`). The bundled CLI lowercases all coin ids and currencies before sending them.
- `vsCurrency` is one quote currency for `markets` and `historical`. `vsCurrencies` is a list and only applies to `prices`.

## What each mode actually reads

| Mode | Uses | Ignores |
| --- | --- | --- |
| `prices` | `coinIds`, `vsCurrencies`, `includeDetails` | `vsCurrency`, `category`, `order`, `days`, `maxResults` |
| `markets` | `vsCurrency`, `order`, `category`, `maxResults` | `coinIds`, `vsCurrencies`, `days`, `includeDetails` |
| `coin_details` | `coinIds` | `vsCurrency`, `vsCurrencies`, `category`, `order`, `days`, `includeDetails`, `maxResults` |
| `historical` | first `coinIds[0]`, `vsCurrency`, `days` | remaining coin ids, `vsCurrencies`, `category`, `order`, `includeDetails`, `maxResults` |
| `trending` | none | every other input |
| `categories` | `maxResults` | every other input |

## Pagination and pacing

- `markets`: `per_page = min(maxResults, 250)`, pages needed `ceil(maxResults / per_page)`, `page` increments from 1, and the Actor sleeps 0.5 seconds between page loops. Results stop as soon as `maxResults` rows are collected. A 500-row request makes 2 page requests.
- `coin_details`: one CoinGecko request per coin id with a 0.5 second sleep after each. An unknown coin id returns no row.
- `prices`: one CoinGecko `/simple/price` request with all coin ids and currencies joined by commas.
- `historical`: one `/coins/{id}/market_chart` request for the first coin id.
- `trending`: one `/search/trending` request, returns all 15 entries.
- `categories`: one `/coins/categories` request, sliced to `maxResults`.
- There is no retry loop. A CoinGecko non-200 response leaves the result list empty and the run ends `SUCCEEDED` with one `no_results` row.

## Direct API call

Synchronous endpoint with the default 512 MB memory, a 300 second timeout and an explicit spending cap:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~crypto-intelligence/run-sync-get-dataset-items?timeout=300&memory=512&maxTotalChargeUsd=0.00305" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"mode":"markets","vsCurrency":"usd","order":"market_cap_desc","maxResults":3}'
```

Query parameters:

| Parameter | Notes |
| --- | --- |
| `timeout` | Sync wait in seconds, maximum 300 on the sync endpoint. The Actor default run timeout is 3600 seconds. |
| `memory` | 256 MB or 512 MB both charge one `apify-actor-start` event (one event per started GB, minimum one). The bundled CLI uses 256 MB. |
| `maxTotalChargeUsd` | Hard spending cap. The run stops charging at the cap and keeps rows already saved. |
| `build` | Optional build tag. The live `latest` build is `1.0.14` (`CDEjChXeozQ01bHkX`); a `beta` build `1.0.16` (`IuLUkzfQunWKMBoyV`) also exists and is not tagged `latest`. |

Run metadata to check after a call: `chargedEventCounts` (`apify-default-dataset-item` and `apify-actor-start`), `pricingInfo.pricingPerEvent.actorChargeEvents`, `defaultDatasetId`, `buildId` and `options.memoryMbytes`.

## Live runs on 2026-12-29

All six runs used build `1.0.14` (`CDEjChXeozQ01bHkX`) at 256 MB on the public Actor, with these inputs and results:

| Mode | Run id | Dataset id | Input | Rows and result |
| --- | --- | --- | --- | --- |
| `markets` | `t82kXg1femv91OTPw` | `Mul7h3Jyu2xlI0kjn` | `{"mode":"markets","vsCurrency":"usd","order":"market_cap_desc","maxResults":3}` | 3 rows, 28 fields each. `chargedEventCounts`: 3 `apify-default-dataset-item`, 1 `apify-actor-start` |
| `prices` | `8Fy2KNT1u2D2OI2zC` | `BskPA4ORTg97zQ2D2` | `{"mode":"prices","coinIds":["bitcoin","ethereum"],"vsCurrencies":["usd","eur"],"includeDetails":true}` | 2 rows, 10 keys each |
| `coin_details` | `iVvUdkzTyVglrt15f` | `dI613SjnKQ2EDRyAN` | `{"mode":"coin_details","coinIds":["bitcoin"]}` | 1 row, 31 keys |
| `historical` | `KwIqzRS2fqH6egg9g` | `zJbE7OvUCX7XPaQEN` | `{"mode":"historical","coinIds":["bitcoin"],"vsCurrency":"usd","days":7}` | 1 row, 11 keys, 169 price points |
| `trending` | `M968FNyc87qYFD41l` | `hpMOj8Eko4wnoq6W2` | `{"mode":"trending"}` | 15 rows, 9 keys each |
| `categories` | `DD9Z996YdCHmfTTM8` | `eav4eP5uYhWmi2zbp` | `{"mode":"categories","maxResults":3}` | 3 rows, 7 keys each |

The Actor page, markdown twin (`https://apify.com/benthepythondev/crypto-intelligence.md`) and builder profile answered HTTP 200 on 2026-12-29. The markdown twin showed `from $0.80 / 1,000 results`. Live pricing records and cost math are in [modes-and-pricing.md](modes-and-pricing.md).
