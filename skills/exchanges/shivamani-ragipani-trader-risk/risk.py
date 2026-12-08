#!/usr/bin/env python3
"""Position sizing and risk gates.

quantity = risk_budget / stop_distance. Default risk 1% of account, hard
warning above 2%. Minimum R:R gate 1.5R. Futures: liquidation must sit far
beyond the stop. Precision/minNotional come from exchangeInfo, never guessed.
Educational tool, not financial advice.
"""
import argparse, json, sys
from pathlib import Path
for _p in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent):
    if (_p / "shared").is_dir():
        sys.path.insert(0, str(_p)); break
from shared.binance_client import BinanceClient, BinanceError, symbol_filters
from shared.risk_math import (position_size, reward_risk, round_down_to_step,
                              check_min_notional, liquidation_check, funding_cost)


def evaluate(account, risk_pct, entry, stop, target=None, direction="long",
             leverage=None, min_rr=1.5, filters=None, funding_rate=None, allow_high_risk=False):
    warnings, refusals = [], []
    if entry <= 0 or stop <= 0 or (target is not None and target <= 0):
        raise ValueError("entry, stop and target must be positive prices")
    if risk_pct > 100:
        raise ValueError("risk_pct cannot exceed 100")
    if leverage is not None and not (0 < leverage <= 125):
        raise ValueError("leverage must be between 1 and 125")
    if target is not None:
        if direction == "long" and target <= entry:
            refusals.append("Target is at/below entry for a long — that is not a target. Check direction and levels.")
        if direction == "short" and target >= entry:
            refusals.append("Target is at/above entry for a short — that is not a target. Check direction and levels.")
    if risk_pct > 2 and not allow_high_risk:
        refusals.append(f"Risk {risk_pct}% exceeds the 2% ceiling. Re-run with --allow-high-risk only if this is a deliberate, written decision.")
    elif risk_pct > 1:
        warnings.append(f"Risk {risk_pct}% is above the 1% default.")
    sized = position_size(account, risk_pct, entry, stop, direction)
    qty = sized["quantity"]
    if filters:
        if filters["step_size"]:
            qty = round_down_to_step(qty, filters["step_size"])
        entry_r = round_down_to_step(entry, filters["tick_size"]) if filters["tick_size"] else entry
        stop_r = round_down_to_step(stop, filters["tick_size"]) if filters["tick_size"] else stop
    else:
        entry_r, stop_r = entry, stop
    notional_check = check_min_notional(qty, entry_r, filters["min_notional"] if filters else 0)
    if not notional_check["ok"]:
        refusals.append(f"Notional {notional_check['notional']:.2f} USDT is below minNotional "
                        f"{notional_check['min_notional']:.2f}. Binance will reject this order; "
                        "on a small account the honest answer is usually: skip the trade.")
    rr = reward_risk(entry, stop, target) if target else None
    if rr is not None and rr < min_rr:
        refusals.append(f"R:R {rr:.2f}R is below the {min_rr}R gate. Skip the trade.")
    liq = None
    if leverage:
        if leverage > 5:
            warnings.append(f"Leverage {leverage}x is above the 2x-5x default guidance. Liquidation gets close fast.")
        liq = liquidation_check(entry, stop, leverage, direction)
        if not liq["ok"]:
            refusals.append(f"Liquidation (~{liq['liquidation_price_approx']:.6g}) is not far beyond the stop "
                            f"(buffer {liq['buffer_pct']:.0f}%, need >=50%). Reduce leverage or skip.")
    result = {
        "account_usdt": account, "risk_pct": risk_pct, "direction": direction,
        "entry": entry_r, "stop": stop_r, "target": target,
        "risk_usdt": round(sized["risk_usdt"], 4),
        "stop_distance_pct": round(sized["stop_distance_pct"], 3),
        "quantity": qty, "notional_usdt": round(qty * entry_r, 2),
        "reward_risk": round(rr, 3) if rr is not None else None,
        "min_rr_gate": min_rr, "leverage": leverage,
        "margin_required_usdt": round(qty * entry_r / leverage, 2) if leverage else round(qty * entry_r, 2),
        "liquidation": liq,
        "funding_cost_per_8h_usdt": round(funding_cost(qty * entry_r, funding_rate), 4) if funding_rate is not None else None,
        "filters": filters, "warnings": warnings, "refusals": refusals,
        "verdict": "REFUSED — " + " ".join(refusals) if refusals else "SIZED — risk is defined; confirm exits and news window before any order.",
    }
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--account", type=float, required=True, help="account size in USDT")
    ap.add_argument("--risk-pct", type=float, default=1.0)
    ap.add_argument("--entry", type=float, required=True)
    ap.add_argument("--stop", type=float, required=True)
    ap.add_argument("--target", type=float)
    ap.add_argument("--direction", choices=["long", "short"], default="long")
    ap.add_argument("--leverage", type=float, help="futures only")
    ap.add_argument("--min-rr", type=float, default=1.5)
    ap.add_argument("--symbol", help="fetch tick/step/minNotional from exchangeInfo")
    ap.add_argument("--allow-high-risk", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    filters, funding = None, None
    if args.symbol:
        client = BinanceClient()
        try:
            filters = symbol_filters(client.spot_exchange_info(args.symbol), args.symbol)
        except (BinanceError, KeyError, TypeError) as e:
            print(f"Could not fetch exchange filters: {e}"); return 1
        if args.leverage:
            try:
                funding = float(client.futures_premium_index(args.symbol)["lastFundingRate"])
            except (BinanceError, KeyError, TypeError):
                funding = None  # optional context; sizing must not die on it
    try:
        r = evaluate(args.account, args.risk_pct, args.entry, args.stop, args.target,
                     args.direction, args.leverage, args.min_rr, filters, funding,
                     args.allow_high_risk)
    except ValueError as e:
        print(f"Sizing refused: {e}"); return 1
    if args.json:
        print(json.dumps(r, indent=2, default=str)); return 0 if not r["refusals"] else 2
    print(f"{r['direction'].upper()} entry {r['entry']:.6g} stop {r['stop']:.6g} "
          f"({r['stop_distance_pct']:.2f}% away)")
    print(f"Risk {r['risk_pct']}% of {r['account_usdt']:.2f} USDT = {r['risk_usdt']:.2f} USDT")
    print(f"Quantity {r['quantity']:.8g}  notional {r['notional_usdt']:.2f} USDT  "
          f"margin {r['margin_required_usdt']:.2f} USDT")
    if r["reward_risk"] is not None:
        print(f"R:R {r['reward_risk']:.2f}R (gate {r['min_rr_gate']}R)")
    if r["liquidation"]:
        print(f"Liquidation approx {r['liquidation']['liquidation_price_approx']:.6g} "
              f"(buffer beyond stop {r['liquidation']['buffer_pct']:.0f}%) — confirm exact figure on Binance")
    if r["funding_cost_per_8h_usdt"] is not None:
        print(f"Funding cost per 8h at current rate: {r['funding_cost_per_8h_usdt']:+.4f} USDT (sign depends on direction)")
    for w in r["warnings"]:
        print(f"WARNING: {w}")
    print(r["verdict"])
    return 0 if not r["refusals"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
