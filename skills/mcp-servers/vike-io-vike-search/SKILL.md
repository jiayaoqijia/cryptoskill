---
name: vike-search
description: Find anything vike knows from a name, symbol, 0x address, ENS name or pasted link, across every product in one call - tokens with live price, labelled entities and wallets on Ethereum, BSC, Base and HyperEVM, Hyperliquid traders, vaults, builders and HIP-3 markets, Polymarket wallets and markets, Predict.fun markets, and the API route that serves it - with filter words for chain, entity type and trader PnL. Use when the user gives a name or address and asks "what is this" / "find X" / "what is the address of vitalik.eth" / "show me hacker or exchange entities on Base" / "which API endpoint gives Y", or before any other tool needs an address or id.
allowed-tools: Bash(vike-data:*)
---

# vike-search

The vike.io search box as one call (1 request): every section at once, each up to `--limit` rows (1-20, default 5). Use it to turn a name into an address or id, then call the tool that answers the question.

## Example questions

- "What is the address of vitalik.eth?"
- "Find the Binance entity" / "list the biggest hacker entities"
- "Which exchanges have wallets on Base?" (`chain:base type:cex`)
- "Which Hyperliquid traders made over $1M?" (`pnl>1m`)
- "What is this polymarket.com link?" / "which endpoint gives funding history?"

## Call it

Use the first of these that is available:

1. **MCP:** the `search` tool with `q` (1-256 characters) and optional `limit` (1-20).
2. **CLI:**
   ```bash
   vike-data search vitalik.eth --json
   vike-data search binance --limit 10 --json
   vike-data search "chain:base type:cex" --limit 3 --json
   vike-data search hacker --json                      # a type word lists that type's biggest entities
   vike-data search "pnl>1m" --json                    # traders by all-time realized PnL (k, m, b)
   vike-data search "https://polymarket.com/event/..." --json
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token with `curl -s -X POST https://data.vike.io/v1/anon -H 'Content-Type: application/json' -d '{"source":"skill-curl"}'` and save its `token` there as `"anon_token"` (see `vike-core`).
   ```bash
   curl -s "https://data.vike.io/v1/search?q=chain:base%20type:cex&limit=3" -H "X-API-KEY: $TOKEN"
   ```

## What `q` takes

- Free text (every word must match), a symbol, a label, a full or partial 0x address (also inside a pasted URL), an ENS name (searched as the address it points to), a polymarket.com link, an API route or `/v1` URL.
- Filter words, with text or alone: `chain:eth|bsc|base|hyperevm` (tokens on that chain and entities with wallets there), `type:<type>` (entity type: `cex`, `dex`, `defi`, `bridge`, `mev`, `oracle`, `treasury`, `custody`, `market_maker`, `liquid_staking`, `flagged`, ...), `pnl>1m` / `pnl<-100k` (Hyperliquid and Polymarket traders by all-time realized PnL). Every other section is empty under a filter, and the answer adds `filters`: the words it understood. A bare type word (`exchange`, `hacker`, `scam`, `bridge`) works like `type:`.

## Reading the answer

- `tokens`: live price, 24h change and the vike.io page. For a contract address to pass to `token transfers` / `token holders`, `vike-data token search` (`vike-token-search`) is the canonical resolver.
- `wallets`: an ENS or single-wallet row has `address`, `chain`, `label`, `ens`. An entity row (`binance`) has `entity`, `type`, `wallet_count`, `confidence` and `url` (the vike.io page listing its wallets) and NO `address` unless it is one wallet: never present one wallet as "Binance's address". The row's `chain` is the entity's main chain even under `chain:base`. On an entity row `is_flagged` is always `false`: read `type` (`flagged`).
- `traders`, `vaults`, `builders`, `hl_markets` (HIP-3 markets such as `xyz:GOLD`): Hyperliquid. `polymarket`: wallets by name, pseudonym or address, with `pnl_usd`, `volume_usd` and the owner or owned accounts. `markets`: open Polymarket markets (one event = one row with `event_slug`, `markets_n`). `predictfun`: Predict.fun markets (`market_id`).
- `did_you_mean`: coins one typo away when no token matched. `endpoints`: the `/v1` routes whose path or text matches, each with its docs `url`.
- An empty section is not evidence: a section whose read fails comes back empty rather than failing the call. `url` fields are vike.io paths.

## Errors

- `limit must be 1 to 20, got N` / `q must be 1 to 256 characters` (exit 1; HTTP 422 on REST): fix the value.
- Everything empty: try the other spelling, the symbol, or a shorter text; for an unlabelled address use `vike-wallet-check`.
- Exit code 3: the anonymous token's limit; tell the user to run `vike-data login` (400 a day), do not retry.

## See also

- `vike-token-search` (token contract addresses per chain), `vike-wallet-check` and `vike-wallet-who-is` (one address in depth)
- `vike-hl-trader-profile`, `vike-polymarket-trader`, `vike-polymarket-market-detail`, `vike-predictfun-market-detail` for the row you found
