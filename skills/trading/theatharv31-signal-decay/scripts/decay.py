#!/usr/bin/env python3
"""Information coefficient of a cross-sectional signal by execution delay, and its half-life.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only.

{
  "max_delay": 5,                        # delays d = 0..max_delay periods
  "min_assets": 5,                       # skip cross-sections with fewer assets
  "nw_lag": 5,                           # optional: Newey-West lag for the IC t-stat
  "periods": [
    {"time": "2025-01-01T00:00:00Z",
     "signal":  {"AAA": 1.2, "BBB": -0.3, ...},     # known at "time"
     "returns": {"AAA": 0.004, "BBB": -0.011, ...}} # return over the period STARTING at "time"
  ]
}

Periods must be consecutive and in time order. For delay d the IC of period t is
the Spearman rank correlation, across assets, between signal_t and the return of
period t + d (average ranks for ties). d = 0 means trading at the signal time;
d = 1 means trading one period later.

Per delay: number of cross-sections, mean IC, sd, ICIR = mean / sd, iid t and
Newey-West t (Bartlett weights) of the mean IC, and retained = IC(d) / IC(0).
Half-life: an OLS fit of ln(mean IC) on d over the leading run of delays with a
positive mean IC (at least 2 points); half-life = ln 2 / (-slope) when the
slope is negative. It assumes exponential decay, so read it with the table.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def _check_time(value, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO 8601 string with an offset")
    text = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field}: not ISO 8601: {value!r}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{field}: timestamp {value!r} has no UTC offset")
    return dt


def ranks(xs):
    """Average ranks (1-based) with ties sharing the mean rank."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    saa = sum((x - ma) ** 2 for x in ra)
    sbb = sum((y - mb) ** 2 for y in rb)
    if saa == 0 or sbb == 0:
        return None
    return sab / math.sqrt(saa * sbb)


def nw_t(xs, lag):
    n = len(xs)
    m = sum(xs) / n
    def g(k):
        return sum((xs[t] - m) * (xs[t - k] - m) for t in range(k, n)) / n
    s = g(0) + 2 * sum((1 - k / (lag + 1)) * g(k) for k in range(1, lag + 1))
    return m / math.sqrt(s / n) if s > 0 else None


def run(payload: dict) -> dict:
    raw = payload.get("periods")
    if not isinstance(raw, list) or len(raw) < 10:
        raise ValueError("periods must be a list of at least 10 periods")
    max_delay = payload.get("max_delay", 5)
    if isinstance(max_delay, bool) or not isinstance(max_delay, int) or not 0 <= max_delay < len(raw) // 2:
        raise ValueError("max_delay must be an integer from 0 to (periods/2 - 1)")
    min_assets = payload.get("min_assets", 5)
    if isinstance(min_assets, bool) or not isinstance(min_assets, int) or min_assets < 3:
        raise ValueError("min_assets must be an integer >= 3")

    periods, last = [], None
    for i, p in enumerate(raw):
        if not isinstance(p, dict):
            raise ValueError(f"periods[{i}] must be an object")
        t = _check_time(p.get("time"), f"periods[{i}].time")
        if last is not None and t <= last:
            raise ValueError(f"periods[{i}].time must be later than the previous period")
        last = t
        sig, ret = p.get("signal"), p.get("returns")
        if not isinstance(sig, dict) or not isinstance(ret, dict):
            raise ValueError(f"periods[{i}] needs 'signal' and 'returns' objects")
        periods.append(({a: _finite(v, f"periods[{i}].signal[{a!r}]") for a, v in sig.items()},
                        {a: _finite(v, f"periods[{i}].returns[{a!r}]") for a, v in ret.items()}))

    rows, ic_means = [], []
    lag_default = None
    for d in range(max_delay + 1):
        ics = []
        for t in range(len(periods) - d):
            sig, ret = periods[t][0], periods[t + d][1]
            common = sorted(a for a in sig if a in ret)
            if len(common) < min_assets:
                continue
            ic = spearman([sig[a] for a in common], [ret[a] for a in common])
            if ic is not None:
                ics.append(ic)
        n = len(ics)
        if n < 3:
            rows.append({"delay": d, "n": n, "mean_ic": None})
            ic_means.append(None)
            continue
        if lag_default is None:
            lag_default = payload.get("nw_lag", int(4 * (n / 100) ** (2 / 9)))
            if isinstance(lag_default, bool) or not isinstance(lag_default, int) \
                    or not 0 <= lag_default < n // 2:
                raise ValueError("nw_lag must be an integer from 0 to n/2")
        m = sum(ics) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in ics) / (n - 1))
        rows.append({"delay": d, "n": n, "mean_ic": m, "sd_ic": sd,
                     "icir": m / sd if sd > 0 else None,
                     "t_iid": m / (sd / math.sqrt(n)) if sd > 0 else None,
                     "t_nw": nw_t(ics, lag_default),
                     "share_positive": sum(1 for x in ics if x > 0) / n})
        ic_means.append(m)

    base = ic_means[0]
    for r in rows:
        r["retained_vs_delay0"] = (r["mean_ic"] / base
                                   if r["mean_ic"] is not None and base and base > 0 else None)

    pts = []
    for d, m in enumerate(ic_means):
        if m is None or m <= 0:
            break
        pts.append((d, math.log(m)))
    half_life, slope = None, None
    if len(pts) >= 2:
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        slope = (sum((x - mx) * (y - my) for x, y in pts)
                 / sum((x - mx) ** 2 for x, _ in pts))
        if slope < 0:
            half_life = math.log(2) / -slope
    return {
        "settings": {"max_delay": max_delay, "min_assets": min_assets, "nw_lag": lag_default,
                     "n_periods": len(periods)},
        "by_delay": rows,
        "half_life_periods": half_life,
        "log_ic_slope": slope,
        "points_in_fit": len(pts),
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
