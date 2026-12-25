#!/usr/bin/env python3
"""Per-trade excess return over a same-window benchmark, by side.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only.

{
  "round_trip_cost_bps": 15,          # charged to every strategy trade
  "charge_benchmark": true,           # also charge the benchmark leg (a tradable alternative)
  "cluster": "entry_day",             # "entry_day" (UTC calendar day) or "none"
  "trades": [
    {"id": "t1", "side": "long" | "short", "entry_time": "2025-01-02T08:00:00Z",
     "asset_return": 0.012,           # raw simple return of the traded asset over [entry, exit]
     "benchmark_return": 0.009}       # raw simple return of the benchmark over the SAME window
  ]
}

Signs and costs are applied in this order, for both legs:
    net = sign * raw_return - cost,   sign = +1 long, -1 short
so a cost is always subtracted and never credited, whatever the side.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def _utc_day(value, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO 8601 string with an offset")
    text = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field}: not ISO 8601: {value!r}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{field}: timestamp {value!r} has no UTC offset")
    return dt.astimezone(timezone.utc).date().isoformat()


def _mean(xs):
    return sum(xs) / len(xs)


def summarize(rows, cluster_key):
    n = len(rows)
    ex = [r["excess"] for r in rows]
    st = [r["strategy_net"] for r in rows]
    bm = [r["benchmark_net"] for r in rows]
    out = {
        "n_trades": n,
        "mean_strategy_net": _mean(st),
        "mean_benchmark_net": _mean(bm),
        "mean_excess": _mean(ex),
        "hit_rate_vs_benchmark": sum(1 for e in ex if e > 0) / n,
    }
    if n >= 2:
        m = _mean(ex)
        sd = math.sqrt(sum((e - m) ** 2 for e in ex) / (n - 1))
        out["t_iid"] = m / (sd / math.sqrt(n)) if sd > 0 else None
        mb = _mean(bm)
        var_b = sum((b - mb) ** 2 for b in bm)
        ms = _mean(st)
        out["beta_to_benchmark"] = (
            sum((b - mb) * (s - ms) for b, s in zip(bm, st)) / var_b if var_b > 0 else None
        )
    else:
        out["t_iid"] = None
        out["beta_to_benchmark"] = None

    if cluster_key:
        groups = {}
        for r in rows:
            groups.setdefault(r[cluster_key], []).append(r["excess"])
        g = len(groups)
        out["n_clusters"] = g
        if g >= 2:
            m = _mean(ex)
            # Cluster-robust variance of the mean (CR1 small-sample factor g / (g - 1))
            s = sum(sum(e - m for e in vals) ** 2 for vals in groups.values())
            var = (g / (g - 1)) * s / (n * n)
            out["t_clustered"] = m / math.sqrt(var) if var > 0 else None
        else:
            out["t_clustered"] = None
    return out


def run(payload: dict) -> dict:
    cost_bps = _finite(payload.get("round_trip_cost_bps"), "round_trip_cost_bps")
    if cost_bps < 0:
        raise ValueError("round_trip_cost_bps must be >= 0")
    charge_bm = payload.get("charge_benchmark")
    if not isinstance(charge_bm, bool):
        raise ValueError("charge_benchmark must be true or false (state it explicitly)")
    cluster = payload.get("cluster", "entry_day")
    if cluster not in ("entry_day", "none"):
        raise ValueError("cluster must be 'entry_day' or 'none'")
    trades = payload.get("trades")
    if not isinstance(trades, list) or not trades:
        raise ValueError("trades must be a non-empty list")

    cost = cost_bps / 10_000
    rows, seen = [], set()
    for i, t in enumerate(trades):
        field = f"trades[{i}]"
        tid = t.get("id")
        if tid is None or tid in seen:
            raise ValueError(f"{field}: id is required and must be unique")
        seen.add(tid)
        side = t.get("side")
        if side not in ("long", "short"):
            raise ValueError(f"{field}: side must be 'long' or 'short'")
        sign = 1.0 if side == "long" else -1.0
        a = _finite(t.get("asset_return"), f"{field}.asset_return")
        b = _finite(t.get("benchmark_return"), f"{field}.benchmark_return")
        if a <= -1 or b <= -1:
            raise ValueError(f"{field}: simple returns must be > -1")
        strategy_net = sign * a - cost
        benchmark_net = sign * b - (cost if charge_bm else 0.0)
        row = {"id": tid, "side": side, "strategy_net": strategy_net,
               "benchmark_net": benchmark_net, "excess": strategy_net - benchmark_net}
        if cluster == "entry_day":
            row["day"] = _utc_day(t.get("entry_time"), f"{field}.entry_time")
        rows.append(row)

    key = "day" if cluster == "entry_day" else None
    out = {"settings": {"round_trip_cost_bps": cost_bps, "charge_benchmark": charge_bm,
                        "cluster": cluster},
           "all": summarize(rows, key)}
    for side in ("long", "short"):
        subset = [r for r in rows if r["side"] == side]
        if subset:
            out[side] = summarize(subset, key)
    return out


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
