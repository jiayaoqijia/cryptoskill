#!/usr/bin/env python3
"""Reconcile live fills against the backtest's (or paper trader's) decisions.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

{
  "n_buckets": 5,                          # optional: signal-strength buckets
  "decisions": [                           # what the backtest traded
    {"id": "d1", "asset": "AAA", "side": "buy" | "sell", "time": <ts>,
     "price": 60000, "qty": 0.5,
     "signal": 1.8,                        # optional: strength used for bucketing
     "pnl": 42.0}                          # optional: backtest P&L attributed to the decision
  ],
  "fills": [                               # what actually executed; several fills per decision allowed
    {"decision_id": "d1", "asset": "AAA", "side": "buy", "time": <ts>,
     "price": 60012, "qty": 0.3, "fee": 7.2}
  ]
}

Per decision with fills: VWAP of its fills, total filled qty, delay from the
decision time to the first fill, fill ratio = filled / decided qty, and
    slippage_bps = s * (vwap - price) / price * 10000,   s = +1 buy, -1 sell
so a positive slippage is always a cost. Slippage cost in money =
slippage_bps / 10000 * price * filled qty.

Decisions with no fill are "missed"; fills whose decision_id is unknown are
"unmatched"; fills whose asset or side disagrees with the decision are
"mismatched" and are left out of the slippage statistics.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def parse_ts(value, field: str) -> int:
    if isinstance(value, dict):
        if set(value) != {"epoch", "unit"}:
            raise ValueError(f"{field}: epoch object needs exactly 'epoch' and 'unit'")
        epoch, unit = value["epoch"], value["unit"]
        if isinstance(epoch, bool) or not isinstance(epoch, int) or unit not in _UNIT_NS:
            raise ValueError(f"{field}: epoch must be an integer and unit one of {sorted(_UNIT_NS)}")
        return epoch * _UNIT_NS[unit]
    if isinstance(value, str):
        text = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"{field}: not ISO 8601: {value!r}") from exc
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError(f"{field}: timestamp {value!r} has no UTC offset")
        d = dt - _EPOCH
        return (d.days * 86_400 + d.seconds) * 1_000_000_000 + d.microseconds * 1_000
    raise ValueError(f"{field}: expected ISO string with offset or epoch object")


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def _positive(x, field: str) -> float:
    v = _finite(x, field)
    if v <= 0:
        raise ValueError(f"{field} must be > 0")
    return v


def _quantile(sorted_xs, q):
    """Nearest-rank quantile (q in (0, 1])."""
    if not sorted_xs:
        return None
    k = max(1, math.ceil(q * len(sorted_xs)))
    return sorted_xs[k - 1]


def _dist(xs):
    if not xs:
        return {"n": 0, "mean": None, "median": None, "p90": None, "max": None}
    s = sorted(xs)
    n = len(s)
    med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    return {"n": n, "mean": sum(s) / n, "median": med, "p90": _quantile(s, 0.9), "max": s[-1]}


def run(payload: dict) -> dict:
    raw_d, raw_f = payload.get("decisions"), payload.get("fills")
    if not isinstance(raw_d, list) or not raw_d:
        raise ValueError("decisions must be a non-empty list")
    if not isinstance(raw_f, list):
        raise ValueError("fills must be a list")
    n_buckets = payload.get("n_buckets", 5)
    if isinstance(n_buckets, bool) or not isinstance(n_buckets, int) or n_buckets < 1:
        raise ValueError("n_buckets must be a positive integer")

    decisions, order = {}, []
    for i, d in enumerate(raw_d):
        f = f"decisions[{i}]"
        did = d.get("id")
        if not isinstance(did, str) or not did or did in decisions:
            raise ValueError(f"{f}.id must be a unique non-empty string")
        side = d.get("side")
        if side not in ("buy", "sell"):
            raise ValueError(f"{f}.side must be 'buy' or 'sell'")
        rec = {"id": did, "asset": d.get("asset"), "side": side,
               "time": parse_ts(d.get("time"), f"{f}.time"),
               "price": _positive(d.get("price"), f"{f}.price"),
               "qty": _positive(d.get("qty"), f"{f}.qty"),
               "signal": None if d.get("signal") is None else _finite(d["signal"], f"{f}.signal"),
               "pnl": None if d.get("pnl") is None else _finite(d["pnl"], f"{f}.pnl"),
               "fills": []}
        if not isinstance(rec["asset"], str) or not rec["asset"]:
            raise ValueError(f"{f}.asset is required")
        decisions[did] = rec
        order.append(did)

    unmatched, mismatched, fees = [], [], 0.0
    for i, x in enumerate(raw_f):
        f = f"fills[{i}]"
        did = x.get("decision_id")
        t = parse_ts(x.get("time"), f"{f}.time")
        px = _positive(x.get("price"), f"{f}.price")
        qty = _positive(x.get("qty"), f"{f}.qty")
        fee = _finite(x.get("fee", 0.0), f"{f}.fee")
        fees += fee
        if did not in decisions:
            unmatched.append({"fill_index": i, "decision_id": did})
            continue
        d = decisions[did]
        if x.get("asset") != d["asset"] or x.get("side") != d["side"]:
            mismatched.append({"fill_index": i, "decision_id": did,
                               "fill": [x.get("asset"), x.get("side")],
                               "decision": [d["asset"], d["side"]]})
            continue
        d["fills"].append((t, px, qty, fee))

    per, slips, delays, ratios = [], [], [], []
    slip_cost, notional, wsum = 0.0, 0.0, 0.0
    missed, missed_pnl, missed_pnl_known = [], 0.0, True
    for did in order:
        d = decisions[did]
        if not d["fills"]:
            missed.append(did)
            if d["pnl"] is None:
                missed_pnl_known = False
            else:
                missed_pnl += d["pnl"]
            continue
        qty = sum(q for _, _, q, _ in d["fills"])
        vwap = sum(p * q for _, p, q, _ in d["fills"]) / qty
        s = 1.0 if d["side"] == "buy" else -1.0
        bps = s * (vwap - d["price"]) / d["price"] * 10_000
        delay = (min(t for t, _, _, _ in d["fills"]) - d["time"]) / 1e9
        cost = bps / 10_000 * d["price"] * qty
        slips.append(bps)
        delays.append(delay)
        ratios.append(qty / d["qty"])
        slip_cost += cost
        notional += d["price"] * qty
        wsum += bps * d["price"] * qty
        per.append({"id": did, "slippage_bps": bps, "delay_seconds": delay,
                    "fill_ratio": qty / d["qty"], "slippage_cost": cost})

    buckets = None
    with_signal = [decisions[i] for i in order if decisions[i]["signal"] is not None]
    if with_signal:
        if len(with_signal) != len(order):
            raise ValueError("give a signal on every decision or on none")
        ranked = sorted(with_signal, key=lambda d: (d["signal"], d["id"]))
        k = min(n_buckets, len(ranked))
        by_id = {r["id"]: r for r in per}
        buckets = []
        for b in range(k):
            members = ranked[b * len(ranked) // k:(b + 1) * len(ranked) // k]
            filled = [by_id[m["id"]] for m in members if m["id"] in by_id]
            buckets.append({
                "bucket": b + 1,
                "signal_range": [members[0]["signal"], members[-1]["signal"]],
                "decisions": len(members),
                "missed": sum(1 for m in members if m["id"] not in by_id),
                "mean_slippage_bps": (sum(r["slippage_bps"] for r in filled) / len(filled)
                                      if filled else None),
                "mean_fill_ratio": (sum(r["fill_ratio"] for r in filled) / len(filled)
                                    if filled else None),
            })

    return {
        "decisions": len(order),
        "filled": len(per),
        "missed": {"count": len(missed), "ids": missed[:50],
                   "backtest_pnl_of_missed": missed_pnl if missed_pnl_known else None},
        "unmatched_fills": unmatched,
        "mismatched_fills": mismatched,
        "slippage_bps": _dist(slips),
        "slippage_bps_notional_weighted": wsum / notional if notional else None,
        "slippage_cost_total": slip_cost,
        "fees_total": fees,
        "delay_seconds": _dist(delays),
        "fill_ratio": _dist(ratios),
        "by_signal_bucket": buckets,
        "per_decision": per,
        "note": "Bucket 1 holds the weakest signals. Costs concentrated in the strongest "
                "buckets mean the backtest overstates exactly the trades that matter most.",
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = run(payload)
    except (ValueError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
