#!/usr/bin/env python3
"""Backtester on real Binance history. No lookahead, fees + slippage included.

Signal is evaluated on candle i's CLOSE; entry fills at candle i+1's OPEN.
A strategy that ignores fees is fiction. Small samples are labelled: n=1
proves nothing, n<30 is a hint, not evidence.
Educational tool, not financial advice.
"""
import argparse, json, math, sys, time
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError, parse_klines, closed_klines
from shared.indicators import ema, atr
from shared.risk_math import apply_fees_slippage

INTERVAL_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def download(client, symbol, interval, candles):
    """Paginated kline download respecting the 1000-candle API limit."""
    out, end_ms = [], None
    while len(out) < candles:
        batch = parse_klines(client.spot_klines(
            symbol, interval, limit=min(1000, candles - len(out) + 5), end_ms=end_ms))
        if not batch:
            break
        out = batch + out
        end_ms = batch[0]["open_time"] - 1
        if len(batch) < 10:
            break
        time.sleep(0.15)  # stay well inside weight limits
    return closed_klines(out)[-candles:]


def signal(strategy, klines, i, closes, e20, e50, atrs, direction="long"):
    """True if a signal fires on candle i's close (data <= i only)."""
    if strategy == "ema_pullback":
        if None in (e20[i], e50[i], e20[i - 1]):
            return False
        if direction == "long":
            return (closes[i] > e20[i] > e50[i]
                    and klines[i]["low"] <= e20[i] * 1.005
                    and closes[i - 1] <= e20[i - 1] * 1.005)
        return (closes[i] < e20[i] < e50[i]
                and klines[i]["high"] >= e20[i] * 0.995
                and closes[i - 1] >= e20[i - 1] * 0.995)
    if strategy == "breakout20":
        if i < 21:
            return False
        if direction == "long":
            return closes[i] > max(k["high"] for k in klines[i - 20:i])
        return closes[i] < min(k["low"] for k in klines[i - 20:i])
    raise ValueError(f"unknown strategy {strategy}")


def backtest(klines, strategy="ema_pullback", stop_atr=1.5, target_r=1.5,
             fee_pct=0.1, slippage_pct=0.02, max_hold=48, direction="long"):
    """direction: long, short, or both (first signal either way, one position
    at a time). Spot shorting isn't possible — short/both model futures,
    where funding would also apply and is NOT modelled here."""
    closes = [k["close"] for k in klines]
    e20, e50, atrs = ema(closes, 20), ema(closes, 50), atr(klines)
    trades, i = [], 60
    while i < len(klines) - 1:
        dirs = ("long", "short") if direction == "both" else (direction,)
        fired = next((d for d in dirs
                      if atrs[i] and signal(strategy, klines, i, closes, e20, e50, atrs, d)), None)
        if fired:
            sign = 1 if fired == "long" else -1
            entry_raw = klines[i + 1]["open"]
            entry = apply_fees_slippage(entry_raw, "buy" if sign > 0 else "sell",
                                        fee_pct, slippage_pct)
            stop = entry_raw - sign * stop_atr * atrs[i]
            risk = abs(entry - stop)
            target = entry + sign * target_r * risk
            exit_price, exit_reason, j = None, "time", min(i + 1 + max_hold, len(klines) - 1)
            for j in range(i + 1, min(i + 1 + max_hold, len(klines))):
                # Conservative: stop and target in one candle -> stop first.
                if (klines[j]["low"] <= stop) if sign > 0 else (klines[j]["high"] >= stop):
                    exit_price, exit_reason = stop, "stop"; break
                if (klines[j]["high"] >= target) if sign > 0 else (klines[j]["low"] <= target):
                    exit_price, exit_reason = target, "target"; break
            if exit_price is None:
                exit_price = klines[j]["close"]
            exit_fill = apply_fees_slippage(exit_price, "sell" if sign > 0 else "buy",
                                            fee_pct, slippage_pct)
            r_multiple = sign * (exit_fill - entry) / risk if risk else 0
            trades.append({"direction": fired, "entry_time": klines[i + 1]["open_time"],
                           "entry": entry, "stop": stop, "target": target,
                           "exit": exit_fill, "reason": exit_reason,
                           "r": round(r_multiple, 3)})
            i = j + 1
        else:
            i += 1
    return trades


def stats(trades):
    n = len(trades)
    if n == 0:
        return {"trades": 0, "note": "Zero trades: the system sat out. That is a valid result, not a failure."}
    rs = [t["r"] for t in trades]
    wins = [r for r in rs if r > 0]
    equity, peak, max_dd = 0.0, 0.0, 0.0
    for r in rs:
        equity += r
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    label = ("n=1 proves nothing" if n == 1 else
             "small sample — a hint, not evidence" if n < 30 else "usable sample")
    return {"trades": n, "win_rate_pct": round(len(wins) / n * 100, 1),
            "average_r": round(sum(rs) / n, 3),
            "expectancy_r_per_trade": round(sum(rs) / n, 3),
            "total_r": round(sum(rs), 2), "max_drawdown_r": round(max_dd, 2),
            "sample_label": label}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("symbol", nargs="?", default="BTCUSDT")
    ap.add_argument("--interval", default="4h", choices=list(INTERVAL_MS))
    ap.add_argument("--candles", type=int, default=1000)
    ap.add_argument("--strategy", choices=["ema_pullback", "breakout20"], default="ema_pullback")
    ap.add_argument("--stop-atr", type=float, default=1.5)
    ap.add_argument("--target-r", type=float, default=1.5)
    ap.add_argument("--fee-pct", type=float, default=0.1, help="per side; spot taker default 0.1%")
    ap.add_argument("--slippage-pct", type=float, default=0.02)
    ap.add_argument("--direction", choices=["long", "short", "both"], default="long",
                    help="short/both model futures (funding not modelled)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    client = BinanceClient()
    try:
        klines = download(client, args.symbol.upper(), args.interval, args.candles)
    except BinanceError as e:
        print(f"Backtest failed: {e}"); return 1
    trades = backtest(klines, args.strategy, args.stop_atr, args.target_r,
                      args.fee_pct, args.slippage_pct, direction=args.direction)
    result = {"symbol": args.symbol.upper(), "interval": args.interval,
              "candles": len(klines), "strategy": args.strategy, "direction": args.direction,
              "fees_pct_per_side": args.fee_pct, "slippage_pct_per_side": args.slippage_pct,
              "stats": stats(trades), "trades": trades}
    if args.json:
        print(json.dumps(result, indent=2)); return 0
    s = result["stats"]
    print(f"{result['symbol']} {args.interval} x {len(klines)} candles, {args.strategy} {args.direction}, "
          f"fees {args.fee_pct}%/side + slippage {args.slippage_pct}%/side")
    if s["trades"] == 0:
        print(s["note"]); return 0
    print(f"Trades {s['trades']} ({s['sample_label']}) | win rate {s['win_rate_pct']}% | "
          f"avg {s['average_r']}R | total {s['total_r']}R | max drawdown {s['max_drawdown_r']}R")
    for t in trades[-10:]:
        print(f"  {t['direction']} entry {t['entry']:.6g} stop {t['stop']:.6g} target {t['target']:.6g} "
              f"exit {t['exit']:.6g} ({t['reason']}) = {t['r']:+.2f}R")
    print("Past replay is not future performance. Fees/slippage modelled; funding not (spot).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
