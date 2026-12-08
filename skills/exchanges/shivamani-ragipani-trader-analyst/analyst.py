#!/usr/bin/env python3
"""Multi-timeframe technical analysis on Binance klines (closed candles only).

4h = trend, 1h = setup, 15m = timing. States a bias with the numbers behind
it. A bias is a probability statement, not a prediction.
Educational tool, not financial advice.
"""
import argparse, json, sys
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError, parse_klines, closed_klines
from shared.indicators import ema, rsi, macd, atr, vwap, structure, last


def analyse(client, symbol, interval, futures=False):
    raw = (client.futures_klines if futures else client.spot_klines)(symbol, interval, limit=300)
    klines = closed_klines(parse_klines(raw))
    closes = [k["close"] for k in klines]
    line, sig, hist = macd(closes)
    return {
        "interval": interval, "candles": len(klines), "close": closes[-1],
        "ema20": last(ema(closes, 20)), "ema50": last(ema(closes, 50)),
        "ema200": last(ema(closes, 200)), "rsi14": last(rsi(closes)),
        "macd_hist": last(hist), "atr14": last(atr(klines)),
        "vwap_window": last(vwap(klines)), "structure": structure(klines),
        "swing_high_20": max(k["high"] for k in klines[-20:]),
        "swing_low_20": min(k["low"] for k in klines[-20:]),
    }


def bias(reads):
    """Long-only / short-only / neutral from 4h+1h EMA alignment."""
    votes = []
    for tf in ("4h", "1h"):
        r = reads[tf]
        if r["ema20"] and r["ema50"] and r["close"] > r["ema20"] > r["ema50"]:
            votes.append("long")
        elif r["ema20"] and r["ema50"] and r["close"] < r["ema20"] < r["ema50"]:
            votes.append("short")
        else:
            votes.append("neutral")
    if votes == ["long", "long"]:
        return "long-only"
    if votes == ["short", "short"]:
        return "short-only"
    return "neutral (timeframes disagree — waiting is a position)"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("symbol", nargs="?", default="BTCUSDT")
    ap.add_argument("--futures", action="store_true", help="use USDT-M futures klines")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    client = BinanceClient()
    try:
        reads = {tf: analyse(client, args.symbol.upper(), tf, args.futures)
                 for tf in ("4h", "1h", "15m")}
    except BinanceError as e:
        print(f"Analysis failed: {e}"); return 1
    result = {"symbol": args.symbol.upper(), "bias": bias(reads), "timeframes": reads}
    if args.json:
        print(json.dumps(result, indent=2)); return 0
    print(f"{result['symbol']}  bias: {result['bias']}")
    for tf, r in reads.items():
        def fmt(v):
            return f"{v:.6g}" if v is not None else "n/a (not enough candles)"
        print(f"\n{tf}: close {r['close']:.6g} | EMA20 {fmt(r['ema20'])} EMA50 {fmt(r['ema50'])} "
              f"EMA200 {fmt(r['ema200'])}")
        print(f"    RSI14 {r['rsi14']:.1f} | MACD hist {fmt(r['macd_hist'])} | ATR14 {fmt(r['atr14'])} "
              f"({r['atr14']/r['close']*100:.2f}% of price) | VWAP(window) {fmt(r['vwap_window'])}")
        print(f"    structure: {r['structure']} | 20-candle range {r['swing_low_20']:.6g} – {r['swing_high_20']:.6g}")
    print("\nBias is a probability, not a prediction. Confirm entries on candle closes (trader-entry).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
