#!/usr/bin/env python3
"""Profile a closed-trade ledger: horizon, overlap, concurrency, exits, concentration.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

{
  "horizon_edges_hours": [6, 24, 72],   # bucket edges: <=6, (6,24], (24,72], >72
  "stated_horizon_hours": [6, 72],      # optional: the horizon the strategy claims, (lo, hi]
  "trades": [
    {"id": "t1", "strategy": "s1", "asset": "BBB", "side": "long" | "short",
     "entry_time": <ts>, "exit_time": <ts>, "pnl": 1.25, "exit_reason": "target"}
  ]
}

Optional capacity replay:
  "capacity": {"max_per_asset_side": 1, "max_total": 3}
Trades are admitted in entry order (ties by id); a trade is skipped when its
(asset, side) or the whole book is full. Reports skipped trades and admitted P&L.

Overlap: two trades with the same (strategy, asset, side) whose [entry, exit)
intervals intersect. Concurrency: the maximum number of open trades at any instant,
treating intervals as [entry, exit). Concentration reports how much of total P&L
the best trade and the best UTC exit day contribute, and the total without them.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_SEC = 1_000_000_000
_HOUR = 3600 * _SEC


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
        return (d.days * 86_400 + d.seconds) * _SEC + d.microseconds * 1_000
    raise ValueError(f"{field}: expected ISO string with offset or epoch object")


def _day(ns: int) -> str:
    return datetime.fromtimestamp(ns // _SEC, tz=timezone.utc).date().isoformat()


def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _edges(value, field):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{field} must be a non-empty list of hours")
    out = []
    for x in value:
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
            raise ValueError(f"{field} values must be positive numbers")
        out.append(float(x))
    if out != sorted(set(out)):
        raise ValueError(f"{field} must be strictly increasing")
    return out


def _label(lo, hi):
    if lo is None:
        return f"<={hi:g}h"
    if hi is None:
        return f">{lo:g}h"
    return f"({lo:g},{hi:g}]h"


def run(payload: dict) -> dict:
    edges = _edges(payload.get("horizon_edges_hours", [6, 24, 72]), "horizon_edges_hours")
    stated = payload.get("stated_horizon_hours")
    if stated is not None:
        if (not isinstance(stated, list) or len(stated) != 2
                or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in stated)
                or not 0 <= stated[0] < stated[1]):
            raise ValueError("stated_horizon_hours must be [lo, hi] with 0 <= lo < hi")
    trades = payload.get("trades")
    if not isinstance(trades, list) or not trades:
        raise ValueError("trades must be a non-empty list")

    rows, seen = [], set()
    for i, t in enumerate(trades):
        field = f"trades[{i}]"
        tid = t.get("id")
        if tid is None or tid in seen:
            raise ValueError(f"{field}: id is required and must be unique")
        seen.add(tid)
        if t.get("side") not in ("long", "short"):
            raise ValueError(f"{field}: side must be 'long' or 'short'")
        for key in ("strategy", "asset"):
            if not isinstance(t.get(key), str) or not t.get(key):
                raise ValueError(f"{field}: {key} is required")
        a = parse_ts(t.get("entry_time"), f"{field}.entry_time")
        b = parse_ts(t.get("exit_time"), f"{field}.exit_time")
        if b <= a:
            raise ValueError(f"{field}: exit_time must be after entry_time")
        pnl = t.get("pnl")
        if isinstance(pnl, bool) or not isinstance(pnl, (int, float)) or not math.isfinite(pnl):
            raise ValueError(f"{field}: pnl must be a finite number")
        rows.append({"id": tid, "strategy": t["strategy"], "asset": t["asset"], "side": t["side"],
                     "a": a, "b": b, "hours": (b - a) / _HOUR, "pnl": float(pnl),
                     "reason": t.get("exit_reason") or "unspecified"})

    hours = [r["hours"] for r in rows]
    bounds = [None] + edges + [None]
    buckets = {}
    for lo, hi in zip(bounds[:-1], bounds[1:]):
        sel = [r for r in rows if (lo is None or r["hours"] > lo) and (hi is None or r["hours"] <= hi)]
        buckets[_label(lo, hi)] = {"count": len(sel), "pnl": sum(r["pnl"] for r in sel)}

    horizon = {"min_hours": min(hours), "median_hours": _median(hours),
               "max_hours": max(hours), "buckets": buckets}
    if stated is not None:
        outside = [r["id"] for r in rows if not stated[0] < r["hours"] <= stated[1]]
        horizon["stated_horizon_hours"] = stated
        horizon["outside_stated_horizon"] = {"count": len(outside), "share": len(outside) / len(rows),
                                             "ids": outside}

    # Overlap within (strategy, asset, side)
    overlaps = []
    groups = {}
    for r in rows:
        groups.setdefault((r["strategy"], r["asset"], r["side"]), []).append(r)
    for key, items in groups.items():
        items.sort(key=lambda r: (r["a"], r["b"]))
        open_ = []
        for r in items:
            open_ = [o for o in open_ if o["b"] > r["a"]]
            overlaps.extend({"strategy": key[0], "asset": key[1], "side": key[2],
                             "first": o["id"], "second": r["id"]} for o in open_)
            open_.append(r)

    # Concurrency sweep; exits (-1) sort before entries (+1) at the same instant
    events = sorted([(r["a"], 1) for r in rows] + [(r["b"], -1) for r in rows],
                    key=lambda e: (e[0], e[1]))
    cur = peak = 0
    for _, step in events:
        cur += step
        peak = max(peak, cur)

    reasons = {}
    for r in rows:
        d = reasons.setdefault(r["reason"], {"count": 0, "pnl": 0.0})
        d["count"] += 1
        d["pnl"] += r["pnl"]

    total = sum(r["pnl"] for r in rows)
    best = max(rows, key=lambda r: r["pnl"])
    by_day = {}
    for r in rows:
        day = _day(r["b"])
        by_day[day] = by_day.get(day, 0.0) + r["pnl"]
    best_day = max(by_day, key=by_day.get)
    concentration = {
        "total_pnl": total,
        "best_trade": {"id": best["id"], "pnl": best["pnl"]},
        "total_without_best_trade": total - best["pnl"],
        "best_exit_day": {"day": best_day, "pnl": by_day[best_day]},
        "total_without_best_day": total - by_day[best_day],
        "n_exit_days": len(by_day),
    }

    by_side = {}
    for side in ("long", "short"):
        sel = [r for r in rows if r["side"] == side]
        if sel:
            by_side[side] = {"count": len(sel), "pnl": sum(r["pnl"] for r in sel),
                             "win_rate": sum(1 for r in sel if r["pnl"] > 0) / len(sel)}

    out = {"n_trades": len(rows), "horizon": horizon,
           "overlaps": {"count": len(overlaps), "pairs": overlaps},
           "max_concurrent_trades": peak, "exit_reasons": reasons,
           "concentration": concentration, "by_side": by_side}
    if "capacity" in payload:
        out["capacity"] = replay_capacity(rows, payload["capacity"])
    return out


def _cap(value, field):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer")
    return value


def replay_capacity(rows, section):
    """Admit trades in entry order under slot limits; a slot frees at the trade's exit.

    Ties in entry time are broken by trade id (string order). A slot released at
    time t is available to a trade entering at t, consistent with [entry, exit).
    """
    if not isinstance(section, dict):
        raise ValueError("capacity must be an object")
    per_key = _cap(section.get("max_per_asset_side"), "capacity.max_per_asset_side")
    total_cap = _cap(section.get("max_total"), "capacity.max_total")
    if per_key is None and total_cap is None:
        raise ValueError("capacity needs max_per_asset_side and/or max_total")

    open_trades, admitted, skipped = [], [], []
    for r in sorted(rows, key=lambda r: (r["a"], str(r["id"]))):
        open_trades = [o for o in open_trades if o["b"] > r["a"]]
        same = sum(1 for o in open_trades if (o["asset"], o["side"]) == (r["asset"], r["side"]))
        if per_key is not None and same >= per_key:
            skipped.append({"id": r["id"], "reason": "asset_side_full", "pnl": r["pnl"]})
        elif total_cap is not None and len(open_trades) >= total_cap:
            skipped.append({"id": r["id"], "reason": "total_full", "pnl": r["pnl"]})
        else:
            admitted.append(r)
            open_trades.append(r)

    return {
        "max_per_asset_side": per_key,
        "max_total": total_cap,
        "tie_rule": "entry_time, then id",
        "admitted": len(admitted),
        "skipped": skipped,
        "pnl_all_trades": sum(r["pnl"] for r in rows),
        "pnl_admitted": sum(r["pnl"] for r in admitted),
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
