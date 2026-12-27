#!/usr/bin/env python3
"""Turn several products into one series: the ETF trick, PCA weights and a rolled futures series.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

"etf_trick": {
  "initial_value": 1.0,
  "cost_per_dollar": {"AAA": 0.0005},          # optional: cost per unit of notional traded
  "bars": [{"time": <ts>,
            "assets": {"AAA": {"open": 10.0, "close": 10.2, "volume": 5e4,   # volume optional
                               "dividend": 0.0, "point_value": 1.0}},        # optional, default 0 / 1
            "weights": {"AAA": 0.6, "BBB": -0.4}}]   # only on rebalance bars
}
    Lopez de Prado (2018), section 2.4.1. With K_0 = initial_value:
      K_t = K_{t-1} + sum_i h_{i,t-1} phi_{i,t} (delta_{i,t} + d_{i,t})
      delta_{i,t} = p_{i,t} - o_{i,t} if bar t-1 was a rebalance bar, else p_{i,t} - p_{i,t-1}
      h_{i,t} = w_{i,t} K_t / (o_{i,t+1} phi_{i,t} sum_j |w_{j,t}|) on rebalance bars, else h_{i,t-1}
    p = close, o = open, phi = point_value (value of one price point in the
    series' currency), d = dividend or coupon per unit. Holdings decided at
    bar t are executed at the next bar's open. The first bar must carry
    weights; the last bar cannot. Volume of the series:
      v_t = min_i v_{i,t} / |h_{i,t-1}| over assets held.
    Costs (if cost_per_dollar gives tau_i, the cost of trading one unit of value),
    kept out of K_t as the book does:
      rebalance_cost_t = sum_i (|h_{i,t-1}| p_{i,t} + |h_{i,t}| o_{i,t+1}) phi_{i,t} tau_i   (t a rebalance bar)
      unit_trade_cost_t = sum_i |h_{i,t-1}| p_{i,t} phi_{i,t} tau_i   (buying or selling one unit of the series)
    The book's rebalance cost closes and reopens every position, which fits a
    roll into a new contract; rebalance_cost_turnover_only charges only the
    units that change. value_net_of_costs = K_t - cumulative rebalance_cost.
    The output "series" rows (time, price = K, size = volume) can be passed as
    trades to single-product-bars.

"pca_weights": {"cov": [[...]], "names": ["AAA", ...]          # or
                "returns": {"AAA": [...], ...},                  # sample covariance of these
                "risk_distribution": [0, ..., 1], "risk_target": 1.0}
    Lopez de Prado (2018), section 2.4.2. Eigen-decompose the covariance
    (Jacobi rotations), sort eigenvalues in descending order, and set
    w = W beta with beta_n = risk_target * sqrt(R_n / lambda_n), so the
    portfolio variance is risk_target^2 and component n carries the share R_n
    of it. The default R puts all risk on the smallest-eigenvalue component.
    Eigenvector signs are arbitrary; each is oriented so that its largest
    absolute element is positive.

"futures_roll": {"bars": [{"time": <ts>, "contract": "XYZ-2503", "open": 100, "close": 101}],
                 "match_end": true}
    Lopez de Prado (2018), section 2.4.3. At each bar where the contract changes,
    gap = open of the new contract's first bar - close of the previous bar.
    Gaps are cumulated and subtracted from open and close; with match_end the
    cumulated gaps are shifted so that the last bar matches the raw prices
    (backward roll). Returns = change in rolled close / previous raw close, and
    a non-negative price series starts at 1 and compounds those returns.
"""

from __future__ import annotations

import json
import math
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


def _times(rows, field):
    if not isinstance(rows, list) or len(rows) < 2:
        raise ValueError(f"{field} must be a list of at least 2 bars")
    ts = []
    for j, r in enumerate(rows):
        if not isinstance(r, dict):
            raise ValueError(f"{field}[{j}] must be an object")
        t = parse_ts(r.get("time"), f"{field}[{j}].time")
        if ts and t <= ts[-1]:
            raise ValueError(f"{field}[{j}]: times must be strictly increasing")
        ts.append(t)
    return ts


# ---------------------------------------------------------------- ETF trick

def etf_trick(sec: dict) -> dict:
    rows = sec.get("bars")
    times = _times(rows, "etf_trick.bars")
    k = _finite(sec.get("initial_value", 1.0), "etf_trick.initial_value")
    if k <= 0:
        raise ValueError("etf_trick.initial_value must be > 0")
    tau = sec.get("cost_per_dollar", {})
    if not isinstance(tau, dict):
        raise ValueError("etf_trick.cost_per_dollar must be an object")
    tau = {a: _finite(v, f"etf_trick.cost_per_dollar.{a}") for a, v in tau.items()}
    n = len(rows)
    bars = []
    for j, r in enumerate(rows):
        assets = r.get("assets")
        if not isinstance(assets, dict) or not assets:
            raise ValueError(f"etf_trick.bars[{j}].assets must be a non-empty object")
        parsed = {}
        for a, q in assets.items():
            f = f"etf_trick.bars[{j}].assets.{a}"
            if not isinstance(q, dict):
                raise ValueError(f"{f} must be an object")
            o, p = _finite(q.get("open"), f"{f}.open"), _finite(q.get("close"), f"{f}.close")
            phi = _finite(q.get("point_value", 1.0), f"{f}.point_value")
            if o <= 0 or p <= 0 or phi <= 0:
                raise ValueError(f"{f}: open, close and point_value must be > 0")
            vol = q.get("volume")
            parsed[a] = {"o": o, "p": p, "phi": phi,
                         "d": _finite(q.get("dividend", 0.0), f"{f}.dividend"),
                         "v": None if vol is None else _finite(vol, f"{f}.volume")}
        w = r.get("weights")
        if w is not None:
            if not isinstance(w, dict) or not w:
                raise ValueError(f"etf_trick.bars[{j}].weights must be a non-empty object")
            w = {a: _finite(x, f"etf_trick.bars[{j}].weights.{a}") for a, x in w.items()}
            if sum(abs(x) for x in w.values()) == 0:
                raise ValueError(f"etf_trick.bars[{j}].weights are all zero")
            if j == n - 1:
                raise ValueError("the last bar cannot rebalance: holdings use the next bar's open")
        bars.append((parsed, w))
    if bars[0][1] is None:
        raise ValueError("the first bar must carry weights")

    h = {}
    prev_reb = False
    cum_cost = cum_turnover = 0.0
    out_rows, series = [], []
    rebalances = 0
    for t in range(n):
        assets, w = bars[t]
        if t > 0:
            prev_assets = bars[t - 1][0]
            pnl = 0.0
            for a, units in h.items():
                if a not in assets:
                    raise ValueError(f"bar {iso(times[t])}: held asset {a} has no prices")
                q = assets[a]
                if prev_reb:
                    delta = q["p"] - q["o"]
                else:
                    if a not in prev_assets:
                        raise ValueError(f"bar {iso(times[t - 1])}: held asset {a} has no prices")
                    delta = q["p"] - prev_assets[a]["p"]
                pnl += units * q["phi"] * (delta + q["d"])
            k += pnl
        volume = None
        if t > 0:
            held = [(a, u) for a, u in h.items() if u != 0]
            if held and all(assets[a]["v"] is not None for a, _ in held):
                volume = min(assets[a]["v"] / abs(u) for a, u in held)
        cost = cost_turnover = unit_cost = 0.0
        if t > 0 and tau:
            unit_cost = sum(abs(u) * assets[a]["p"] * assets[a]["phi"] * tau.get(a, 0.0)
                            for a, u in h.items())
        if w is not None:
            nxt = bars[t + 1][0]
            gross = sum(abs(x) for x in w.values())
            new_h = {}
            for a, x in w.items():
                if a not in assets or a not in nxt:
                    raise ValueError(f"bar {iso(times[t])}: weighted asset {a} needs prices on this bar and the next")
                new_h[a] = x * k / (nxt[a]["o"] * assets[a]["phi"] * gross)
            if tau:
                for a in set(h) | set(new_h):
                    ta = tau.get(a, 0.0)
                    old, new = h.get(a, 0.0), new_h.get(a, 0.0)
                    if old:
                        cost += ta * abs(old) * assets[a]["p"] * assets[a]["phi"]
                    if new:
                        cost += ta * abs(new) * nxt[a]["o"] * assets[a]["phi"]
                    if new != old:
                        o_next = nxt[a]["o"] if a in nxt else assets[a]["p"]
                        cost_turnover += ta * abs(new - old) * o_next * assets[a]["phi"]
            h = dict(new_h)
            rebalances += 1
        cum_cost += cost
        cum_turnover += cost_turnover
        prev_reb = w is not None
        out_rows.append({"time": iso(times[t]), "value": k, "value_net_of_costs": k - cum_cost,
                         "rebalance": w is not None, "rebalance_cost": cost,
                         "rebalance_cost_turnover_only": cost_turnover,
                         "unit_trade_cost": unit_cost if t > 0 and tau else None,
                         "volume": volume, "holdings": dict(sorted(h.items()))})
        if t > 0:
            series.append({"time": iso(times[t]), "price": k,
                           "size": volume if volume is not None else None})
    missing_costs = sorted({a for _, w in bars if w for a in w} - set(tau)) if tau else None
    return {"bars": out_rows, "rebalances": rebalances, "final_value": k,
            "total_rebalance_cost": cum_cost, "total_rebalance_cost_turnover_only": cum_turnover,
            "assets_without_cost": missing_costs, "series": series}


# ---------------------------------------------------------------- PCA weights

def jacobi_eigen(a):
    """Eigenvalues and eigenvectors (columns) of a symmetric matrix by cyclic Jacobi rotations."""
    n = len(a)
    a = [row[:] for row in a]
    v = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(100):
        off = sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j)
        if off < 1e-30 * max(1.0, sum(a[i][i] ** 2 for i in range(n))):
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-300:
                    continue
                theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = math.copysign(1.0, theta) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1)
                s = t * c
                for k in range(n):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p], a[k][q] = c * akp - s * akq, s * akp + c * akq
                for k in range(n):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k], a[q][k] = c * apk - s * aqk, s * apk + c * aqk
                for k in range(n):
                    vkp, vkq = v[k][p], v[k][q]
                    v[k][p], v[k][q] = c * vkp - s * vkq, s * vkp + c * vkq
    else:
        raise ValueError("eigen-decomposition did not converge")
    vals = [a[i][i] for i in range(n)]
    vecs = [[v[k][i] for k in range(n)] for i in range(n)]
    return vals, vecs


def pca_weights(sec: dict) -> dict:
    if ("cov" in sec) == ("returns" in sec):
        raise ValueError("pca_weights: give exactly one of 'cov' or 'returns'")
    if "cov" in sec:
        cov, names = sec["cov"], sec.get("names")
        if not isinstance(cov, list) or not cov:
            raise ValueError("pca_weights.cov must be a square list of lists")
        n = len(cov)
        if names is None:
            names = [f"x{i + 1}" for i in range(n)]
        if not isinstance(names, list) or len(names) != n:
            raise ValueError("pca_weights.names must have one name per row of cov")
        m = []
        for i, row in enumerate(cov):
            if not isinstance(row, list) or len(row) != n:
                raise ValueError("pca_weights.cov must be square")
            m.append([_finite(x, f"pca_weights.cov[{i}]") for x in row])
        source = "cov"
    else:
        rets = sec["returns"]
        if not isinstance(rets, dict) or len(rets) < 2:
            raise ValueError("pca_weights.returns must map at least 2 names to return lists")
        names = sorted(rets)
        cols = []
        for a in names:
            xs = rets[a]
            if not isinstance(xs, list):
                raise ValueError(f"pca_weights.returns.{a} must be a list")
            cols.append([_finite(x, f"pca_weights.returns.{a}") for x in xs])
        t = len(cols[0])
        if any(len(c) != t for c in cols) or t < len(names) + 1:
            raise ValueError("pca_weights.returns: equal lengths, more observations than assets")
        means = [sum(c) / t for c in cols]
        m = [[sum((cols[i][k] - means[i]) * (cols[j][k] - means[j]) for k in range(t)) / (t - 1)
              for j in range(len(names))] for i in range(len(names))]
        n = len(names)
        source = f"sample covariance of {t} observations"
    for i in range(n):
        for j in range(i + 1, n):
            if abs(m[i][j] - m[j][i]) > 1e-12 * max(1.0, abs(m[i][j])):
                raise ValueError("pca_weights.cov must be symmetric")
    vals, vecs = jacobi_eigen(m)
    order = sorted(range(n), key=lambda i: -vals[i])
    vals = [vals[i] for i in order]
    vecs = [vecs[i] for i in order]
    for vec in vecs:
        big = max(range(n), key=lambda k: abs(vec[k]))
        if vec[big] < 0:
            vec[:] = [-x for x in vec]
    if vals[-1] <= 0:
        raise ValueError("covariance is not positive definite (smallest eigenvalue <= 0)")
    rd = sec.get("risk_distribution")
    if rd is None:
        rd = [0.0] * (n - 1) + [1.0]
    if not isinstance(rd, list) or len(rd) != n:
        raise ValueError("pca_weights.risk_distribution needs one share per component")
    rd = [_finite(x, "pca_weights.risk_distribution") for x in rd]
    if any(x < 0 for x in rd) or abs(sum(rd) - 1) > 1e-9:
        raise ValueError("pca_weights.risk_distribution must be non-negative and sum to 1")
    target = _finite(sec.get("risk_target", 1.0), "pca_weights.risk_target")
    if target <= 0:
        raise ValueError("pca_weights.risk_target must be > 0")
    beta = [target * math.sqrt(r / lam) for r, lam in zip(rd, vals)]
    w = [sum(vecs[c][i] * beta[c] for c in range(n)) for i in range(n)]
    var = sum(w[i] * m[i][j] * w[j] for i in range(n) for j in range(n))
    contrib = [b * b * lam / var for b, lam in zip(beta, vals)]
    return {"source": source, "names": names, "eigenvalues": vals,
            "variance_explained": [x / sum(vals) for x in vals],
            "eigenvectors": [dict(zip(names, vec)) for vec in vecs],
            "loadings": beta, "weights": dict(zip(names, w)),
            "portfolio_variance": var, "portfolio_sd": math.sqrt(var),
            "risk_share_by_component": contrib}


# ---------------------------------------------------------------- futures roll

def futures_roll(sec: dict) -> dict:
    rows = sec.get("bars")
    times = _times(rows, "futures_roll.bars")
    match_end = sec.get("match_end", True)
    if not isinstance(match_end, bool):
        raise ValueError("futures_roll.match_end must be true or false")
    con, op, cl = [], [], []
    for j, r in enumerate(rows):
        f = f"futures_roll.bars[{j}]"
        c = r.get("contract")
        if not isinstance(c, str) or not c:
            raise ValueError(f"{f}.contract must be a non-empty string")
        con.append(c)
        op.append(_finite(r.get("open"), f"{f}.open"))
        cl.append(_finite(r.get("close"), f"{f}.close"))
    gaps, rolls, g = [], [], 0.0
    for i in range(len(rows)):
        if i > 0 and con[i] != con[i - 1]:
            if con[i] in con[:i]:
                raise ValueError(f"contract {con[i]} returns after being rolled out of")
            gap = op[i] - cl[i - 1]
            g += gap
            rolls.append({"time": iso(times[i]), "from": con[i - 1], "to": con[i], "gap": gap})
        gaps.append(g)
    if match_end:
        gaps = [x - gaps[-1] for x in gaps]
    r_open = [o - x for o, x in zip(op, gaps)]
    r_close = [c - x for c, x in zip(cl, gaps)]
    out, rp = [], 1.0
    for i in range(len(rows)):
        ret = None
        if i > 0:
            if cl[i - 1] <= 0:
                raise ValueError("raw close must be > 0 to compute returns")
            ret = (r_close[i] - r_close[i - 1]) / cl[i - 1]
            rp *= 1 + ret
        out.append({"time": iso(times[i]), "contract": con[i], "gap_adjustment": gaps[i],
                    "rolled_open": r_open[i], "rolled_close": r_close[i], "return": ret,
                    "price_index": rp})
    neg = sum(1 for x in r_open + r_close if x <= 0)
    return {"rolls": rolls, "match_end": match_end, "bars": out,
            "non_positive_rolled_prices": neg}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = {}
        if "etf_trick" in payload:
            out["etf_trick"] = etf_trick(payload["etf_trick"])
        if "pca_weights" in payload:
            out["pca_weights"] = pca_weights(payload["pca_weights"])
        if "futures_roll" in payload:
            out["futures_roll"] = futures_roll(payload["futures_roll"])
        if not out:
            raise ValueError("provide at least one of 'etf_trick', 'pca_weights' or 'futures_roll'")
    except (ValueError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
