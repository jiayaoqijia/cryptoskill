# Crypto address

Blockchains show where money went. They don't show who moved it. Names come from exchanges, sanctions lists, or a page where someone published the address.

## Order of work

1. Identify the chain. `1`, `3` or `bc1` at the start is Bitcoin. `0x` and 40 characters is Ethereum or any compatible chain (Polygon, BNB Chain, Arbitrum, Base), and the same address exists on all of them, so ask which network was used. `T` and 34 characters is Tron, common for USDT.
2. Compare the address with the original, character by character. Scammers send tiny payments from lookalike addresses that match the first and last characters.
3. `python3 scripts/probe.py btc ADDRESS` or `eth ADDRESS`: has it been used, how much, and is it on the US sanctions list? For the `ofac` lines, "found" means sanctioned.
4. `python3 scripts/dork.py address ADDRESS`, then run the searches. Block explorers print any address you put in their link, so those hits prove nothing. Look for forums, donation pages, reports and profiles.
5. If it is sanctioned, get the name behind it from OFAC's own files. Large entries overflow from the first file into the second, so search both. The line starts with the entry number; look that number up in `SDN.CSV` for the name.

   ```
   B=https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports
   for f in SDN.CSV SDN_COMMENTS.CSV; do curl -sL $B/$f | LC_ALL=C grep -a ADDRESS | cut -c1-200; done
   ```

   For Tron use the same command, since `probe.py` only covers Bitcoin and Ethereum.
6. Follow the money, below, only as far as the question needs.

## Where to read transactions

| Chain | Address |
|---|---|
| Bitcoin | `mempool.space/api/address/ADDRESS/txs`, newest first; `block_time` is in seconds since 1970, UTC |
| Ethereum | `eth.blockscout.com/api/v2/addresses/ADDRESS/transactions`. The address page also shows public labels |
| Tron | `api.trongrid.io/v1/accounts/ADDRESS`, or tronscan.org in a browser |
| ENS name to address | `api.ensideas.com/ens/resolve/NAME.eth` |

## Following the money

- **Bitcoin inputs.** Addresses spent together in one transaction usually have one owner. CoinJoin transactions break this: many inputs and several equal outputs.
- **Bitcoin change.** One output often returns to the sender. Guessing which one is a guess; label it.
- **Exchange deposits.** Money sent to an address that forwards everything to a busy wallet has probably reached an exchange. Stop there. After that point the coins are mixed with those of other customers, and the next hop isn't your target.
- **Mixers and bridges.** The trail ends or changes chain. Report it as the end of what you can show.
- **Contracts.** On Ethereum, check whether the address is a contract. A token contract's traffic belongs to its users.
- **Unasked tokens.** Anyone can send a token to any wallet. Receiving one doesn't link the owner to its sender.

Explorer labels such as "Exchange 14" are the explorer's opinion. Cite them as that.

## When the user lost money

Give the transaction ID, the time in UTC, the amount and the last address you can support, ready for a police report and for the exchange's compliance team. An exchange can freeze funds only while they are there, so speed matters. Warn the user that anyone who offers to recover the coins for a fee is running a second scam.
