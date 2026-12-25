#!/usr/bin/env python3
"""Hidden market beta in a long/short book.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only.

{
  "periods_per_year": 365,
  "nw_lag": 5,                       # optional, default floor(4 (T/100)^(2/9))
  "rows": [
    {"time": "2025-01-01T00:00:00Z",
     "book": 0.0012,                 # book return for the period (fraction of equity)
     "market": 0.0150,               # market return for the same period (an index, or the largest asset)
     "long": 0.0080, "short": -0.0068}   # optional: P&L of each leg / equity
  ]
}

OLS of book on market with an intercept: book_t = alpha + beta * market_t + u_t.
Standard errors are Newey-West (Bartlett weights, lag L, no small-sample
correction): V = (X'X)^-1 S (X'X)^-1, S = sum_{|l|<=L} (1 - |l|/(L+1)) sum_t x_t u_t u_{t-l} x_{t-l}'.

Also reported: beta in the first and second half of the sample, the beta of each
leg if given (they add up to the book beta when long + short = book), and the
Sharpe ratio of the book after removing beta * market ("hedged").
A dollar-neutral book is not beta-neutral when its longs and shorts have
different betas to the market.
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
    return dt.astimezone(timezone.utc)


def _mean(xs):
    return sum(xs) / len(xs)


def ols_nw(y, x, lag):
    """alpha, beta, their Newey-West standard errors, R^2 and residuals."""
    n = len(y)
    mx, my = _mean(x), _mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx <= 0:
        raise ValueError("market returns have zero variance")
    beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    alpha = my - beta * mx
    u = [b - alpha - beta * a for a, b in zip(x, y)]
    syy = sum((b - my) ** 2 for b in y)
    r2 = 1 - sum(e * e for e in u) / syy if syy > 0 else None

    # (X'X)^-1 for X = [1, x]
    s1, s2 = sum(x), sum(a * a for a in x)
    det = n * s2 - s1 * s1
    inv = [[s2 / det, -s1 / det], [-s1 / det, n / det]]
    g = [(u[t], u[t] * x[t]) for t in range(n)]   # x_t u_t
    S = [[0.0, 0.0], [0.0, 0.0]]
    for l in range(0, lag + 1):
        w = 1.0 if l == 0 else 1 - l / (lag + 1)
        for t in range(l, n):
            a, b = g[t], g[t - l]
            for i in range(2):
                for j in range(2):
                    v = a[i] * b[j]
                    S[i][j] += w * (v if l == 0 else v + a[j] * b[i])
    tmp = [[sum(inv[i][k] * S[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    V = [[sum(tmp[i][k] * inv[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    se_a = math.sqrt(V[0][0]) if V[0][0] > 0 else None
    se_b = math.sqrt(V[1][1]) if V[1][1] > 0 else None
    return alpha, beta, se_a, se_b, r2, u


def _beta(y, x):
    mx, my = _mean(x), _mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx if sxx > 0 else None


def _sharpe(xs, ppy):
    m = _mean(xs)
    var = sum((v - m) ** 2 for v in xs) / (len(xs) - 1)
    return m / math.sqrt(var) * math.sqrt(ppy) if var > 0 else None


def run(payload: dict) -> dict:
    ppy = _finite(payload.get("periods_per_year"), "periods_per_year")
    if ppy <= 0:
        raise ValueError("periods_per_year must be > 0")
    rows = payload.get("rows")
    if not isinstance(rows, list) or len(rows) < 20:
        raise ValueError("rows must be a list of at least 20 periods")
    book, mkt, longs, shorts, last = [], [], [], [], None
    has_legs = None
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise ValueError(f"rows[{i}] must be an object")
        t = _check_time(r.get("time"), f"rows[{i}].time")
        if last is not None and t <= last:
            raise ValueError(f"rows[{i}].time must be later than the previous row")
        last = t
        book.append(_finite(r.get("book"), f"rows[{i}].book"))
        mkt.append(_finite(r.get("market"), f"rows[{i}].market"))
        legs = "long" in r or "short" in r
        if has_legs is None:
            has_legs = legs
        elif legs != has_legs:
            raise ValueError("give long and short on every row or on none")
        if legs:
            longs.append(_finite(r.get("long"), f"rows[{i}].long"))
            shorts.append(_finite(r.get("short"), f"rows[{i}].short"))
    n = len(book)
    lag = payload.get("nw_lag", int(4 * (n / 100) ** (2 / 9)))
    if isinstance(lag, bool) or not isinstance(lag, int) or not 0 <= lag < n // 2:
        raise ValueError("nw_lag must be an integer from 0 to T/2")

    alpha, beta, se_a, se_b, r2, _ = ols_nw(book, mkt, lag)
    half = n // 2
    hedged = [b - beta * m for b, m in zip(book, mkt)]
    out = {
        "settings": {"periods_per_year": ppy, "nw_lag": lag, "n": n},
        "alpha_per_period": alpha,
        "alpha_annual": alpha * ppy,
        "t_alpha_nw": alpha / se_a if se_a else None,
        "beta": beta,
        "se_beta_nw": se_b,
        "t_beta_nw": beta / se_b if se_b else None,
        "r_squared": r2,
        "beta_first_half": _beta(book[:half], mkt[:half]),
        "beta_second_half": _beta(book[half:], mkt[half:]),
        "sharpe_annual_book": _sharpe(book, ppy),
        "sharpe_annual_hedged": _sharpe(hedged, ppy),
        "mean_annual_from_beta": beta * _mean(mkt) * ppy,
    }
    if has_legs:
        bl, bs = _beta(longs, mkt), _beta(shorts, mkt)
        out["legs"] = {"beta_long": bl, "beta_short": bs,
                       "sum_of_leg_betas": bl + bs if bl is not None and bs is not None else None,
                       "max_abs_long_plus_short_minus_book": max(
                           abs(a + b - c) for a, b, c in zip(longs, shorts, book))}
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
