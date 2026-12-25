#!/usr/bin/env python3
"""Turnover, breakeven cost and cost sensitivity of a portfolio of target weights.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only.

{
  "periods_per_year": 365,                 # for annualising means and Sharpe ratios
  "turnover_basis": "drifted",             # REQUIRED: "drifted" or "previous_target"
  "count_initial_trade": true,             # optional: count building the first book from flat
  "cost_bps": [0, 5, 10, 20],              # optional: cost per unit of traded notional, one way
  "buffers": [0, 0.02],                    # optional: no-trade band widths in weight units
  "periods": [
    {"time": "2025-01-01", "weights": {"AAA": 0.5, "BBB": -0.5},
                           "returns": {"AAA": 0.012, "BBB": 0.004}}
  ]
}

Weights are fractions of equity held over the period (negative = short) and
returns are the simple returns of each asset over that same period. Include
funding in the returns if the book holds perpetuals.

Per period, with current weights c (before trading) and held weights h:
    traded_t = sum_i |h_i - c_i|            (fraction of equity traded)
    gross_t  = sum_i h_i * r_i
    net_t(k) = gross_t - k/10000 * traded_t (k = cost in bps of traded notional)
Breakeven cost = mean(gross) / mean(traded) * 10000 bps: the cost at which the
mean net return is zero.

turnover_basis:
    "drifted"          c = previous held weights after the period's returns:
                       h_i (1 + r_i) / (1 + gross_t). This is what a real book
                       must trade to get back to target.
    "previous_target"  c = previous held weights, ignoring drift.

Buffers (no-trade band of width b): for each asset, if |target - c| <= b no
trade is made; otherwise the asset is traded to the near edge of the band,
target - sign(target - c) * b. b = 0 trades to target every period.
"""

from __future__ import annotations

import json
import math
import sys


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def _number_list(raw, field: str, minimum: float) -> list:
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{field} must be a non-empty list")
    out = []
    for j, x in enumerate(raw):
        v = _finite(x, f"{field}[{j}]")
        if v < minimum:
            raise ValueError(f"{field}[{j}] must be >= {minimum}")
        out.append(v)
    return out


def _weights(raw, field: str) -> dict:
    if not isinstance(raw, dict):
        raise ValueError(f"{field} must be an object of asset -> number")
    return {a: _finite(v, f"{field}[{a!r}]") for a, v in raw.items()}


def _mean(xs):
    return sum(xs) / len(xs)


def _sharpe(xs, periods_per_year: float):
    m = _mean(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    if var <= 0:
        return None
    return m / math.sqrt(var) * math.sqrt(periods_per_year)


def simulate(periods, buffer: float, basis: str, count_initial: bool):
    current: dict = {}
    gross, traded = [], []
    for i, p in enumerate(periods):
        target, rets = p["weights"], p["returns"]
        held = {}
        for a in sorted(set(target) | set(current)):
            tgt, cur = target.get(a, 0.0), current.get(a, 0.0)
            diff = tgt - cur
            if abs(diff) <= buffer:
                held[a] = cur
            else:
                held[a] = tgt - math.copysign(buffer, diff)
        turn = sum(abs(held[a] - current.get(a, 0.0)) for a in held)
        traded.append(turn if (i > 0 or count_initial) else 0.0)
        g = 0.0
        for a, w in held.items():
            if w == 0.0:
                continue
            if a not in rets:
                raise ValueError(f"periods[{i}] ({p['time']}): weight on {a!r} but no return")
            g += w * rets[a]
        gross.append(g)
        if basis == "drifted":
            if 1.0 + g <= 0:
                raise ValueError(f"periods[{i}] ({p['time']}): book lost all equity")
            current = {a: w * (1.0 + rets.get(a, 0.0)) / (1.0 + g) for a, w in held.items()}
        else:
            current = dict(held)
    return gross, traded


def summarise(gross, traded, costs, ppy):
    mean_g, mean_t = _mean(gross), _mean(traded)
    grid = []
    for k in costs:
        net = [g - k / 10_000 * t for g, t in zip(gross, traded)]
        cost_mean = k / 10_000 * mean_t
        grid.append({
            "cost_bps": k,
            "net_mean_annual": _mean(net) * ppy,
            "net_sharpe_annual": _sharpe(net, ppy),
            "cost_share_of_gross": cost_mean / mean_g if mean_g > 0 else None,
        })
    return {
        "gross_mean_annual": mean_g * ppy,
        "gross_sharpe_annual": _sharpe(gross, ppy),
        "traded_per_period_mean": mean_t,
        "turnover_annual": mean_t * ppy,
        "breakeven_cost_bps": (mean_g / mean_t * 10_000) if mean_t > 0 else None,
        "cost_grid": grid,
    }


def run(payload: dict) -> dict:
    ppy = _finite(payload.get("periods_per_year"), "periods_per_year")
    if ppy <= 0:
        raise ValueError("periods_per_year must be > 0")
    basis = payload.get("turnover_basis")
    if basis not in ("drifted", "previous_target"):
        raise ValueError("turnover_basis is required: 'drifted' or 'previous_target'")
    count_initial = payload.get("count_initial_trade", True)
    if not isinstance(count_initial, bool):
        raise ValueError("count_initial_trade must be true or false")
    costs = _number_list(payload.get("cost_bps", [0, 5, 10, 20]), "cost_bps", 0.0)
    buffers = _number_list(payload.get("buffers", [0]), "buffers", 0.0)

    raw = payload.get("periods")
    if not isinstance(raw, list) or len(raw) < 2:
        raise ValueError("periods must be a list with at least 2 entries")
    periods, seen = [], set()
    for i, p in enumerate(raw):
        if not isinstance(p, dict):
            raise ValueError(f"periods[{i}] must be an object")
        label = p.get("time")
        if not isinstance(label, str) or not label or label in seen:
            raise ValueError(f"periods[{i}].time must be a unique non-empty string")
        seen.add(label)
        periods.append({"time": label,
                        "weights": _weights(p.get("weights"), f"periods[{i}].weights"),
                        "returns": _weights(p.get("returns"), f"periods[{i}].returns")})

    gross_exposure = [sum(abs(w) for w in p["weights"].values()) for p in periods]
    results = []
    for b in buffers:
        gross, traded = simulate(periods, b, basis, count_initial)
        results.append({"buffer": b, **summarise(gross, traded, costs, ppy)})

    return {
        "settings": {"periods_per_year": ppy, "turnover_basis": basis,
                     "count_initial_trade": count_initial, "n_periods": len(periods)},
        "target_gross_exposure_mean": _mean(gross_exposure),
        "by_buffer": results,
        "note": "traded is a fraction of equity; cost_bps applies to every unit traded. "
                "Breakeven assumes cost is linear in traded notional, so market impact "
                "that grows with size makes the true breakeven lower.",
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = run(payload)
    except (ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
