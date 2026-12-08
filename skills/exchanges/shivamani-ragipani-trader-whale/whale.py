#!/usr/bin/env python3
"""Top-trader / whale positioning as a CROWDING GAUGE — never a copy signal.

Replaces trader-pelosi (congressional trades) from the stock pack. Why blind
copying loses: you see their position after they entered, at a size/risk that
doesn't fit your account, without their stop, hedge or exit plan — and the
visible crowd is usually the exit liquidity, not the edge. Use this only to
ask "how crowded is my side?" alongside trader-entry's funding veto.
Educational tool, not financial advice.
"""
import argparse, json, sys
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError


def latest(rows, key="longShortRatio"):
    return float(rows[-1][key]) if rows else None


def crowding_read(global_ratio, top_position_ratio, funding_pct):
    notes = []
    if global_ratio and global_ratio > 2.5:
        notes.append("Retail accounts heavily long (>2.5:1) — long side crowded.")
    if global_ratio and global_ratio < 0.5:
        notes.append("Retail accounts heavily short (<0.5:1) — short side crowded, squeeze risk.")
    if top_position_ratio and global_ratio:
        if top_position_ratio < 1 < global_ratio:
            notes.append("Top traders net short while retail is long — classic divergence; do not chase retail longs.")
        elif top_position_ratio > 1 > global_ratio:
            notes.append("Top traders net long while retail is short — divergence the other way.")
    if funding_pct is not None and abs(funding_pct) >= 0.05:
        notes.append(f"Funding {funding_pct:+.4f}%/8h confirms crowding — trader-entry veto territory.")
    return notes or ["No extreme crowding signal. Positioning is context, not a trigger."]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("symbol", nargs="?", default="BTCUSDT")
    ap.add_argument("--period", default="1h", choices=["5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d"])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    symbol = args.symbol.upper()
    client = BinanceClient()
    try:
        global_ls = client.futures_long_short_ratio(symbol, args.period, limit=24)
        top_acct = client.futures_top_account_ratio(symbol, args.period, limit=24)
        top_pos = client.futures_top_position_ratio(symbol, args.period, limit=24)
        taker = client.futures_taker_ratio(symbol, args.period, limit=24)
        oi = client.futures_open_interest(symbol)
        oi_hist = client.futures_oi_hist(symbol, args.period, limit=24)
        premium = client.futures_premium_index(symbol)
    except BinanceError as e:
        print(f"Whale tracker failed: {e}"); return 1
    funding_pct = float(premium["lastFundingRate"]) * 100
    oi_now = float(oi["openInterest"])
    oi_then = float(oi_hist[0]["sumOpenInterest"]) if oi_hist else oi_now
    result = {
        "symbol": symbol, "period": args.period,
        "global_long_short_account_ratio": latest(global_ls),
        "top_trader_account_ratio": latest(top_acct),
        "top_trader_position_ratio": latest(top_pos),
        "taker_buy_sell_ratio": latest(taker, "buySellRatio"),
        "open_interest_contracts": oi_now,
        "open_interest_change_pct_window": round((oi_now / oi_then - 1) * 100, 2) if oi_then else None,
        "funding_pct_8h": round(funding_pct, 4),
        "mark_price": float(premium["markPrice"]),
        "crowding_notes": crowding_read(latest(global_ls), latest(top_pos), funding_pct),
        "warning": "Context only. Never copy visible trades blindly: late entry, wrong size, unknown stop/hedge.",
    }
    if args.json:
        print(json.dumps(result, indent=2)); return 0
    print(f"{symbol} positioning ({args.period})  mark {result['mark_price']:.6g}")
    print(f"Global L/S accounts {result['global_long_short_account_ratio']:.2f} | "
          f"top-trader accounts {result['top_trader_account_ratio']:.2f} | "
          f"top-trader positions {result['top_trader_position_ratio']:.2f}")
    print(f"Taker buy/sell {result['taker_buy_sell_ratio']:.2f} | OI {oi_now:,.0f} contracts "
          f"({result['open_interest_change_pct_window']:+.2f}% over window) | funding {funding_pct:+.4f}%/8h")
    for note in result["crowding_notes"]:
        print(f"  - {note}")
    print(result["warning"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
