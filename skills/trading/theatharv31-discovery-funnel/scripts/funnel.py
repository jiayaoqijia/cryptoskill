#!/usr/bin/env python3
"""Stage-by-stage attrition of a signal search, and a rule-versus-controls comparison.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Sections (at least one required):

"funnel": {
    "stages": ["eligible", "proposed", "scored", "selected", "traded"],   # in pipeline order
    "candidates": [
        {"id": "r1", "reached": "scored", "drop_reason": "score_below_threshold"},
        {"id": "r2", "reached": "traded"}                    # reached the last stage
    ],
    "track": ["r1"]                                          # optional: ids to trace
}
    "reached" is the LAST stage the candidate passed. Candidates that did not reach the
    final stage should carry a drop_reason; missing reasons are counted as "unrecorded".

"controls": {
    "baseline": "parent",
    "arms": {"rule": [0.004, -0.002, ...], "parent": [...], "single_condition": [...]}
}
    Each arm is the list of per-trade net returns that arm produced on the SAME
    opportunity set and period, with the same costs and exit. Reports n, mean, total
    and Welch's t for each arm's mean against the baseline arm.

"sharpe_difference": {"a": [...], "b": [...], "nw_lag": 5}
    Two per-period return series on the SAME dates (e.g. a rule and its parent run
    as daily books). Tests H0: SR_a = SR_b with the delta method of Ledoit and Wolf
    (2008), using a Newey-West (Bartlett) long-run covariance of
    y_t = (a_t - mu_a, b_t - mu_b, a_t^2 - g_a, b_t^2 - g_b), where g = E[x^2]:
        f(v)  = mu_a / sqrt(g_a - mu_a^2) - mu_b / sqrt(g_b - mu_b^2)
        grad  = ( g_a/s_a^3, -g_b/s_b^3, -mu_a/(2 s_a^3), mu_b/(2 s_b^3) ),  s^2 = g - mu^2
        se    = sqrt(grad' Psi grad / T),   z = f / se,  p = 2 (1 - Phi(|z|))
    Sharpe ratios here are per period and use the population standard deviation.
    Ledoit and Wolf prefer a prewhitened quadratic-spectral kernel or a studentized
    bootstrap; the Bartlett kernel used here is simpler and can be less accurate in
    small samples.
"""

from __future__ import annotations

import json
import math
import sys
from statistics import NormalDist


def _finite(x, field):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def funnel(section: dict) -> dict:
    stages = section.get("stages")
    if (not isinstance(stages, list) or len(stages) < 2
            or not all(isinstance(s, str) and s for s in stages) or len(set(stages)) != len(stages)):
        raise ValueError("funnel.stages must be a list of at least 2 unique stage names")
    index = {s: i for i, s in enumerate(stages)}
    cands = section.get("candidates")
    if not isinstance(cands, list) or not cands:
        raise ValueError("funnel.candidates must be a non-empty list")

    reached_idx, by_id = {}, {}
    for i, c in enumerate(cands):
        field = f"funnel.candidates[{i}]"
        cid = c.get("id")
        if cid is None or cid in by_id:
            raise ValueError(f"{field}: id is required and must be unique")
        stage = c.get("reached")
        if stage not in index:
            raise ValueError(f"{field}: reached must be one of {stages}")
        by_id[cid] = c
        reached_idx[cid] = index[stage]

    last = len(stages) - 1
    rows = []
    for k, stage in enumerate(stages):
        at_least = [cid for cid, r in reached_idx.items() if r >= k]
        row = {"stage": stage, "count": len(at_least)}
        if k > 0:
            prev = rows[-1]["count"]
            row["conversion_from_previous"] = len(at_least) / prev if prev else None
        if k < last:
            dropped = [cid for cid, r in reached_idx.items() if r == k]
            reasons = {}
            for cid in dropped:
                reason = by_id[cid].get("drop_reason") or "unrecorded"
                reasons[reason] = reasons.get(reason, 0) + 1
            row["dropped_after"] = len(dropped)
            row["drop_reasons"] = reasons
        rows.append(row)

    out = {"stages": rows,
           "overall_conversion": rows[-1]["count"] / rows[0]["count"] if rows[0]["count"] else None}

    track = section.get("track") or []
    if not isinstance(track, list):
        raise ValueError("funnel.track must be a list of ids")
    traced = []
    for cid in track:
        if cid not in by_id:
            traced.append({"id": cid, "status": "not in candidate list"})
            continue
        r = reached_idx[cid]
        traced.append({"id": cid, "last_stage": stages[r],
                       "status": "survived" if r == last else "dropped",
                       "dropped_before": stages[r + 1] if r < last else None,
                       "drop_reason": None if r == last else (by_id[cid].get("drop_reason") or "unrecorded")})
    if traced:
        out["traced"] = traced
    return out


def _summary(xs):
    n = len(xs)
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / (n - 1) if n > 1 else None
    return {"n": n, "mean": mean, "total": sum(xs), "var": var}


def controls(section: dict) -> dict:
    arms = section.get("arms")
    if not isinstance(arms, dict) or len(arms) < 2:
        raise ValueError("controls.arms must map at least 2 arm names to return lists")
    base = section.get("baseline")
    if base not in arms:
        raise ValueError("controls.baseline must name one of the arms")
    stats = {}
    for name, xs in arms.items():
        if not isinstance(xs, list) or not xs:
            raise ValueError(f"controls.arms[{name!r}] must be a non-empty list")
        stats[name] = _summary([_finite(x, f"controls.arms[{name!r}][]") for x in xs])

    b = stats[base]
    result = {}
    for name, s in stats.items():
        row = {"n": s["n"], "mean": s["mean"], "total": s["total"]}
        if name != base:
            row["mean_minus_baseline"] = s["mean"] - b["mean"]
            row["total_minus_baseline"] = s["total"] - b["total"]
            if s["var"] is not None and b["var"] is not None:
                se2 = s["var"] / s["n"] + b["var"] / b["n"]
                row["welch_t_vs_baseline"] = (s["mean"] - b["mean"]) / math.sqrt(se2) if se2 > 0 else None
                num = se2 ** 2
                den = (s["var"] / s["n"]) ** 2 / (s["n"] - 1) + (b["var"] / b["n"]) ** 2 / (b["n"] - 1)
                row["welch_df"] = num / den if den > 0 else None
            else:
                row["welch_t_vs_baseline"] = None
                row["welch_df"] = None
        result[name] = row
    return {"baseline": base, "arms": result,
            "note": "Welch t treats trades as independent; overlapping or same-time trades "
                    "make it optimistic. Compare totals as well as means."}


def sharpe_difference(section: dict) -> dict:
    raw_a, raw_b = section.get("a"), section.get("b")
    if not isinstance(raw_a, list) or not isinstance(raw_b, list):
        raise ValueError("sharpe_difference.a and .b must be lists of per-period returns")
    a = [_finite(x, "sharpe_difference.a[]") for x in raw_a]
    b = [_finite(x, "sharpe_difference.b[]") for x in raw_b]
    n = len(a)
    if n != len(b) or n < 20:
        raise ValueError("sharpe_difference: a and b need the same length, at least 20")
    lag = section.get("nw_lag", int(4 * (n / 100) ** (2 / 9)))
    if isinstance(lag, bool) or not isinstance(lag, int) or not 0 <= lag < n // 2:
        raise ValueError("sharpe_difference.nw_lag must be an integer from 0 to T/2")
    mu_a, mu_b = sum(a) / n, sum(b) / n
    g_a, g_b = sum(x * x for x in a) / n, sum(x * x for x in b) / n
    var_a, var_b = g_a - mu_a ** 2, g_b - mu_b ** 2
    if var_a <= 0 or var_b <= 0:
        raise ValueError("sharpe_difference: a series has zero variance")
    s_a, s_b = math.sqrt(var_a), math.sqrt(var_b)
    sr_a, sr_b = mu_a / s_a, mu_b / s_b
    grad = [g_a / s_a ** 3, -g_b / s_b ** 3, -mu_a / (2 * s_a ** 3), mu_b / (2 * s_b ** 3)]
    ys = [(x - mu_a, y - mu_b, x * x - g_a, y * y - g_b) for x, y in zip(a, b)]
    psi = [[0.0] * 4 for _ in range(4)]
    for l in range(lag + 1):
        w = 1.0 if l == 0 else 1 - l / (lag + 1)
        for t in range(l, n):
            u, v = ys[t], ys[t - l]
            for i in range(4):
                for j in range(4):
                    c = u[i] * v[j] if l == 0 else u[i] * v[j] + u[j] * v[i]
                    psi[i][j] += w * c / n
    var = sum(grad[i] * psi[i][j] * grad[j] for i in range(4) for j in range(4)) / n
    diff = sr_a - sr_b
    se = math.sqrt(var) if var > 0 else None
    z = diff / se if se else None
    corr_num = sum((x - mu_a) * (y - mu_b) for x, y in zip(a, b)) / n
    return {
        "n": n, "nw_lag": lag,
        "sharpe_a": sr_a, "sharpe_b": sr_b, "difference": diff,
        "se": se, "z": z,
        "p_value_two_sided": 2 * (1 - NormalDist().cdf(abs(z))) if z is not None else None,
        "correlation": corr_num / (s_a * s_b),
        "note": "Per-period Sharpe ratios. Multiply the difference by sqrt(periods per year) "
                "to annualise it; z and p do not change.",
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = {}
        if "funnel" in payload:
            out["funnel"] = funnel(payload["funnel"])
        if "controls" in payload:
            out["controls"] = controls(payload["controls"])
        if "sharpe_difference" in payload:
            out["sharpe_difference"] = sharpe_difference(payload["sharpe_difference"])
        if not out:
            raise ValueError("provide at least one of 'funnel', 'controls' or 'sharpe_difference'")
    except (ValueError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
