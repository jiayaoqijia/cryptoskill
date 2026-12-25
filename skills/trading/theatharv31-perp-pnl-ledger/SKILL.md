---
name: perp-pnl-ledger
description: Compute perpetual-futures position P&L with price moves, trading fees and funding payments kept as separate signed cash flows, reporting missing funding as unknown rather than zero. Use when backtesting or reconciling a strategy in perpetual futures on any venue, or when funding could change the sign of a result.
---

# Perpetual-futures P&L ledger

**Question this answers:** what cash did each position actually make, broken into price, fees and funding?

Funding often decides whether a perp strategy is profitable, especially for multi-day holds or crowded trades. Folding it into a return series hides that. Treating missing funding as zero hides it even more.

Use it for position-level P&L of linear perpetuals (margined and settled in the quote currency). Don't use it for inverse contracts, which settle in the base asset. Adapt the formula for those. The same structure (price, fees and a periodic financing payment, kept separate) also fits CFD or swap financing if you supply those rates as `funding`.

## 1. Settle the venue conventions first (and write them down)

- **Funding interval, per market and per period.** It differs between venues (8h and 1h are both common), and it can change for one market in the middle of a sample. Some venues switch an individual market to a shorter interval automatically, for example after funding settles at its cap or floor (see References). Check the venue's documentation and announcements for each market and period. Declare every change in `funding_schedule`.
- **Boundary rule.** Does a position opened or closed *exactly* at a funding time pay that interval? The helper requires you to choose (`start_inclusive`: entry ≤ t < exit, or `end_inclusive`: entry < t ≤ exit) instead of guessing.
- **Price basis.** Which price is funding notional computed on (mark, index or oracle), and which fee tier applies (maker or taker)?
- **Sign.** With a positive rate, longs pay shorts. The cash flow is `−sign × qty × price × rate`.

## 2. Run the ledger

```bash
python3 -I scripts/perp_ledger.py < positions.json
```

Per position it reports `price_pnl`, `fees`, `net_before_funding`, `funding`, `net_pnl` and `funding_events`. Funding times must lie on the stated grid.

**Interval changes.** Declare them per asset:

```json
"funding_schedule": {"XYZ": [{"from": "2025-06-10T09:00:00Z", "interval_seconds": 3600}]}
```

Each segment applies from its `from` time (inclusive) until the next segment starts. Before the first segment, the global interval and anchor apply. A segment's `anchor` defaults to its `from`.
- A funding record that is not on the grid in force at its own time is an **error**, not a silent skip, so an undeclared switch to hourly funding can't go unnoticed.
- `observed_intervals` lists the runs of gaps between consecutive funding records per asset. A new run with a shorter interval is the sign of a switch. A longer gap usually means a missing record.

If any expected funding time in the holding window has no record, `funding` and `net_pnl` are `null` and `missing_funding_times` lists the gaps. Fill them or report the result as "before funding". Never silently treat them as zero.

## 3. Check the result

- **Size of funding.** Compare total funding with total price P&L. If funding is more than a small fraction, the strategy is partly a funding trade, and its edge depends on the funding regime continuing.
- **Funding by side.** Look at funding separately for longs and shorts. In persistent positive-funding regimes, shorts collect and longs pay.
- **Funding and returns together.** A strategy that is long when funding is high is often long when the market is crowded.
- **Slippage and capacity.** Fees here are proportional, so add a slippage or impact model separately.

## 4. Report

Give totals for price, fees, funding and net, plus the list of positions with unknown funding. Never report a net figure that silently drops unknown funding.

## References

- S. He, A. Manela, O. Ross, V. von Wachter (2022), "Fundamentals of Perpetual Futures", arXiv:2212.06888.
- Venue documentation for funding intervals, caps, price basis and settlement timing (check the version in force for your sample period).
- Example of an automatic interval change: Binance (2025-04-25), "Important Updates on Funding Rate Settlement Frequency of USDⓈ-M Perpetual Contracts (2025-05-02)": from 2025-05-02 a contract whose previous settlement reached the funding cap or floor moves to hourly settlement from the next hour, without a separate announcement, and is not automatically reverted. https://www.binance.com/en/support/announcement/3243c81a35bd4f0c86a37315c3dc96cc
