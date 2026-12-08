#!/usr/bin/env python3
"""Crypto market context: Fear & Greed, BTC dominance, funding/OI extremes.

Replaces earnings/sector rotation. Macro rule: stay out around CPI/FOMC
prints — spreads widen and stops get hunted. Listing/delisting awareness:
a delisting announcement is an exit signal, not a dip to buy.
Educational tool, not financial advice.
"""
import argparse, json, sys, urllib.request, urllib.error
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "binance-day-trader-skill/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def fear_greed():
    data = fetch_json("https://api.alternative.me/fng/?limit=1")
    row = data["data"][0]
    return {"value": int(row["value"]), "label": row["value_classification"]}


def btc_dominance():
    data = fetch_json("https://api.coingecko.com/api/v3/global")
    pct = data["data"]["market_cap_percentage"]
    return {"btc_dominance_pct": round(pct["btc"], 2),
            "eth_dominance_pct": round(pct.get("eth", 0), 2),
            "total_market_cap_usd": data["data"]["total_market_cap"]["usd"]}


def funding_extremes(client, top=5):
    rows = client.futures_premium_index()
    parsed = [{"symbol": r["symbol"], "funding_pct_8h": float(r["lastFundingRate"]) * 100}
              for r in rows if r["symbol"].endswith("USDT")]
    parsed.sort(key=lambda x: x["funding_pct_8h"])
    return {"most_negative": parsed[:top], "most_positive": parsed[-top:][::-1]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    client = BinanceClient()
    context, unavailable = {}, {}
    for name, fn in (("fear_greed", fear_greed), ("dominance", btc_dominance),
                     ("funding_extremes", lambda: funding_extremes(client))):
        try:
            context[name] = fn()
        except Exception as e:  # partial context beats invented context
            unavailable[name] = f"unavailable ({type(e).__name__}: {e})"
    context["unavailable"] = unavailable
    context["rules"] = [
        "Stay out around CPI/FOMC prints: no new entries in the hour either side.",
        "Funding extremes = crowded positioning; see trader-entry veto.",
        "BTC dominance rising + alts bleeding = risk-off; trade BTC or nothing.",
        "Delisting announcement on a held coin = exit plan now, not averaging down.",
        "New listings are volatility traps for the first days; scanner excludes thin pairs for a reason.",
    ]
    if args.json:
        print(json.dumps(context, indent=2)); return 0
    if "fear_greed" in context:
        fg = context["fear_greed"]
        print(f"Fear & Greed: {fg['value']} ({fg['label']})")
    if "dominance" in context:
        d = context["dominance"]
        print(f"BTC dominance {d['btc_dominance_pct']}% | ETH {d['eth_dominance_pct']}% | "
              f"total mcap ${d['total_market_cap_usd']/1e12:.2f}T")
    if "funding_extremes" in context:
        fe = context["funding_extremes"]
        print("Most positive funding (crowded longs): " +
              ", ".join(f"{r['symbol']} {r['funding_pct_8h']:+.4f}%" for r in fe["most_positive"]))
        print("Most negative funding (crowded shorts): " +
              ", ".join(f"{r['symbol']} {r['funding_pct_8h']:+.4f}%" for r in fe["most_negative"]))
    for name, why in unavailable.items():
        print(f"{name}: {why} — shown as missing, never invented.")
    print("\nRules:")
    for rule in context["rules"]:
        print(f"  - {rule}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
