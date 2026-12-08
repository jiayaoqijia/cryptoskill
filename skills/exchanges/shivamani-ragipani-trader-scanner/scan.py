#!/usr/bin/env python3
"""Crypto scanner: liquid USDT pairs ranked by momentum + structure.

Liquidity first: minimum 24h quote volume, stablecoin pairs and leveraged
tokens (UP/DOWN/BULL/BEAR) excluded. A scan is a watchlist, not a buy list.
Educational tool, not financial advice.
"""
import argparse, json, sys
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError, parse_klines, closed_klines
from shared.indicators import ema, last

STABLE_BASES = {"USDT", "USDC", "FDUSD", "TUSD", "DAI", "BUSD", "USDP", "USD1", "RWUSD", "USDE", "USDX", "PYUSD", "USDS", "FDUSD", "BFUSD", "AEUR", "RLUSD", "USDD", "USDY", "USDM", "USDO", "USDZ", "EUR", "GBP", "TRY", "BRL", "ARS", "JPY", "MXN", "PLN", "RON", "UAH", "ZAR", "IDRT", "NGN", "RUB", "UAH"}
LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def is_excluded(symbol, quote="USDT"):
    if not symbol.endswith(quote):
        return True
    base = symbol[: -len(quote)]
    if base in STABLE_BASES or not base:
        return True
    # Leveraged tokens end in UP/DOWN/BULL/BEAR (e.g. BTCUP, ETHDOWN).
    # Guard real coins whose name merely ends that way by requiring the
    # remaining stem to be a plausible base (<=6 chars) — BTCUP->BTC.
    for suf in LEVERAGED_SUFFIXES:
        if base.endswith(suf) and 2 <= len(base) - len(suf) <= 6 and base not in ("JUP",):
            return True
    return False


def is_stable_like(symbol, price, change_24h_pct):
    """Catch stablecoins not in the known list: USD-named base pinned to $1."""
    base = symbol[:-4] if symbol.endswith("USDT") else symbol
    return "USD" in base and 0.98 <= price <= 1.02 and abs(change_24h_pct) < 0.5


def score_pair(client, symbol, interval, change_24h_pct=0.0):
    klines = closed_klines(parse_klines(client.spot_klines(symbol, interval, limit=220)))
    if len(klines) < 60:
        return None
    closes = [k["close"] for k in klines]
    e20, e50, e200 = last(ema(closes, 20)), last(ema(closes, 50)), last(ema(closes, 200))
    price = closes[-1]
    vols = [k["quote_volume"] for k in klines]
    vol_ratio = vols[-1] / (sum(vols[-21:-1]) / 20) if sum(vols[-21:-1]) else 0
    prior_high = max(k["high"] for k in klines[-21:-1])
    prior_low = min(k["low"] for k in klines[-21:-1])
    score, tags = 0, []
    if e20 and e50 and price > e20 > e50:
        score += 2; tags.append("EMA20>EMA50, price above both")
    if e200 and price > e200:
        score += 1; tags.append("above EMA200")
    if price > prior_high:
        score += 2; tags.append("20-candle breakout close")
    if vol_ratio >= 1.5:
        score += 1; tags.append(f"volume expansion {vol_ratio:.1f}x")
    # EMA alignment is a trailing signal: a coin in freefall today can still
    # score. Penalise falling knives so they don't top a long watchlist.
    if change_24h_pct <= -8:
        score -= 2; tags.append(f"falling knife today ({change_24h_pct:+.1f}% 24h) -2")
    elif change_24h_pct <= -4:
        score -= 1; tags.append(f"weak today ({change_24h_pct:+.1f}% 24h) -1")
    return {"symbol": symbol, "price": price, "score": score, "tags": tags,
            "ema20": e20, "ema50": e50, "ema200": e200,
            "volume_ratio": round(vol_ratio, 2),
            "trigger_long_close_above": prior_high,
            "distance_to_trigger_pct": round((prior_high / price - 1) * 100, 2) if price else None,
            "invalidation_close_below": prior_low}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quote", default="USDT")
    ap.add_argument("--min-quote-volume", type=float, default=10_000_000,
                    help="minimum 24h quote volume (liquidity filter)")
    ap.add_argument("--interval", default="4h", choices=["15m", "1h", "4h", "1d"])
    ap.add_argument("--candidates", type=int, default=25, help="pairs to deep-scan")
    ap.add_argument("--show", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    client = BinanceClient()
    try:
        tickers = client.spot_tickers_24h()
    except BinanceError as e:
        print(f"Scan failed: {e}"); return 1
    liquid = []
    for t in tickers:
        sym = t["symbol"]
        if is_excluded(sym, args.quote):
            continue
        qv = float(t["quoteVolume"])
        if qv < args.min_quote_volume:
            continue
        if is_stable_like(sym, float(t["lastPrice"]), float(t["priceChangePercent"])):
            continue
        # Thin/wash-traded flag: huge volume but almost no trades.
        trades = int(t["count"])
        liquid.append({"symbol": sym, "quote_volume_24h": qv,
                       "change_24h_pct": float(t["priceChangePercent"]),
                       "trades_24h": trades,
                       "wash_flag": trades < 5000 and qv > 50_000_000})
    liquid.sort(key=lambda x: x["quote_volume_24h"], reverse=True)
    results = []
    for cand in liquid[: args.candidates]:
        try:
            scored = score_pair(client, cand["symbol"], args.interval, cand["change_24h_pct"])
        except BinanceError:
            continue
        if scored:
            scored.update({k: cand[k] for k in ("quote_volume_24h", "change_24h_pct", "wash_flag")})
            results.append(scored)
    results.sort(key=lambda x: (x["score"], -(x["distance_to_trigger_pct"] or 999), x["quote_volume_24h"]), reverse=True)
    results = results[: args.show]
    if args.json:
        print(json.dumps({"interval": args.interval, "watchlist": results}, indent=2))
        return 0 if results else 1
    print(f"Watchlist ({args.interval} closes, min 24h volume {args.min_quote_volume:,.0f} {args.quote})")
    print("A scan is a list to analyse, not a list to buy. Waiting is a position.\n")
    for r in results:
        flag = "  [thin/wash-traded?]" if r["wash_flag"] else ""
        print(f"{r['symbol']:<14} score {r['score']}/6  price {r['price']:.6g}  "
              f"24h {r['change_24h_pct']:+.2f}%  vol {r['quote_volume_24h']/1e6:.0f}M{flag}")
        print(f"               {'; '.join(r['tags']) or 'no setup tags'}")
        print(f"               trigger: {args.interval} CLOSE above {r['trigger_long_close_above']:.6g} "
              f"({r['distance_to_trigger_pct']:+.1f}% away) | "
              f"invalidation close below {r['invalidation_close_below']:.6g}")
    return 0 if results else 1


if __name__ == "__main__":
    raise SystemExit(main())
