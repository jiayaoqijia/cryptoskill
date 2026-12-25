#!/usr/bin/env python3
"""Robustness of a strategy's return series: serial correlation, sub-periods,
regimes and rebalance-timing luck.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only.

{
  "periods_per_year": 365,
  "returns": [{"time": "2024-01-01T00:00:00Z", "r": 0.0012, "regime": "market_up"}],
  "max_lag": 10,                    # optional: lags for ACF, Newey-West and Lo
  "offsets": {"00h": [...], "08h": [...], "16h": [...]},   # optional
  "reported_offset": "00h"          # optional: the variant that was reported
}

"returns" are per-period strategy returns in strictly increasing time order
(timestamps ISO 8601 with an offset). "regime" is an optional label per period,
which must be fixed from information available at that time (e.g. trailing market-index
trend), not from the strategy's own results.

Serial correlation (lags k = 1..L; L = max_lag, default floor(4 (T/100)^(2/9))):
    rho_k   = sum_t (x_t - m)(x_{t-k} - m) / sum_t (x_t - m)^2
    NW var  = (g_0 + 2 sum_k (1 - k/(L+1)) g_k) / T,  g_k = sum_t (x_t-m)(x_{t-k}-m) / T
    Lo (2002) annualised Sharpe: SR_q = eta(q) * SR, eta(q) = q / sqrt(q + 2 sum_{k=1}^{q-1} (q-k) rho_k)
    with q = periods_per_year and rho_k = 0 for k > L (only estimated lags are used).

Sub-periods: calendar years (UTC) and, if given, regime labels. Per bucket:
n, annualised mean and Sharpe, iid t, and sum_r (arithmetic sum of returns).

Offsets: the same strategy run at different rebalance times (e.g. 00h, 08h,
16h UTC), each an aligned series of per-period returns. Reports the spread of
Sharpe ratios, the rank of the reported offset, and the equal-weight average
of all offsets ("tranched"), which removes the dependence on one start time.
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


def _mean(xs):
    return sum(xs) / len(xs)


def basic(xs, ppy):
    n = len(xs)
    m = _mean(xs)
    out = {"n": n, "mean_annual": m * ppy, "sum_r": sum(xs)}
    if n < 2:
        out.update({"sharpe_annual": None, "t_iid": None})
        return out
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    out["sharpe_annual"] = m / sd * math.sqrt(ppy) if sd > 0 else None
    out["t_iid"] = m / (sd / math.sqrt(n)) if sd > 0 else None
    return out


def autocov(xs, k, m):
    return sum((xs[t] - m) * (xs[t - k] - m) for t in range(k, len(xs))) / len(xs)


def serial(xs, ppy, lag):
    n, m = len(xs), _mean(xs)
    g0 = autocov(xs, 0, m)
    if g0 <= 0:
        raise ValueError("returns have zero variance")
    rho = [autocov(xs, k, m) / g0 for k in range(1, lag + 1)]
    s = g0 + 2 * sum((1 - k / (lag + 1)) * autocov(xs, k, m) for k in range(1, lag + 1))
    t_nw = m / math.sqrt(s / n) if s > 0 else None
    q = ppy
    q_int = int(round(q))
    denom = q + 2 * sum((q - k) * rho[k - 1] for k in range(1, min(lag, q_int - 1) + 1))
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    sr = m / sd
    eta = q / math.sqrt(denom) if denom > 0 else None
    return {
        "lags": lag,
        "acf": [{"lag": k, "rho": rho[k - 1]} for k in range(1, lag + 1)],
        "t_newey_west": t_nw,
        "sharpe_annual_naive": sr * math.sqrt(q),
        "sharpe_annual_lo": sr * eta if eta is not None else None,
        "lo_eta": eta,
        "note": "Newey-West uses Bartlett weights without small-sample correction. Lo's "
                "adjustment uses only the estimated lags; it is noisy when T is short.",
    }


def buckets(xs, labels, ppy):
    groups = {}
    for x, lab in zip(xs, labels):
        groups.setdefault(lab, []).append(x)
    rows = {lab: basic(vals, ppy) for lab, vals in sorted(groups.items())}
    total = sum(xs)
    best = max(rows, key=lambda lab: (rows[lab]["sum_r"], lab))
    rest = [x for x, lab in zip(xs, labels) if lab != best]
    summary = {
        "buckets_positive": sum(1 for r in rows.values() if r["sum_r"] > 0),
        "buckets_total": len(rows),
        "best_bucket": best,
        "best_bucket_share_of_sum": rows[best]["sum_r"] / total if total > 0 else None,
        "without_best_bucket": basic(rest, ppy) if rest else None,
    }
    return {"buckets": rows, "summary": summary}


def offsets_section(raw, reported, ppy):
    if not isinstance(raw, dict) or len(raw) < 2:
        raise ValueError("offsets must be an object with at least 2 named series")
    series = {}
    for name, xs in raw.items():
        if not isinstance(xs, list) or len(xs) < 2:
            raise ValueError(f"offsets[{name!r}] must be a list of at least 2 returns")
        series[name] = [_finite(x, f"offsets[{name!r}][]") for x in xs]
    lengths = {len(v) for v in series.values()}
    if len(lengths) != 1:
        raise ValueError("offsets: every series must have the same length (aligned periods)")
    stats = {name: basic(xs, ppy) for name, xs in sorted(series.items())}
    srs = {name: s["sharpe_annual"] for name, s in stats.items()}
    if any(v is None for v in srs.values()):
        raise ValueError("offsets: a series has zero variance")
    ordered = sorted(srs.values())
    k = len(ordered)
    median = ordered[k // 2] if k % 2 else (ordered[k // 2 - 1] + ordered[k // 2]) / 2
    n = lengths.pop()
    tranche = [sum(series[name][t] for name in series) / len(series) for t in range(n)]
    out = {
        "by_offset": stats,
        "sharpe_min": ordered[0], "sharpe_median": median, "sharpe_max": ordered[-1],
        "sharpe_spread": ordered[-1] - ordered[0],
        "tranched": basic(tranche, ppy),
    }
    if reported is not None:
        if reported not in srs:
            raise ValueError(f"reported_offset {reported!r} is not one of the offsets")
        rank = 1 + sum(1 for v in srs.values() if v > srs[reported])
        out["reported"] = {"offset": reported, "sharpe_annual": srs[reported],
                           "rank_from_best": rank, "of": k}
    return out


def run(payload: dict) -> dict:
    ppy = _finite(payload.get("periods_per_year"), "periods_per_year")
    if ppy <= 0:
        raise ValueError("periods_per_year must be > 0")
    raw = payload.get("returns")
    out = {"settings": {"periods_per_year": ppy}}
    if raw is not None:
        if not isinstance(raw, list) or len(raw) < 10:
            raise ValueError("returns must be a list of at least 10 periods")
        xs, years, regimes, last = [], [], [], None
        for i, row in enumerate(raw):
            if not isinstance(row, dict):
                raise ValueError(f"returns[{i}] must be an object")
            t = parse_ts(row.get("time"), f"returns[{i}].time")
            if last is not None and t <= last:
                raise ValueError(f"returns[{i}].time must be later than the previous period")
            last = t
            xs.append(_finite(row.get("r"), f"returns[{i}].r"))
            years.append(str(datetime.fromtimestamp(t // 1_000_000_000, tz=timezone.utc).year))
            regimes.append(row.get("regime"))
        n = len(xs)
        lag = payload.get("max_lag", int(4 * (n / 100) ** (2 / 9)))
        if isinstance(lag, bool) or not isinstance(lag, int) or not 1 <= lag < n // 2:
            raise ValueError("max_lag must be an integer from 1 to T/2")
        out["settings"]["max_lag"] = lag
        out["overall"] = basic(xs, ppy)
        out["serial_correlation"] = serial(xs, ppy, lag)
        out["by_year"] = buckets(xs, years, ppy)
        labelled = [r for r in regimes if r is not None]
        if labelled:
            if len(labelled) != n or not all(isinstance(r, str) and r for r in labelled):
                raise ValueError("regime must be a non-empty string on every period, or absent")
            out["by_regime"] = buckets(xs, regimes, ppy)
    if "offsets" in payload:
        out["offsets"] = offsets_section(payload["offsets"], payload.get("reported_offset"), ppy)
    if len(out) == 1:
        raise ValueError("provide 'returns' and/or 'offsets'")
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
