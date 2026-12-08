#!/usr/bin/env python3
"""Exit planning BEFORE entry: TP1/TP2, breakeven, trailing, invalidation.

If you cannot state where you get out (win, lose, or time), you do not have
a trade — you have a hope. Educational tool, not financial advice.
"""
import argparse, json, sys
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.risk_math import reward_risk


def plan(entry, stop, direction="long", tp1_r=1.5, tp2_r=2.5, atr_value=None, max_candles=24, interval="1h"):
    if entry <= 0 or stop <= 0:
        raise ValueError("entry and stop must be positive prices")
    if tp1_r <= 0 or tp2_r <= tp1_r:
        raise ValueError("require 0 < tp1_r < tp2_r (TP1 is hit before TP2)")
    if atr_value is not None and atr_value <= 0:
        raise ValueError("atr must be positive")
    if max_candles <= 0:
        raise ValueError("max_candles must be positive")
    risk = abs(entry - stop)
    if risk == 0:
        raise ValueError("stop must differ from entry")
    sign = 1 if direction == "long" else -1
    if (direction == "long" and stop >= entry) or (direction == "short" and stop <= entry):
        raise ValueError(f"{direction} stop is on the wrong side of entry")
    tp1, tp2 = entry + sign * tp1_r * risk, entry + sign * tp2_r * risk
    trail = (f"Trail behind the last swing {'low' if direction=='long' else 'high'}, "
             f"or {2*atr_value:.6g} (2x ATR) from the extreme close, whichever is tighter — "
             "only on candle closes, never intraday wicks.") if atr_value else \
            "Trail behind the last swing point on candle closes only (pass --atr for a 2xATR trail)."
    return {
        "direction": direction, "entry": entry, "stop": stop,
        "risk_per_unit": risk, "risk_pct_of_entry": risk / entry * 100,
        "tp1": tp1, "tp1_r": reward_risk(entry, stop, tp1), "tp1_action": "Close 50%, move stop to breakeven (entry + fees).",
        "tp2": tp2, "tp2_r": reward_risk(entry, stop, tp2), "tp2_action": "Close remainder, or trail the rest.",
        "breakeven_trigger": tp1,
        "trailing_rule": trail,
        "time_exit": f"If neither TP1 nor stop hits within {max_candles} x {interval} candles, exit at market on a close — the setup has expired.",
        "invalidation": f"A {interval} CLOSE {'below' if direction=='long' else 'above'} {stop:.6g} proves the trade wrong. Exit; do not widen the stop, do not average down.",
        "funding_note": "Futures: funding settles 00:00/08:00/16:00 UTC. Holding through settlements against crowded funding is a cost — count it in the R.",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--entry", type=float, required=True)
    ap.add_argument("--stop", type=float, required=True)
    ap.add_argument("--direction", choices=["long", "short"], default="long")
    ap.add_argument("--tp1-r", type=float, default=1.5)
    ap.add_argument("--tp2-r", type=float, default=2.5)
    ap.add_argument("--atr", type=float)
    ap.add_argument("--max-candles", type=int, default=24)
    ap.add_argument("--interval", default="1h")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        p = plan(args.entry, args.stop, args.direction, args.tp1_r, args.tp2_r,
                 args.atr, args.max_candles, args.interval)
    except ValueError as e:
        print(f"Exit plan refused: {e}"); return 1
    if args.json:
        print(json.dumps(p, indent=2)); return 0
    print(f"{p['direction'].upper()} entry {p['entry']:.6g}  stop {p['stop']:.6g}  "
          f"risk/unit {p['risk_per_unit']:.6g} ({p['risk_pct_of_entry']:.2f}%)")
    print(f"TP1 {p['tp1']:.6g} ({p['tp1_r']:.2f}R): {p['tp1_action']}")
    print(f"TP2 {p['tp2']:.6g} ({p['tp2_r']:.2f}R): {p['tp2_action']}")
    print(f"Trailing: {p['trailing_rule']}")
    print(f"Time exit: {p['time_exit']}")
    print(f"Invalidation: {p['invalidation']}")
    print(p["funding_note"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
