#!/usr/bin/env python3
"""Label events for supervised learning: fixed-horizon, dynamic thresholds,
triple barrier, side-and-size and meta-labels, trend scanning, rare-label drop.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

{
  "series": [{"time": <ts>, "value": 101.2}],          # or:
  "bars": [<bars from single-product-bars>], "field": "close",   # time = bar "end"

  "events": [{"time": <ts>,                 # must be one of the price times
              "side": 1 | -1 | 0,           # optional: primary model's side (0 = no bet)
              "target": 0.012,              # optional: this event's return target
              "meta_probability": 0.63,     # optional: out-of-sample P(meta-label = 1)
              "group": "analyst_a"}],       # optional: source of the call
                                            # other keys (e.g. from bar-sampling-methods) are ignored
  "entry": "event_bar" | "next_bar",        # required: the bar whose price opens the label

  "volatility": {"return_lookback": {"bars": 10} | {"seconds": 86400},
                 "span": 100, "min_returns": 100},   # targets for every event (section 3.3)

  "fixed_horizon": {"horizon_bars": 10, "threshold": 0.01}                    # constant tau
                 | {"horizon_bars": 10, "threshold_target_multiple": 1.0},   # tau_i = k * target_i
  "triple_barrier": {"mode": "learn_side" | "meta",
                     "profit_taking": 1.0, "stop_loss": 1.0,     # multiples of target, 0 = off
                     "vertical": {"bars": 20} | {"seconds": 86400} | null,
                     "min_target": 0.0, "vertical_label": "sign" | "zero",
                     "meta_thresholds": [0.5, 0.6], "calibration_bins": 5,
                     "meta_min_return": 0.0},     # meta only: a win must beat this (e.g. costs)
  "trend_scanning": {"horizons": [5, 30], "on": "price" | "log_price", "min_abs_t": 0.0},
  # each method may add  "drop_rare_labels": {"min_share": 0.05}
  # each method may also be a list of settings, to compare them on the same events
  "include_labels": true
}

Sources: Lopez de Prado (2018), Advances in Financial Machine Learning (AFML),
ch. 3; trend scanning as reproduced from Lopez de Prado (2020), Machine Learning
for Asset Managers, ch. 5; bet size from AFML section 10.3.

Returns are simple returns p_t1 / p_t0 - 1, as in the book.

Volatility target (AFML Snippet 3.1, generalised). Return at bar i over the
lookback: with {"bars": k}, p_i / p_{i-k} - 1; with {"seconds": s}, p_i / p_j - 1
where j is the last bar strictly before time_i - s (the book's searchsorted rule
with s = 1 day). The target is the EWMA standard deviation of these returns up to
and including bar i, alpha = 2 / (span + 1), with pandas' default weights
(adjust=True) and bias correction, i.e. Series.ewm(span).std(). The book uses it
from the second return on; here a bar has no target until min_returns returns
(default: span) are available; min_returns = 2 reproduces getDailyVol exactly.

Fixed horizon (AFML 3.2): r = p_{t0+h} / p_{t0} - 1; label 1 if r > tau,
-1 if r < -tau, else 0.

Triple barrier (AFML 3.4, Snippets 3.2-3.7): path returns (p_t / p_t0 - 1) * side
for t after t0 up to the vertical barrier; stop-loss touched when the return is
< -stop_loss * target, profit-taking when > profit_taking * target (strict, as the
book's code). The first touch ends the label. The vertical barrier is h bars after
t0, or the first bar at or after time_t0 + s (Snippet 3.4). In mode "learn_side"
the side is +1, the barriers must be symmetric (book section 3.5), and the label is
the sign of the return at the touch (or 0 for a vertical touch with vertical_label
"zero", the alternative the book mentions). In mode "meta" (Snippets 3.6-3.7),
barriers may be asymmetric and the label is 1 if the side-adjusted return is >
meta_min_return (default 0, as the book; set it to the round-trip cost to count
only bets that paid their costs - an extension),
else 0. Events with target <= min_target are dropped (the book's minRet).
Deviation: the book keeps events whose vertical barrier lies after the data when
a horizontal barrier was touched; that keeps only the resolved ones near the end,
so here every such event is dropped and counted.

Trend scanning (MLAM ch. 5, as reproduced): for each horizon L in [min, max],
OLS of the price (or log price) on 0..L-1 over the L prices starting at t0; the
label is the sign of the slope t-value with the largest |t| (first on ties).
Non-finite t-values (a perfect fit) count as 0, as in the reproduced code. The
label's end is the last bar of the longest window, because all windows were looked
at to choose it. min_abs_t > 0 gives a 0 label below it (an option, not the book).

Meta-model evaluation (AFML 3.6-3.7, 10.3): precision, recall and F1 of the
meta-labels for "bet if p >= threshold"; Brier score and a calibration table;
bet size m = 2 * Phi(z) - 1 with z = (p - 1/2) / sqrt(p (1 - p)) when p > 1/2,
else 0 (predicted label 0 means no bet), as Snippet 10.1 with two classes.
Hit rates by group carry a Wilson (1927) 95% interval.

Concurrency (AFML 4.3-4.4): label i counts on every bar from t0 to t1 inclusive
(the book's Snippet 4.1); its average uniqueness is the mean of 1 / c_t over them.

Drop rare labels (AFML 3.9, Snippet 3.8): while at least 3 classes remain and the
smallest class share is <= min_share, drop that class (ties: the lowest label).

Entry: the book starts a label at the bar after the event (section 3.2: "the bar
immediately after X_i takes place"), i.e. "next_bar"; "event_bar" assumes a fill at
the event bar's own price. Horizons and vertical barriers count from the entry bar.
Each method also returns "warnings": checks to act on before using the labels.
"""

from __future__ import annotations

import bisect
import json
import math
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_SEC = 1_000_000_000
_Z95 = 1.959963984540054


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


def _nonneg(x, field: str) -> float:
    v = _finite(x, field)
    if v < 0:
        raise ValueError(f"{field} must be >= 0")
    return v


def _check_keys(spec, allowed, field):
    if not isinstance(spec, dict):
        raise ValueError(f"{field} must be an object")
    extra = set(spec) - set(allowed)
    if extra:
        raise ValueError(f"{field}: unknown keys {sorted(extra)}")


# ---------------------------------------------------------------- inputs

def load_prices(payload):
    if ("series" in payload) == ("bars" in payload):
        raise ValueError("give exactly one of 'series' or 'bars'")
    if "series" in payload:
        rows, field, tkey, name = payload["series"], "value", "time", "series"
    else:
        rows, field, tkey, name = payload["bars"], payload.get("field", "close"), "end", "bars"
    if not isinstance(rows, list) or len(rows) < 3:
        raise ValueError("need at least 3 prices")
    times, values = [], []
    for j, r in enumerate(rows):
        f = f"{name}[{j}]"
        if not isinstance(r, dict):
            raise ValueError(f"{f} must be an object")
        t = parse_ts(r.get(tkey), f"{f}.{tkey}")
        x = _finite(r.get(field), f"{f}.{field}")
        if x <= 0:
            raise ValueError(f"{f}.{field} must be > 0 (labels use returns)")
        if times and t <= times[-1]:
            raise ValueError(f"{f}: times must be strictly increasing")
        times.append(t)
        values.append(x)
    return times, values


def load_events(payload, times):
    rows = payload.get("events")
    if not isinstance(rows, list) or not rows:
        raise ValueError("events must be a non-empty list")
    pos = {t: i for i, t in enumerate(times)}
    events, seen = [], set()
    for j, r in enumerate(rows):
        f = f"events[{j}]"
        if not isinstance(r, dict):
            raise ValueError(f"{f} must be an object")
        t = parse_ts(r.get("time"), f"{f}.time")
        if t not in pos:
            raise ValueError(f"{f}.time {iso(t)} is not one of the price times; "
                             "events must sit on a bar (use the bar where the decision is made)")
        if t in seen:
            raise ValueError(f"{f}.time {iso(t)} is a duplicate event")
        seen.add(t)
        e = {"time": t, "index": pos[t]}
        if "side" in r:
            s = r["side"]
            if isinstance(s, bool) or s not in (-1, 0, 1):
                raise ValueError(f"{f}.side must be -1, 0 or 1")
            e["side"] = int(s)
        if "target" in r:
            v = _finite(r["target"], f"{f}.target")
            if v <= 0:
                raise ValueError(f"{f}.target must be > 0")
            e["target"] = v
        if "meta_probability" in r:
            p = _finite(r["meta_probability"], f"{f}.meta_probability")
            if not 0 <= p <= 1:
                raise ValueError(f"{f}.meta_probability must be in [0, 1]")
            e["p"] = p
        if "group" in r:
            if not isinstance(r["group"], str) or not r["group"]:
                raise ValueError(f"{f}.group must be a non-empty string")
            e["group"] = r["group"]
        events.append(e)
    events.sort(key=lambda e: e["time"])
    has_side = sum("side" in e for e in events)
    if 0 < has_side < len(events):
        raise ValueError("give 'side' for every event or for none")
    has_t = sum("target" in e for e in events)
    if 0 < has_t < len(events):
        raise ValueError("give 'target' for every event or for none")
    return events, has_side > 0, has_t > 0


# ---------------------------------------------------------------- volatility

def lookback_returns(times, values, spec):
    _check_keys(spec, ("bars", "seconds"), "volatility.return_lookback")
    if len(spec) != 1:
        raise ValueError("volatility.return_lookback needs exactly one of 'bars' or 'seconds'")
    out = [None] * len(values)
    if "bars" in spec:
        k = _int(spec["bars"], "volatility.return_lookback.bars", 1)
        for i in range(k, len(values)):
            out[i] = values[i] / values[i - k] - 1.0
        return out, {"bars": k}
    s = _finite(spec["seconds"], "volatility.return_lookback.seconds")
    if s <= 0:
        raise ValueError("volatility.return_lookback.seconds must be > 0")
    span_ns = round(s * _SEC)
    for i in range(len(values)):
        j = bisect.bisect_left(times, times[i] - span_ns)
        if j > 0:
            out[i] = values[i] / values[j - 1] - 1.0
    return out, {"seconds": s}


def ewm_std(returns, span, min_returns):
    """pandas Series.ewm(span=span).std() (adjust=True, bias=False) over the
    non-missing returns, in order; None until min_returns returns are seen."""
    a = 2.0 / (span + 1.0)
    sw = sw2 = sx = sxx = 0.0
    n = 0
    out = [None] * len(returns)
    for i, r in enumerate(returns):
        if r is None:
            continue
        sw, sw2, sx, sxx = (1 - a) * sw + 1.0, (1 - a) ** 2 * sw2 + 1.0, (1 - a) * sx + r, (1 - a) * sxx + r * r
        n += 1
        if n < max(2, min_returns):
            continue
        mean = sx / sw
        var = max(0.0, sxx / sw - mean * mean) * (sw * sw) / (sw * sw - sw2)
        out[i] = math.sqrt(var)
    return out


def assign_targets(payload, events, times, values, has_target):
    spec = payload.get("volatility")
    if spec is None:
        return None
    if has_target:
        raise ValueError("give targets either per event or by 'volatility', not both")
    _check_keys(spec, ("return_lookback", "span", "min_returns"), "volatility")
    span = _int(spec.get("span"), "volatility.span", 2)
    min_r = _int(spec.get("min_returns", span), "volatility.min_returns", 2)
    rets, lb = lookback_returns(times, values, spec.get("return_lookback") or {})
    vol = ewm_std(rets, span, min_r)
    for e in events:
        v = vol[e["index"]]
        if v is not None and v > 0:
            e["target"] = v
    got = [e["target"] for e in events if "target" in e]
    return {"return_lookback": lb, "span": span, "min_returns": min_r,
            "events_with_target": len(got), "events_without_target": len(events) - len(got),
            "target": _summary(got)}


# ---------------------------------------------------------------- helpers

def _median(s):
    s = sorted(s)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def _summary(xs):
    if not xs:
        return None
    return {"min": min(xs), "median": _median(xs), "max": max(xs), "mean": sum(xs) / len(xs)}


def _sign(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


def wilson(k, n):
    if n == 0:
        return None
    p, z2 = k / n, _Z95 * _Z95
    c = (p + z2 / (2 * n)) / (1 + z2 / n)
    h = _Z95 / (1 + z2 / n) * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return [max(0.0, c - h), min(1.0, c + h)]


def concurrency(spans, n_bars):
    """spans: list of (t0_index, t1_index). AFML 4.3-4.4."""
    if not spans:
        return None
    diff = [0] * (n_bars + 1)
    for a, b in spans:
        diff[a] += 1
        diff[b + 1] -= 1
    c, run = [0] * n_bars, 0
    for i in range(n_bars):
        run += diff[i]
        c[i] = run
    u = [sum(1.0 / c[j] for j in range(a, b + 1)) / (b - a + 1) for a, b in spans]
    covered = [x for x in c if x > 0]
    return {"mean_uniqueness": sum(u) / len(u), "max_concurrent": max(covered),
            "mean_concurrent_on_covered_bars": sum(covered) / len(covered),
            "_uniqueness": u}


def drop_rare(labels, spec, field):
    """AFML Snippet 3.8. labels: list of dicts with 'label'. Returns (kept, dropped)."""
    _check_keys(spec, ("min_share",), field)
    ms = _finite(spec.get("min_share"), f"{field}.min_share")
    if not 0 < ms < 1:
        raise ValueError(f"{field}.min_share must be in (0, 1)")
    kept, dropped = list(labels), []
    while kept:
        counts = {}
        for r in kept:
            counts[r["label"]] = counts.get(r["label"], 0) + 1
        if len(counts) < 3:
            break
        lab, cnt = min(sorted(counts.items()), key=lambda kv: kv[1])
        if cnt / len(kept) > ms:
            break
        dropped.append({"label": lab, "count": cnt, "share": cnt / len(kept)})
        kept = [r for r in kept if r["label"] != lab]
    return kept, {"min_share": ms, "dropped_classes": dropped}


def label_summary(rows, n_bars, extra_counts=None):
    counts = {}
    for r in rows:
        counts.setdefault(r["label"], []).append(r)
    total = len(rows)
    by = {}
    for lab in sorted(counts):
        rs = counts[lab]
        by[str(lab)] = {"count": len(rs), "share": len(rs) / total,
                        "mean_return": sum(r["return"] for r in rs) / len(rs)}
    held = [r["_b"] - r["_a"] for r in rows]
    conc = concurrency([(r["_a"], r["_b"]) for r in rows], n_bars)
    if conc:
        for r, u in zip(rows, conc.pop("_uniqueness")):
            r["uniqueness"] = u
    out = {"labelled": total, "by_label": by,
           "bars_held": _summary(held), "concurrency": conc}
    if extra_counts:
        out.update(extra_counts)
    return out


def _public(rows, times, keep):
    out = []
    for r in rows:
        d = {k: v for k, v in r.items() if not k.startswith("_")}
        d["label_start"], d["label_end"] = iso(times[r["_a"]]), iso(times[r["_b"]])
        out.append({k: d[k] for k in keep if k in d})
    return out


# ---------------------------------------------------------------- methods

def _require_targets(events, field):
    if not any("target" in e for e in events):
        raise ValueError(f"{field} needs barrier units: give 'volatility' or a 'target' on every event "
                         "(if 'volatility' is given, no event got past its warm-up: lower "
                         "volatility.min_returns or start the events later)")


def _entry_index(e, entry, n):
    i = e["index"] + (1 if entry == "next_bar" else 0)
    return i if i < n else None


def fixed_horizon(spec, events, entry, times, values):
    _check_keys(spec, ("horizon_bars", "threshold", "threshold_target_multiple", "drop_rare_labels"),
                "fixed_horizon")
    h = _int(spec.get("horizon_bars"), "fixed_horizon.horizon_bars", 1)
    if ("threshold" in spec) == ("threshold_target_multiple" in spec):
        raise ValueError("fixed_horizon needs exactly one of 'threshold' or 'threshold_target_multiple'")
    n = len(values)
    if "threshold" in spec:
        tau, k = _nonneg(spec["threshold"], "fixed_horizon.threshold"), None
        settings = {"horizon_bars": h, "threshold": tau}
    else:
        tau, k = None, _nonneg(spec["threshold_target_multiple"], "fixed_horizon.threshold_target_multiple")
        settings = {"horizon_bars": h, "threshold_target_multiple": k}
    if k is not None:
        _require_targets(events, "fixed_horizon.threshold_target_multiple")
    rows, no_target, beyond = [], 0, 0
    for e in events:
        if k is not None and "target" not in e:
            no_target += 1
            continue
        a = _entry_index(e, entry, n)
        if a is None or a + h >= n:
            beyond += 1
            continue
        thr = tau if k is None else k * e["target"]
        r = values[a + h] / values[a] - 1.0
        lab = 1 if r > thr else (-1 if r < -thr else 0)
        row = {"event_time": iso(e["time"]), "label": lab, "return": r, "threshold": thr,
               "_a": a, "_b": a + h}
        rows.append(row)
    return finish_method(spec, "fixed_horizon", settings, rows, times,
                         {"dropped_no_target": no_target, "dropped_beyond_data": beyond},
                         ("event_time", "label_start", "label_end", "label", "return",
                          "threshold", "uniqueness"))


_BOOK_CONFIG = {
    (1, 1, 1): "standard setup (book: one of the three useful configurations)",
    (0, 1, 1): "exit after the vertical barrier unless stopped out (book: useful)",
    (1, 1, 0): "take profit unless stopped out; no time limit (book: useful, somewhat unrealistic)",
    (0, 0, 1): "equivalent to the fixed-time horizon method (book: less realistic)",
    (1, 0, 1): "hold until profit or the time limit, ignoring losses (book: less realistic)",
    (1, 0, 0): "hold until profit with no stop and no time limit (book: less realistic)",
}


def triple_barrier(spec, events, entry, events_have_sides, times, values):
    _check_keys(spec, ("mode", "profit_taking", "stop_loss", "vertical", "min_target", "vertical_label",
                       "meta_thresholds", "calibration_bins", "meta_min_return", "drop_rare_labels"),
                "triple_barrier")
    mode = spec.get("mode")
    if mode not in ("learn_side", "meta"):
        raise ValueError("triple_barrier.mode must be 'learn_side' (labels -1/0/1, sides ignored) or "
                         "'meta' (labels 1/0 for the primary model's sides)")
    has_side = mode == "meta"
    if has_side and not events_have_sides:
        raise ValueError("triple_barrier.mode 'meta' needs a 'side' on every event (the primary model's bet)")
    pt = _nonneg(spec.get("profit_taking"), "triple_barrier.profit_taking")
    sl = _nonneg(spec.get("stop_loss"), "triple_barrier.stop_loss")
    if "vertical" not in spec:
        raise ValueError("triple_barrier.vertical is required: {'bars': h}, {'seconds': s} or null")
    vert = spec["vertical"]
    if vert is not None:
        _check_keys(vert, ("bars", "seconds"), "triple_barrier.vertical")
        if len(vert) != 1:
            raise ValueError("triple_barrier.vertical needs exactly one of 'bars' or 'seconds'")
        if "bars" in vert:
            vb = _int(vert["bars"], "triple_barrier.vertical.bars", 1)
            vsec = None
        else:
            vb, vsec = None, _finite(vert["seconds"], "triple_barrier.vertical.seconds")
            if vsec <= 0:
                raise ValueError("triple_barrier.vertical.seconds must be > 0")
    config = (int(pt > 0), int(sl > 0), int(vert is not None))
    if config == (0, 0, 0):
        raise ValueError("no barrier is active, so no label can be generated (book: illogical)")
    if config == (0, 1, 0):
        raise ValueError("only a stop-loss and no time limit labels nothing but losses (book: 'aimless')")
    if not has_side and pt != sl:
        raise ValueError("mode 'learn_side' needs symmetric horizontal barriers "
                         "(profit_taking == stop_loss): without a side, profit-taking and "
                         "stop-loss cannot be told apart (AFML section 3.5). Use mode 'meta' with sides.")
    vlabel = spec.get("vertical_label", "sign")
    if vlabel not in ("sign", "zero"):
        raise ValueError("triple_barrier.vertical_label must be 'sign' or 'zero'")
    if has_side and "vertical_label" in spec:
        raise ValueError("vertical_label applies to side-learning labels; meta-labels are 1 if the bet made money")
    min_t = _nonneg(spec.get("min_target", 0.0), "triple_barrier.min_target")
    if not has_side and "meta_min_return" in spec:
        raise ValueError("meta_min_return applies to mode 'meta' only")
    min_win = _nonneg(spec.get("meta_min_return", 0.0), "triple_barrier.meta_min_return")
    _require_targets(events, "triple_barrier")
    n = len(values)
    rows = []
    counts = {"dropped_no_target": 0, "dropped_below_min_target": 0,
              "dropped_beyond_data": 0, "dropped_unresolved": 0, "primary_no_bet": 0}
    for e in events:
        side = e["side"] if has_side else 1
        if side == 0:
            counts["primary_no_bet"] += 1
            continue
        if "target" not in e:
            counts["dropped_no_target"] += 1
            continue
        trgt = e["target"]
        if trgt <= min_t:
            counts["dropped_below_min_target"] += 1
            continue
        a = _entry_index(e, entry, n)
        if a is None:
            counts["dropped_beyond_data"] += 1
            continue
        if vert is None:
            v = None
        elif vb is not None:
            v = a + vb
        else:
            v = bisect.bisect_left(times, times[a] + round(vsec * _SEC))
        if v is not None and v >= n:
            counts["dropped_beyond_data"] += 1
            continue
        last = n - 1 if v is None else v
        hit, b = None, None
        for j in range(a + 1, last + 1):
            r = (values[j] / values[a] - 1.0) * side
            if sl > 0 and r < -sl * trgt:
                hit, b = "stop_loss", j
                break
            if pt > 0 and r > pt * trgt:
                hit, b = "profit_taking", j
                break
        if hit is None:
            if v is None:
                counts["dropped_unresolved"] += 1
                continue
            hit, b = "vertical", v
        ret = values[b] / values[a] - 1.0
        if has_side:
            lab = 1 if ret * side > min_win else 0
        elif hit == "vertical" and vlabel == "zero":
            lab = 0
        else:
            lab = _sign(ret)
        row = {"event_time": iso(e["time"]), "label": lab, "barrier": hit, "target": trgt,
               "return": ret * side, "_a": a, "_b": b}
        if has_side:
            row["side"] = side
            row["_p"] = e.get("p")
            row["_g"] = e.get("group")
        rows.append(row)
    if not has_side:
        counts.pop("primary_no_bet")
    settings = {"profit_taking": pt, "stop_loss": sl, "vertical": vert, "min_target": min_t,
                "mode": mode,
                **({"meta_min_return": min_win} if has_side else {}),
                "configuration": list(config),
                "book_assessment": _BOOK_CONFIG[config]}
    if not has_side:
        settings["vertical_label"] = vlabel
    barrier_counts = {}
    for r in rows:
        barrier_counts[r["barrier"]] = barrier_counts.get(r["barrier"], 0) + 1
    counts["by_barrier"] = barrier_counts
    out = finish_method(spec, "triple_barrier", settings, rows, times, counts,
                        ("event_time", "label_start", "label_end", "side", "label", "barrier",
                         "target", "return", "uniqueness", "meta_probability", "bet_size"),
                        pre_public=lambda kept: meta_evaluation(spec, kept) if has_side else None)
    return out


def trend_scanning(spec, events, entry, times, values):
    _check_keys(spec, ("horizons", "on", "min_abs_t", "drop_rare_labels"), "trend_scanning")
    hz = spec.get("horizons")
    if not isinstance(hz, list) or len(hz) != 2:
        raise ValueError("trend_scanning.horizons must be [min, max] (inclusive, in bars)")
    lo = _int(hz[0], "trend_scanning.horizons[0]", 3)
    hi = _int(hz[1], "trend_scanning.horizons[1]", lo)
    on = spec.get("on")
    if on not in ("price", "log_price"):
        raise ValueError("trend_scanning.on must be 'price' or 'log_price'")
    min_t = _nonneg(spec.get("min_abs_t", 0.0), "trend_scanning.min_abs_t")
    y_all = values if on == "price" else [math.log(v) for v in values]
    n = len(values)
    rows, beyond, nonfinite = [], 0, 0
    for e in events:
        a = _entry_index(e, entry, n)
        if a is None or a + hi - 1 >= n:
            beyond += 1
            continue
        best_t, best_l = None, None
        for L in range(lo, hi + 1):
            ys = y_all[a:a + L]
            xm = (L - 1) / 2.0
            ym = sum(ys) / L
            sxx = sum((x - xm) ** 2 for x in range(L))
            sxy = sum((x - xm) * (y - ym) for x, y in enumerate(ys))
            b = sxy / sxx
            sse = sum((y - ym - b * (x - xm)) ** 2 for x, y in enumerate(ys))
            s2 = sse / (L - 2)
            if s2 > 0:
                t = b / math.sqrt(s2 / sxx)
            else:
                t = 0.0
                nonfinite += 1 if b != 0 else 0
            if best_t is None or abs(t) > abs(best_t):
                best_t, best_l = t, L
        lab = 0 if abs(best_t) < min_t else _sign(best_t)
        ret = values[a + best_l - 1] / values[a] - 1.0
        rows.append({"event_time": iso(e["time"]), "label": lab, "t_value": best_t,
                     "horizon": best_l, "return": ret,
                     "trend_end": iso(times[a + best_l - 1]), "_a": a, "_b": a + hi - 1})
    settings = {"horizons": [lo, hi], "on": on, "min_abs_t": min_t}
    out = finish_method(spec, "trend_scanning", settings, rows, times,
                        {"dropped_beyond_data": beyond, "non_finite_t_values_set_to_0": nonfinite},
                        ("event_time", "label_start", "label_end", "label", "t_value", "horizon",
                         "trend_end", "return", "uniqueness"))
    if rows:
        out["abs_t_value"] = _summary([abs(r["t_value"]) for r in rows])
    return out


def finish_method(spec, name, settings, rows, times, counts, keep, pre_public=None):
    out = {"settings": settings}
    if "drop_rare_labels" in spec:
        rows, out["drop_rare_labels"] = drop_rare(rows, spec["drop_rare_labels"], f"{name}.drop_rare_labels")
    out.update(label_summary(rows, len(times), counts))
    if pre_public is not None:
        ev = pre_public(rows)
        if ev:
            out.update(ev)
    out["_rows"] = _public(rows, times, keep)
    return out


# ---------------------------------------------------------------- meta-labels

def bet_size(p):
    if p <= 0.5:
        return 0.0
    if p >= 1.0:
        return 1.0
    z = (p - 0.5) / math.sqrt(p * (1 - p))
    return 2 * (0.5 * (1 + math.erf(z / math.sqrt(2)))) - 1


def _hit_stats(rs):
    n = len(rs)
    k = sum(r["label"] for r in rs)
    return {"bets": n, "hits": k, "precision": k / n if n else None,
            "precision_95ci": wilson(k, n),
            "mean_return": sum(r["return"] for r in rs) / n if n else None}


def meta_evaluation(spec, rows):
    out = {}
    if not rows:
        return out
    prim = _hit_stats(rows)
    p = prim["precision"]
    prim["f1_if_every_bet_taken"] = 2 * p / (1 + p) if p else 0.0
    out["primary"] = prim
    if any(r["_g"] is not None for r in rows):
        if any(r["_g"] is None for r in rows):
            raise ValueError("give 'group' for every bet or for none")
        groups = {}
        for r in rows:
            groups.setdefault(r["_g"], []).append(r)
        out["by_group"] = {g: _hit_stats(rs) for g, rs in sorted(groups.items())}
    has_p = [r["_p"] is not None for r in rows]
    if any(has_p):
        if not all(has_p):
            raise ValueError("give 'meta_probability' for every labelled bet or for none")
        thr = spec.get("meta_thresholds", [0.5])
        if not isinstance(thr, list) or not thr:
            raise ValueError("triple_barrier.meta_thresholds must be a non-empty list")
        nb = _int(spec.get("calibration_bins", 5), "triple_barrier.calibration_bins", 2)
        pos = sum(r["label"] for r in rows)
        table = []
        for j, t in enumerate(thr):
            t = _finite(t, f"triple_barrier.meta_thresholds[{j}]")
            if not 0 <= t <= 1:
                raise ValueError("meta thresholds must be in [0, 1]")
            kept = [r for r in rows if r["_p"] >= t]
            tp = sum(r["label"] for r in kept)
            prec = tp / len(kept) if kept else None
            rec = tp / pos if pos else None
            f1 = (2 * prec * rec / (prec + rec)) if prec and rec else 0.0
            table.append({"threshold": t, "bets_kept": len(kept), "precision": prec,
                          "recall": rec, "f1": f1,
                          "mean_return_kept": sum(r["return"] for r in kept) / len(kept) if kept else None,
                          "total_return_kept": sum(r["return"] for r in kept)})
        bins = []
        for b in range(nb):
            lo, hi = b / nb, (b + 1) / nb
            rs = [r for r in rows if lo <= r["_p"] < hi or (b == nb - 1 and r["_p"] == 1.0)]
            bins.append({"range": [lo, hi], "count": len(rs),
                         "mean_probability": sum(r["_p"] for r in rs) / len(rs) if rs else None,
                         "hit_rate": sum(r["label"] for r in rs) / len(rs) if rs else None})
        sizes = []
        for r in rows:
            r["meta_probability"] = r["_p"]
            r["bet_size"] = bet_size(r["_p"])
            sizes.append(r["bet_size"])
        n = len(rows)
        out["meta_model"] = {
            "bets": n, "positives": pos,
            "brier_score": sum((r["_p"] - r["label"]) ** 2 for r in rows) / n,
            "brier_score_constant_base_rate": p * (1 - p),
            "by_threshold": table,
            "calibration": bins,
            "bet_size": {"mean": sum(sizes) / n, "zero_size_bets": sum(s == 0 for s in sizes),
                         "mean_return_unsized": prim["mean_return"],
                         "mean_return_sized": sum(s * r["return"] for s, r in zip(sizes, rows)) / n,
                         "return_per_unit_size": (sum(s * r["return"] for s, r in zip(sizes, rows))
                                                  / sum(sizes)) if sum(sizes) > 0 else None},
        }
    return out


# ---------------------------------------------------------------- main

_TOP_KEYS = ("series", "bars", "field", "events", "entry", "volatility", "fixed_horizon",
             "triple_barrier", "trend_scanning", "include_labels")


def warnings(r, n_events):
    """Checks an agent should act on before using the labels (not errors)."""
    w = []
    dropped = sum(v for k, v in r.items() if k.startswith("dropped_") and isinstance(v, int))
    if n_events and dropped / n_events > 0.5:
        w.append(f"{dropped} of {n_events} events were dropped: the labelled sample is no longer "
                 "the event sample (see the dropped_* counts)")
    n = r.get("labelled", 0)
    if not n:
        w.append("no event was labelled")
        return w
    if n < 30:
        w.append(f"only {n} labels: too few to fit or evaluate a classifier")
    for b, c in r.get("by_barrier", {}).items():
        if c / n >= 0.8:
            w.append(f"{c} of {n} labels ended at the {b} barrier: the barriers may not match the "
                     "horizon (mostly vertical: too wide; mostly horizontal: too narrow)")
    for lab, s in r.get("by_label", {}).items():
        if s["share"] <= 0.05:
            w.append(f"label {lab} has share {s['share']:.3f}: consider drop_rare_labels, or class "
                     "weights if this is the class you care about")
    conc = r.get("concurrency")
    if conc and conc["mean_uniqueness"] < 0.5:
        w.append(f"mean uniqueness {conc['mean_uniqueness']:.2f}: labels overlap heavily; weight "
                 "samples by uniqueness and purge in cross-validation")
    return w


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        _check_keys(payload, _TOP_KEYS, "input")
        times, values = load_prices(payload)
        events, has_side, has_target = load_events(payload, times)
        entry = payload.get("entry")
        if entry not in ("event_bar", "next_bar"):
            raise ValueError("entry must be 'event_bar' (trade at the event bar's price) or "
                             "'next_bar' (the next bar's price); it decides where every label starts")
        include = payload.get("include_labels", True)
        if not isinstance(include, bool):
            raise ValueError("include_labels must be true or false")
        out = {"n_prices": len(values), "n_events": len(events), "entry": entry,
               "events_have_sides": has_side}
        vol = assign_targets(payload, events, times, values, has_target)
        if vol is not None:
            out["volatility"] = vol
        runners = {
            "fixed_horizon": lambda s: fixed_horizon(s, events, entry, times, values),
            "triple_barrier": lambda s: triple_barrier(s, events, entry, has_side, times, values),
            "trend_scanning": lambda s: trend_scanning(s, events, entry, times, values),
        }
        names = [k for k in runners if k in payload]
        if not names:
            raise ValueError("provide at least one of 'fixed_horizon', 'triple_barrier' or 'trend_scanning'")
        for k in names:
            spec = payload[k]
            many = isinstance(spec, list)
            if many and not spec:
                raise ValueError(f"{k} must be an object or a non-empty list of objects")
            results = []
            for s in (spec if many else [spec]):
                r = runners[k](s)
                r["warnings"] = warnings(r, len(events))
                rows = r.pop("_rows")
                if include:
                    r["labels"] = rows
                results.append(r)
            out[k] = results if many else results[0]
    except (ValueError, TypeError, AttributeError, ZeroDivisionError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
