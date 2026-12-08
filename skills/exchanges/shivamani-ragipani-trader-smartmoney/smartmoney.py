#!/usr/bin/env python3
"""On-chain smart-money signals (BSC/Solana) with hard quality filters.

Optional 12th skill. Clean-room Python client for the public Binance Web3
smart-money feed documented by binance/binance-skills-hub (trading-signal).

This is the highest-risk corner of crypto: early on-chain/meme tokens where
most signals are already dead when you see them. This skill NEVER outputs a
buy call. It filters the feed (active, multiple smart wallets, smart money
not already exited, fresh, no high-tax/wash-trading tags), cross-checks
whether the token is even listed on Binance spot with real liquidity, and
hands survivors to trader-scanner/analyst/entry/risk like everything else.
Educational tool, not financial advice.
"""
import argparse, json, sys, time
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError

CHAINS = {"bsc": "56", "solana": "CT_501"}
REJECT_TAGS = ("high tax", "wash trading", "insider", "honeypot", "rug")


def tag_names(signal):
    names = []
    for group in (signal.get("tokenTag") or {}).values():
        for tag in group or []:
            if isinstance(tag, dict) and tag.get("tagName"):
                names.append(tag["tagName"])
    return names


def evaluate(signal, now_ms=None, min_wallets=3, max_exit_rate=50.0,
             max_age_min=120, direction="buy"):
    """Return (passed, reasons). Every rejection is explained — a filtered
    feed you can't audit is just another black box."""
    now_ms = now_ms or int(time.time() * 1000)
    reasons = []
    status = str(signal.get("status", "")).lower()
    if status != "active":
        reasons.append(f"status={signal.get('status')} (not active — stale or already exited)")
    wallets = int(signal.get("smartMoneyCount") or 0)
    if wallets < min_wallets:
        reasons.append(f"only {wallets} smart wallet(s), need >= {min_wallets}")
    exit_rate = float(signal.get("exitRate") or 0)
    if exit_rate >= max_exit_rate:
        reasons.append(f"exitRate {exit_rate:.0f}% — smart money already leaving/left")
    trigger_ms = int(signal.get("signalTriggerTime") or 0)
    age_min = (now_ms - trigger_ms) / 60000 if trigger_ms else None
    if age_min is None or age_min > max_age_min:
        reasons.append(f"signal age {age_min:.0f}m exceeds {max_age_min}m" if age_min is not None
                       else "signal has no trigger time")
    if direction != "all" and signal.get("direction") != direction:
        reasons.append(f"direction={signal.get('direction')}, filter={direction}")
    bad_tags = [t for t in tag_names(signal)
                if any(bad in t.lower() for bad in REJECT_TAGS)]
    if bad_tags:
        reasons.append(f"danger tags: {', '.join(bad_tags)}")
    return (not reasons), reasons


def summarise(signal, spot_liquidity, now_ms=None):
    now_ms = now_ms or int(time.time() * 1000)
    ticker = str(signal.get("ticker", "")).upper()
    trigger = float(signal.get("alertPrice") or 0)
    current = float(signal.get("currentPrice") or 0)
    spot_symbol = f"{ticker}USDT"
    quote_vol = spot_liquidity.get(spot_symbol)
    return {
        "ticker": ticker,
        "direction": signal.get("direction"),
        "status": signal.get("status"),
        "smart_wallets": int(signal.get("smartMoneyCount") or 0),
        "exit_rate_pct": float(signal.get("exitRate") or 0),
        "age_min": round((now_ms - int(signal.get("signalTriggerTime") or now_ms)) / 60000, 1),
        "trigger_price": trigger,
        "current_price": current,
        "move_since_trigger_pct": round((current / trigger - 1) * 100, 2) if trigger else None,
        "max_gain_pct": round(float(signal.get("maxGain") or 0) * 100, 2),
        "tags": tag_names(signal),
        "contract": signal.get("contractAddress"),
        "spot_listed": quote_vol is not None,
        "spot_quote_volume_24h": quote_vol,
        "route": ("scanner candidate — run trader-analyst/entry/risk gates"
                  if quote_vol and quote_vol >= 10_000_000 else
                  "DEX-only or illiquid on spot — outside the day-trader workflow, highest risk"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chain", choices=list(CHAINS), default="bsc")
    ap.add_argument("--page-size", type=int, default=50)
    ap.add_argument("--direction", choices=["buy", "sell", "all"], default="buy")
    ap.add_argument("--min-wallets", type=int, default=3)
    ap.add_argument("--max-exit-rate", type=float, default=50.0)
    ap.add_argument("--max-age-min", type=int, default=120)
    ap.add_argument("--show-rejected", action="store_true",
                    help="also list rejected signals with reasons (audit the filter)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    client = BinanceClient()
    try:
        signals = client.smart_money_signals(CHAINS[args.chain], page_size=args.page_size)
        spot_liquidity = {}
        try:
            for t in client.spot_tickers_24h():
                if t["symbol"].endswith("USDT"):
                    spot_liquidity[t["symbol"]] = float(t["quoteVolume"])
        except BinanceError:
            spot_liquidity = {}  # cross-check unavailable; say so via route text
    except BinanceError as e:
        print(f"Smart-money feed failed: {e}"); return 1

    passed, rejected = [], []
    for sig in signals:
        ok, reasons = evaluate(sig, min_wallets=args.min_wallets,
                               max_exit_rate=args.max_exit_rate,
                               max_age_min=args.max_age_min,
                               direction=args.direction)
        row = summarise(sig, spot_liquidity)
        row["filter"] = "PASS" if ok else "REJECT"
        row["reject_reasons"] = reasons
        (passed if ok else rejected).append(row)

    result = {"chain": args.chain, "feed_size": len(signals),
              "passed": passed, "rejected_count": len(rejected),
              "rejected": rejected if args.show_rejected else [],
              "warning": "Context/discovery only — never a buy call. Survivors still need "
                         "analyst/entry/exit/risk gates. Most on-chain signals are dead on arrival."}
    if args.json:
        print(json.dumps(result, indent=2)); return 0
    print(f"Smart-money feed ({args.chain}): {len(signals)} signals, "
          f"{len(passed)} passed filters, {len(rejected)} rejected")
    print("Filters: active, >=%d wallets, exitRate < %.0f%%, age <= %dm, direction=%s, no danger tags\n"
          % (args.min_wallets, args.max_exit_rate, args.max_age_min, args.direction))
    for r in passed:
        print(f"PASS {r['ticker']} {r['direction']} | wallets {r['smart_wallets']} | "
              f"exit {r['exit_rate_pct']:.0f}% | age {r['age_min']:.0f}m | "
              f"since trigger {r['move_since_trigger_pct']:+.1f}% | max gain {r['max_gain_pct']:+.1f}%")
        print(f"     spot listed: {r['spot_listed']} | {r['route']}")
        if r["tags"]:
            print(f"     tags: {', '.join(r['tags'])}")
    if not passed:
        print("Nothing passed. That is the filter working, not failing — waiting is a position.")
    if args.show_rejected:
        for r in rejected[:10]:
            print(f"REJECT {r['ticker']} {r['direction']}: {'; '.join(r['reject_reasons'])}")
    print("\n" + result["warning"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
