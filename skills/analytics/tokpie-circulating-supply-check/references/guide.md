# Compare two wallet lists

Use this check for one token on one network. Keep all data local. The CSV layout below belongs to this tool. It is not a CoinGecko upload format.

## Prepare independent evidence

1. Build `reserves.csv` from the team's documented non-circulating wallets. Verify each balance and reason for exclusion. Include only amounts still counted in total supply. Do not subtract burns twice or assume every team wallet is excluded.
2. Build `draft.csv` independently from the addresses in the proposed update. Use balances at the same instant as the reference. If the draft only lists addresses, look up each balance independently at the chosen block or slot.
3. Confirm both lists use the same block or slot. Keep the block reference and evidence separately. The tool checks the UTC date only. On Solana, use the same account convention on both sides. Never mix owner addresses and token accounts or count both.

## File layout

Use a plain text editor or import all cells as text. Spreadsheet software can round large values. Both UTF-8 files have the same two sections. Here is a synthetic example with one wallet.

```csv
network,token,date,decimals,total
ethereum,0xabababababababababababababababababababab,2026-12-01,6,1000000
wallet,balance
0xa1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1,150000
```

- Keep lines 1 and 3 exactly as shown. Replace line 2 in each file with its own snapshot details. Use the token contract or mint, UTC date in YYYY-MM-DD, decimal precision from 0 to 36 and positive total supply after burns. Do not enter maximum supply.
- Use `ethereum`, `base`, `polygon`, `bsc` or `arbitrum` with nonzero 0x addresses of 40 hexadecimal digits. Letter case is ignored and checksums are not verified. For `solana`, use nonzero base58 addresses decoding to 32 bytes. Case matters.
- From line 4, enter one public wallet and its full excluded balance per row. Use token amounts such as `2500.125` in display units. Use plain unsigned decimals, at most 78 whole digits, no grouping, exponent or extra precision. Use zero only for a known zero balance. Never include a key or any credentials.
- One list may end after line 3 if it intentionally contains no exclusions. Two empty lists stop the check. Limit each file to 25,000 wallet rows and 4 MiB. Do not combine networks, partial wallet exclusions, native coins, rebasing snapshots from different times or wrapped assets.

## Interpret the report

Run `python3 scripts/supply.py --project supply1 --out review1` after putting both files under `private/supply1/`. The report calculates each circulating amount as total supply less that list's exclusions. A positive gap means the draft shows more in circulation. A reserve of 100,000 omitted from the draft increases its implied circulation by 100,000.

| Finding | What to check |
| --- | --- |
| Missing from draft | Confirm the reserve is still excluded and review the omitted address. |
| Only in draft | Look for a new exclusion, an outdated list or an address copied incorrectly. |
| Balance differs | Compare the observation time, account, units and rounding. |
| Duplicate | Check every listed line. No totals are issued until repeats are resolved. |
| Match | Check evidence independently. A wallet missing from both lists is invisible. |

`supply.md` highlights the first 50 findings in address order. `wallets.csv` includes all addresses with input line numbers and balances in their original order per wallet. Repeated entries use space-separated values and a blank gap. A missing side has blank cells. Per-wallet gaps treat an absent row as zero. Check all rows even if the net gap is zero.

Fix a copy, then rerun with a fresh output label. Exit code 0 means the check ran, including any findings. Invalid files or a reused label return 2. This tool cannot check on-chain holdings, determine the right exclusions or guarantee acceptance.

## Platform context

- [CoinGecko supply update guide](https://support.coingecko.com/articles/1684674611-guide-how-to-use-the-coingecko-supply-update-form) (checked 2026-12-28). The form distinguishes burns from locked or vested balances and asks for the relevant chain. Verify the current form before filing.
- [CoinGecko supply FAQ](https://support.coingecko.com/articles/4098617618-Coingecko-supply-update-faq) (checked 2026-12-28). Cross-chain calculations depend on how assets are issued and bridged. This check covers a single network only.
