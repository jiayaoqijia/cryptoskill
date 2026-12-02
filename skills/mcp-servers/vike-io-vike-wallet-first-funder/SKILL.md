---
name: vike-wallet-first-funder
description: Find who sent a wallet its first coins - the earliest inbound transfer of the chain's coin (ETH, BNB, HYPE) and the earliest priced token transfer, each with the sender, the sender's label (an exchange withdrawal, a bridge, a known entity), the time, the amount in coins and USD and the transaction hash - on Ethereum, BSC, Base or HyperEVM, with how far back our history goes. Use when the user asks "who funded this wallet" / "where did its first ETH come from" / "trace the origin of 0x..." / "was it funded from an exchange or a mixer" / "did these wallets get funded by the same address".
allowed-tools: Bash(vike-data:*)
---

# vike-wallet-first-funder

The earliest qualifying inbound transfers we hold for one wallet on one chain: two separate answers, the coin and the token. 1 request per call. It is evidence of the funding origin, not proof of who owns the wallet.

## Example questions

- "Who funded 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 first?"
- "Was this Base wallet funded from an exchange?"
- "Did wallets A and B get their first ETH from the same sender?" (one call each, compare the senders)

## Call it

Use the first of these that is available:

1. **MCP:** the `wallet_first_funder` tool with `address`, `chain` (`ethereum`, `bsc`, `base`, `hyperevm`; default `ethereum`), optional `min_native` (whole coins, default 0.0001) and `min_usd` (default 1).
2. **CLI:**
   ```bash
   A=0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045
   vike-data wallet first-funder $A --json                                  # ethereum, default floors
   vike-data wallet first-funder $A --chain base --json
   vike-data wallet first-funder $A --chain base --min-native 0 --min-usd 0 --json   # no floors: the very first inbound, dust and spam included
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token with `curl -s -X POST https://data.vike.io/v1/anon -H 'Content-Type: application/json' -d '{"source":"skill-curl"}'` and save its `token` there as `"anon_token"` (see `vike-core`).
   ```bash
   curl -s "https://data.vike.io/v1/onchain/wallets/$A/first-funder?chain=ethereum&min_native=0.01" -H "X-API-KEY: $TOKEN"
   ```

Not sure which chain? `vike-data call wallet_check --args '{"address":"0x..."}'` answers the first funder on every chain the wallet is active on (default floors), in one call (`vike-wallet-check`).

## Reading the answer

- `first_native_in`: the first plain send of the chain's coin of at least `min_native` WHOLE coins: `from`, `label`, `wallet_type`, `label_confidence`, `time`, `tx_hash`, `block`, `amount` (whole coins), `amount_symbol`, `amount_wei` (exact), `amount_usd` (`null` = no price, e.g. a 2015 send).
- `first_token_in`: the first token transfer priced at `min_usd` or more: the same sender fields plus `token_address`, `symbol`, `amount`, `amount_usd`. With `--min-usd 0` an unpriced token can come back with `symbol`, `amount` and `amount_usd` all `null` (mostly spam airdrops).
- The two are separate: the earlier of the two `time`s is the first funding we see.
- `label`: the sender's entity (`coinbase`, `binance`, a bridge), `null` = unlabelled. On hyperevm, protocol system addresses come back with `wallet_type` `system` and no name.
- `coverage.history_from`: the oldest transfer we hold on that chain (ethereum 2015-08-07, base 2023-06-15). A wallet older than that shows a later first.
- `found: false`: neither exists above the floors.

## Answer template

> On `<chain>`, the first `<symbol>` in was `<amount>` (`$<usd>`) from `<label or address>` on `<date>` (tx `<hash>`); the first token in was `<amount> <symbol>` from `<label or address>` on `<date>`. Our `<chain>` history starts `<history_from>`. This is the earliest transfer we hold, not proof of who funded or owns the wallet.

## Limits

- Native rows are top-level sends only: coin moved by a contract call, a bridge relay or a batch payout (many exchange withdrawals) is absent, so the real first funding can be earlier or come from elsewhere.
- One chain per call; the sender may itself be an exchange or a relay, which ends the trail (follow an unlabelled sender with another call on it).
- Floors hide dust probes by default; raise `--min-native` (e.g. 0.01) to skip test sends, set both to 0 to see everything.

## Errors

- `found: false` while the wallet has transfers (check `wallet_check`'s `onchain` block): its inbound transfers sit below the floors. Rerun with `--min-native 0 --min-usd 0`.
- "wallet too active on `<chain>`: its earliest transfers did not resolve within ...": retry once, or pass `--min-native 0 --min-usd 0` (it then takes the very first inbound).
- Exit code 3: the anonymous token's limit; tell the user to run `vike-data login` (400 a day), do not retry.

## See also

- `vike-wallet-check` (every chain at once), `vike-wallets-related` (shared funders as evidence of a common owner)
- `vike-wallet-exchange-usage` (where it deposits and withdraws), `vike-transaction-lookup` (open the funding `tx_hash`)
