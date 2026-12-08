#!/usr/bin/env python3
"""Entry check with closes-only discipline.

Trigger = a candle CLOSE confirming the setup, never a wick. Includes the
funding-crowding veto: don't short into deeply negative funding at lows,
don't long into euphoric funding at highs.
Educational tool, not financial advice.
"""
import argparse, json, sys
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError, parse_klines, closed_klines
from shared.indicators import ema, rsi, last

# Funding per 8h. |rate| beyond these is crowded positioning.
EUPHORIC_FUNDING = 0.0005    # +0.05%/8h: longs paying heavily
CAPITULATION_FUNDING = -0.0005


def funding_veto(direction, rate):
    if rate is None:
        return None
    if direction == "long" and rate >= EUPHORIC_FUNDING:
        return f"VETO: funding {rate*100:+.4f}%/8h — longs are crowded and paying; a long here buys other people's exit."
    if direction == "short" and rate <= CAPITULATION_FUNDING:
        return f"VETO: funding {rate*100:+.4f}%/8h — shorts are crowded; shorting into capitulation funding at lows is squeeze fuel."
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("symbol", nargs="?", default="BTCUSDT")
    ap.add_argument("--direction", choices=["long", "short"], default="long")
    ap.add_argument("--interval", default="1h", choices=["15m", "1h", "4h", "1d"])
    ap.add_argument("--trigger", type=float, help="trigger level; default = prior 20-candle extreme")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    symbol = args.symbol.upper()
    client = BinanceClient()
    try:
        klines = closed_klines(parse_klines(client.spot_klines(symbol, args.interval, limit=300)))
        trend = closed_klines(parse_klines(client.spot_klines(symbol, "4h", limit=300)))
        try:
            funding = float(client.futures_premium_index(symbol)["lastFundingRate"])
        except (BinanceError, KeyError, TypeError):
            funding = None  # unavailable/spot-only: say so rather than invent
    except BinanceError as e:
        print(f"Entry check failed: {e}"); return 1

    closes = [k["close"] for k in klines]
    price, prev_close = closes[-1], closes[-2]
    if args.trigger:
        trigger = args.trigger
    elif args.direction == "long":
        trigger = max(k["high"] for k in klines[-21:-1])
    else:
        trigger = min(k["low"] for k in klines[-21:-1])
    fired = price > trigger if args.direction == "long" else price < trigger
    # A trigger that fires deep inside a flush candle is a trap: price is
    # already far past the level with no nearby support to price a target.
    extension_pct = abs(price - trigger) / trigger * 100
    flush_trap = fired and extension_pct > 2.0

    tcloses = [k["close"] for k in trend]
    e20_4h, e50_4h = last(ema(tcloses, 20)), last(ema(tcloses, 50))
    trend_ok = (tcloses[-1] > e20_4h > e50_4h) if args.direction == "long" else (tcloses[-1] < e20_4h < e50_4h)
    vols = [k["quote_volume"] for k in klines]
    vol_ratio = vols[-1] / (sum(vols[-21:-1]) / 20) if sum(vols[-21:-1]) else 0
    veto = funding_veto(args.direction, funding)

    checklist = {
        "trend_4h_aligned": bool(trend_ok),
        "trigger_close_confirmed": bool(fired),
        "not_a_flush_trap": not flush_trap,
        "volume_expansion_1.2x": vol_ratio >= 1.2,
        "funding_not_crowded": veto is None,
        "rsi_not_extreme": (last(rsi(closes)) < 75) if args.direction == "long" else (last(rsi(closes)) > 25),
    }
    trigger_note = None
    if args.trigger and ((args.direction == "long" and trigger < price) or
                         (args.direction == "short" and trigger > price)):
        trigger_note = ("Custom trigger is already through price — if this level was meant as a "
                        "breakout trigger, check it; a trigger behind price confirms nothing.")
    verdict = "SETUP ARMED — plan exits (trader-exit) and size (trader-risk) before any order" \
        if all(checklist.values()) else "NO TRADE — checklist incomplete. Waiting is a position."
    result = {"symbol": symbol, "direction": args.direction, "interval": args.interval,
              "last_close": price, "prev_close": prev_close, "trigger_level": trigger,
              "extension_beyond_trigger_pct": round(extension_pct, 3),
              "funding_rate_8h": funding, "funding_veto": veto,
              "volume_ratio": round(vol_ratio, 2), "rsi14": last(rsi(closes)),
              "checklist": checklist, "verdict": verdict, "trigger_note": trigger_note,
              "note": "Also confirm: logical stop exists, R:R >= 1.5 (trader-risk), no CPI/FOMC print imminent (trader-news)."}
    if args.json:
        print(json.dumps(result, indent=2)); return 0
    print(f"{symbol} {args.direction} ({args.interval} closes)  last close {price:.6g}  trigger {trigger:.6g}")
    print(f"funding: {funding*100:+.4f}%/8h" if funding is not None else "funding: unavailable (spot-only pair or geo-blocked) — veto not applied, check manually")
    if veto:
        print(veto)
    for k, v in checklist.items():
        print(f"  [{'x' if v else ' '}] {k}")
    if trigger_note:
        print(f"NOTE: {trigger_note}")
    print(verdict)
    print(result["note"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
