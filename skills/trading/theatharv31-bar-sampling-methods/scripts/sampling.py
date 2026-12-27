#!/usr/bin/env python3
"""Choose which bars to learn from: downsampling baselines and the symmetric CUSUM filter.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

{
  "series": [{"time": <ts>, "value": 101.2}],      # or:
  "bars": [<bars from single-product-bars>], "field": "close",
  "transform": "log" | "none",                    # required: CUSUM on log prices is the usual choice

  "downsample": {"method": "linspace", "step": 10}
             | {"method": "uniform", "n": 500, "seed": 1},
  "cusum": {"threshold": 0.02}                     # fixed h, in units of the transformed value
         | {"threshold_vol_multiple": 2.0, "vol_span": 50},   # h_t = k * EWMA sd of past changes
  "cusum_grid": [0.01, 0.02, 0.04]                 # optional: event counts for other fixed h
}

Downsampling (Lopez de Prado, 2018, section 2.5.1): every step-th observation
("linspace"), or n observations drawn uniformly at random without replacement
with an explicit seed ("uniform"). Both ignore what happened in the market.

Symmetric CUSUM filter (Lopez de Prado, 2018, section 2.5.2, which cites
Lam & Yam, 1997; the CUSUM statistic goes back to Page, 1954). For the
transformed series x_t with E_{t-1}[x_t] = x_{t-1} (as in the book's snippet),
y_t - E_{t-1}[y_t] is the change x_t - x_{t-1}:
    S+_t = max(0, S+_{t-1} + x_t - x_{t-1}),   S-_t = min(0, S-_{t-1} + x_t - x_{t-1})
    event at t if S-_t < -h (then S-_t = 0), else if S+_t > h (then S+_t = 0)
Comparisons are strict, as in the book's code (its text writes >= h).
Only the side that triggered is reset. The book uses a fixed h. As an extension,
with threshold_vol_multiple, h_t is k
times the EWMA root mean square of changes up to t-1 (zero mean, as for the
filter; alpha = 2/(vol_span+1),
started from the first vol_span changes, which produce no events), so the
threshold never uses the change it is tested on.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_SEC = 1_000_000_000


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


def iso(ns: int) -> str:
    seconds, rem = divmod(ns, _SEC)
    text = datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    if rem:
        text += f".{rem:09d}".rstrip("0")
    return text + "Z"


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def _int(x, field: str, minimum: int) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or x < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return x


def load_series(payload):
    if ("series" in payload) == ("bars" in payload):
        raise ValueError("give exactly one of 'series' or 'bars'")
    transform = payload.get("transform")
    if transform not in ("log", "none"):
        raise ValueError("transform must be 'log' or 'none' (CUSUM thresholds are in its units)")
    if "series" in payload:
        rows, field, tkey = payload["series"], "value", "time"
    else:
        rows, field, tkey = payload["bars"], payload.get("field", "close"), "end"
    if not isinstance(rows, list) or len(rows) < 3:
        raise ValueError("need at least 3 observations")
    times, values = [], []
    for j, r in enumerate(rows):
        f = f"{'series' if 'series' in payload else 'bars'}[{j}]"
        if not isinstance(r, dict):
            raise ValueError(f"{f} must be an object")
        t = parse_ts(r.get(tkey), f"{f}.{tkey}")
        x = _finite(r.get(field), f"{f}.{field}")
        if times and t <= times[-1]:
            raise ValueError(f"{f}: times must be strictly increasing")
        if transform == "log":
            if x <= 0:
                raise ValueError(f"{f}.{field} must be > 0 for transform 'log'")
            x = math.log(x)
        times.append(t)
        values.append(x)
    return times, values, transform


def downsample(spec, n):
    if not isinstance(spec, dict):
        raise ValueError("downsample must be an object")
    method = spec.get("method")
    if method == "linspace":
        step = _int(spec.get("step"), "downsample.step", 1)
        idx = list(range(0, n, step))
        settings = {"method": method, "step": step}
    elif method == "uniform":
        k = _int(spec.get("n"), "downsample.n", 1)
        if k > n:
            raise ValueError(f"downsample.n must be <= the number of observations ({n})")
        if "seed" not in spec:
            raise ValueError("downsample.seed is required for uniform sampling")
        seed = _int(spec["seed"], "downsample.seed", 0)
        idx = sorted(random.Random(seed).sample(range(n), k))
        settings = {"method": method, "n": k, "seed": seed}
    else:
        raise ValueError("downsample.method must be 'linspace' or 'uniform'")
    return idx, settings


def cusum(values, h_fixed=None, k=None, span=None):
    """Return events [(index, direction)] and the number of changes eligible for events."""
    events = []
    s_pos = s_neg = 0.0
    var = None
    alpha = None if span is None else 2.0 / (span + 1.0)
    warm = []
    eligible = 0
    for i in range(1, len(values)):
        y = values[i] - values[i - 1]
        if k is not None:
            if var is None:
                warm.append(y)
                if len(warm) == span:
                    var = sum(w * w for w in warm) / span
                continue
            h = k * math.sqrt(var)
            var = (1 - alpha) * var + alpha * y * y
        else:
            h = h_fixed
        eligible += 1
        s_pos, s_neg = max(0.0, s_pos + y), min(0.0, s_neg + y)
        if s_neg < -h:
            s_neg = 0.0
            events.append((i, "down"))
        elif s_pos > h:
            s_pos = 0.0
            events.append((i, "up"))
    return events, eligible


def spacing(idx):
    gaps = [b - a for a, b in zip(idx, idx[1:])]
    if not gaps:
        return None
    s = sorted(gaps)
    mid = len(s) // 2
    med = s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
    return {"min": s[0], "median": med, "max": s[-1]}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        times, values, transform = load_series(payload)
        n = len(values)
        out = {"n_observations": n, "transform": transform}
        if "downsample" in payload:
            idx, settings = downsample(payload["downsample"], n)
            out["downsample"] = {"settings": settings, "count": len(idx),
                                 "times": [iso(times[i]) for i in idx]}
        if "cusum" in payload:
            spec = payload["cusum"]
            if not isinstance(spec, dict) or ("threshold" in spec) == ("threshold_vol_multiple" in spec):
                raise ValueError("cusum needs exactly one of 'threshold' or 'threshold_vol_multiple'")
            if "threshold" in spec:
                h = _finite(spec["threshold"], "cusum.threshold")
                if h <= 0:
                    raise ValueError("cusum.threshold must be > 0")
                events, eligible = cusum(values, h_fixed=h)
                settings = {"threshold": h}
            else:
                kk = _finite(spec["threshold_vol_multiple"], "cusum.threshold_vol_multiple")
                if kk <= 0:
                    raise ValueError("cusum.threshold_vol_multiple must be > 0")
                span = _int(spec.get("vol_span"), "cusum.vol_span", 2)
                if span >= n - 1:
                    raise ValueError("cusum.vol_span must be smaller than the number of changes")
                events, eligible = cusum(values, k=kk, span=span)
                settings = {"threshold_vol_multiple": kk, "vol_span": span}
            idx = [i for i, _ in events]
            out["cusum"] = {
                "settings": settings,
                "count": len(events),
                "up": sum(d == "up" for _, d in events),
                "down": sum(d == "down" for _, d in events),
                "changes_eligible": eligible,
                "share_of_changes": len(events) / eligible if eligible else None,
                "observations_between_events": spacing(idx),
                "events": [{"time": iso(times[i]), "index": i, "direction": d} for i, d in events],
            }
        if "cusum_grid" in payload:
            grid = payload["cusum_grid"]
            if not isinstance(grid, list) or not grid:
                raise ValueError("cusum_grid must be a non-empty list of thresholds")
            rows = []
            for j, h in enumerate(grid):
                h = _finite(h, f"cusum_grid[{j}]")
                if h <= 0:
                    raise ValueError("cusum_grid thresholds must be > 0")
                ev, _ = cusum(values, h_fixed=h)
                rows.append({"threshold": h, "count": len(ev),
                             "observations_between_events": spacing([i for i, _ in ev])})
            out["cusum_grid"] = rows
        if not any(k in out for k in ("downsample", "cusum", "cusum_grid")):
            raise ValueError("provide at least one of 'downsample', 'cusum' or 'cusum_grid'")
    except (ValueError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
