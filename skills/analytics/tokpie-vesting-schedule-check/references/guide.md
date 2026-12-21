# Monthly vesting CSV guide

Use this check before sharing a schedule. It compares two statements about one token. The terms should come from an independent, agreed source. Keep names, contracts and wallet addresses out of both files.

## Try the example

From the repository root, run `python3 scripts/vesting.py --sample --out vesting-demo`. Read `out/vesting-demo/vesting.md`. The investor total is 100,000, but 25,000 appear on July 31 instead of August 31. The team schedule matches.

## Prepare a private review

Create a new folder under `private/`, for example `private/vesting1/`. Use a lowercase label with letters, digits, hyphens or underscores, starting with a letter or digit. Use at most 48 characters. Save the following two comma-separated UTF-8 files there. Keep the exact headers and column order. Export values only, with decimal points and no thousands separators, spaces, formulas or scientific notation.

### terms.csv

```csv
group,start_date,allocation,initial_unlock,cliff_months,end_month,mode,decimals
investors,2027-01-31,100000,0,6,10,after_cliff,2
team,2027-01-31,12000,0,3,6,catch_up,2
```

| Field | Meaning |
| --- | --- |
| group | Unique anonymous label starting with a lowercase letter. Use up to 40 lowercase letters, digits or hyphens. |
| start_date | Month zero in YYYY-MM-DD format. Subsequent dates use the same day of the month, capped at that month's last day. January 31 becomes February 28 or 29, then March 31. |
| allocation | Positive total in display tokens, including the initial unlock. |
| initial_unlock | Token amount available at month zero, from zero through allocation. Convert any percentage separately using its agreed base. |
| cliff_months | Whole months from start until the cliff date, including zero for no cliff. |
| end_month | Last month counted from start, 1 through 600. If terms say six months locked plus four monthly installments, use 10. |
| mode | Choose the rule below. |
| decimals | Token precision from 0 through 36, identical across all groups. Amounts can have up to 78 whole digits. |

### Choose the cliff rule explicitly

- `after_cliff` starts earning the remaining allocation at the cliff. The first full installment falls one month later. The end month must exceed the cliff.
- `catch_up` accrues from month zero. At the cliff, all installments accrued so far become available together. The end month may equal the cliff for a single final release.

For example, 12,000 tokens over six months with a three-month cliff and no initial unlock give different results. With `catch_up`, month three releases 6,000. With `after_cliff`, month three releases zero and month four releases 4,000.

The checker works in integer units. After the initial unlock, the cumulative target is the remaining units times elapsed earning months divided by total earning months, rounded down. Each release is the increase in that target. For 10 indivisible units over three months the increments are 3, 3 and 4. No units disappear.

These are local modeling choices. [OpenZeppelin's VestingWalletCliff documentation](https://docs.openzeppelin.com/contracts/5.x/api/finance#VestingWalletCliff) describes an example with a time-based cliff, checked 2026-12-21. That implementation uses seconds. This tool checks calendar installments only. It cannot simulate contract behavior, infer a promise, or verify on-chain transfers.

### schedule.csv

```csv
group,date,amount
investors,2027-07-31,25000
investors,2027-09-30,25000
investors,2027-10-31,25000
investors,2027-11-30,25000
team,2027-04-30,6000
team,2027-05-31,2000
team,2027-06-30,2000
team,2027-07-31,2000
```

Use one nonnegative release per group and date, including any initial release. Enter the change on that date, never a running balance. Missing dates count as zero. Rows may be unordered. Unknown groups, duplicate dates within a group, invalid dates or excessive precision stop the run. Check duplicate rows before combining any transfers. Limits are 100 terms rows (128 KiB) and 65,000 schedule rows (8 MiB).

## Interpret the result

Run `python3 scripts/vesting.py --project vesting1 --out review1`. Pick a fresh label each time. Exit code 0 means the comparison ran, even when differences exist. Invalid input or an existing output folder produces exit code 2.

- `vesting.md` lists the earliest 50 differences across all groups plus group totals.
- `comparison.csv` includes all submitted and expected nonzero releases plus submitted zero rows. A blank source line means there was no corresponding input row. The difference is scheduled minus expected. The running gap is the cumulative difference within each group. A match on one date can still leave a gap from earlier dates.
- `expected.csv` contains only positive releases calculated from the supplied terms. Treat it as a reference. Verify assumptions first, edit a copy of your original schedule and check again.

Use a different method for daily accrual, business-day adjustments, changing rates, milestone conditions or alternative rounding rules. A match establishes agreement between the files under these conventions only.
