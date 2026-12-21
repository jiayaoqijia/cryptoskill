"""Reproducible Walk-Forward Benchmark: Thamara Risk Oracle vs skfolio / Rockafellar-Uryasev Min-CVaR LP.

Designed for Orion Finance / skfolio maintainers to evaluate Thamara strictly out-of-sample
with zero lookahead bias:
  - Uses Alpaca's free public crypto bars (or local JSON via --offline).
  - If `skfolio` + `pandas` are installed, runs `skfolio.optimization.MeanRisk(MINIMIZE_RISK, CVAR)`
    directly side-by-side against Thamara `/v1/risk/portfolio`.
  - If `scipy` + `numpy` are installed (no `skfolio`), runs an exact Rockafellar-Uryasev Min-CVaR LP
    (`hist_min_cvar_lp`) using the same mathematical objective!
  - Always includes pure-Python `equal_weight` and `inv_vol` baselines so it runs anywhere.

Usage:
    python integrations/orion-skfolio/benchmark_vs_skfolio.py --max-steps 8
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
from typing import Any, Dict, List, Optional, Sequence

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from _common import build_client, fetch_alpaca_crypto_bars, utc_now_iso  # noqa: E402
from orion_risk_oracle import ThamaraVaultRiskAdapter  # noqa: E402


def _try_skfolio_min_cvar(window_closes: Dict[str, List[float]], max_weight: float) -> Optional[Dict[str, float]]:
    """Run skfolio MeanRisk (CVaR minimization) when `skfolio` and `pandas` are installed."""
    try:
        import pandas as pd  # type: ignore
        from skfolio import RiskMeasure  # type: ignore
        from skfolio.optimization import MeanRisk, ObjectiveFunction  # type: ignore
    except ImportError:
        return None
    df = pd.DataFrame(window_closes)
    rets = df.pct_change().dropna()
    if len(rets) < 30:
        return None
    model = MeanRisk(
        objective_function=ObjectiveFunction.MINIMIZE_RISK,
        risk_measure=RiskMeasure.CVAR,
        max_weights=max_weight,
    )
    model.fit(rets)
    return {col: float(w) for col, w in zip(rets.columns, model.weights_)}


def _try_hist_min_cvar_lp(
    window_closes: Dict[str, List[float]],
    max_weight: float,
    alpha: float = 0.95,
) -> Optional[Dict[str, float]]:
    """Exact Rockafellar-Uryasev Min-CVaR LP via scipy.optimize.linprog (matches skfolio math)."""
    try:
        import numpy as np  # type: ignore
        from scipy.optimize import linprog  # type: ignore
    except ImportError:
        return None
    syms = list(window_closes.keys())
    n = len(syms)
    prices = np.asarray([window_closes[s] for s in syms], dtype=np.float64)  # [N, T]
    rets = (prices[:, 1:] / np.maximum(prices[:, :-1], 1e-12)) - 1.0  # [N, T-1]
    t_obs = rets.shape[1]
    if t_obs < 30 or max_weight * n < 1.0 - 1e-9:
        return None
    # Variables: [w_0..w_{N-1}, VaR_alpha (nu), u_0..u_{T-1}]
    # Minimize nu + (1 / ((1 - alpha) * T)) * sum(u_t)
    # s.t. -r_t^T w - nu - u_t <= 0, u_t >= 0, sum(w) == 1, 0 <= w_i <= max_weight
    n_vars = n + 1 + t_obs
    c = np.zeros(n_vars, dtype=np.float64)
    c[n] = 1.0
    c[n + 1:] = 1.0 / ((1.0 - alpha) * t_obs)

    a_ub = np.zeros((t_obs, n_vars), dtype=np.float64)
    a_ub[:, :n] = -rets.T
    a_ub[:, n] = -1.0
    a_ub[:, n + 1:] = -np.eye(t_obs)
    b_ub = np.zeros(t_obs, dtype=np.float64)

    a_eq = np.zeros((1, n_vars), dtype=np.float64)
    a_eq[0, :n] = 1.0
    b_eq = np.array([1.0], dtype=np.float64)

    bounds = [(0.0, float(max_weight))] * n + [(None, None)] + [(0.0, None)] * t_obs
    sol = linprog(c, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not sol.success:
        return None
    w = np.clip(sol.x[:n], 0.0, max_weight)
    return {syms[i]: float(w[i]) for i in range(n)}


def _inv_vol_weights(window_closes: Dict[str, List[float]], max_weight: float) -> Dict[str, float]:
    inv_v = {}
    for sym, cs in window_closes.items():
        rs = [math.log(max(cs[i], 1e-12) / max(cs[i - 1], 1e-12)) for i in range(1, len(cs))]
        sd = statistics.stdev(rs) if len(rs) >= 2 else 1.0
        inv_v[sym] = 1.0 / max(sd, 1e-6)
    tot = sum(inv_v.values()) or 1.0
    raw = {s: min(max_weight, v / tot) for s, v in inv_v.items()}
    sraw = sum(raw.values()) or 1.0
    return {s: v / sraw for s, v in raw.items()} if sraw > 1.0 else raw


def _portfolio_stats(
    step_rets: Sequence[float],
    turnovers: Sequence[float],
    cash_weights: Sequence[float],
    periods_per_year: float = 365.0 * 24.0 / 16.0,
) -> Dict[str, Any]:
    if not step_rets:
        return {"n_steps": 0}
    eq = 1.0
    peak = 1.0
    mdd = 0.0
    for r in step_rets:
        eq *= (1.0 + r)
        peak = max(peak, eq)
        if peak > 0:
            mdd = max(mdd, 1.0 - eq / peak)
    mu = statistics.fmean(step_rets)
    sd = statistics.stdev(step_rets) if len(step_rets) >= 2 else 0.0
    neg = [min(0.0, r) for r in step_rets]
    dd_dev = math.sqrt(sum(x * x for x in neg) / len(neg)) if neg else 0.0
    sorted_r = sorted(step_rets)
    k = max(1, int(math.ceil(0.05 * len(sorted_r))))
    cvar95 = -statistics.fmean(sorted_r[:k])
    cum_ret = eq - 1.0
    sharpe = (mu / sd) * math.sqrt(periods_per_year) if sd > 1e-12 else 0.0
    sortino = (mu / dd_dev) * math.sqrt(periods_per_year) if dd_dev > 1e-12 else 0.0
    calmar = cum_ret / mdd if mdd > 1e-9 else None
    return {
        "n_steps": len(step_rets),
        "cum_return_pct": round(cum_ret * 100.0, 3),
        "ann_vol_pct": round(sd * math.sqrt(periods_per_year) * 100.0, 2),
        "max_drawdown_pct": round(mdd * 100.0, 3),
        "cvar_95_step_pct": round(cvar95 * 100.0, 3),
        "hit_rate_pct": round((sum(1 for r in step_rets if r > 0) / len(step_rets)) * 100.0, 1),
        "sharpe_ann": round(sharpe, 2),
        "sortino_ann": round(sortino, 2),
        "calmar_period": round(calmar, 2) if calmar is not None else None,
        "avg_cash_pct": round(statistics.fmean(cash_weights) * 100.0, 2) if cash_weights else 0.0,
        "avg_turnover": round(statistics.fmean(turnovers), 4) if turnovers else 0.0,
    }


def run_benchmark(
    bars: Dict[str, List[list]],
    *,
    symbols: Sequence[str],
    window: int = 120,
    step_bars: int = 16,
    max_steps: int = 8,
    max_weight: float = 0.45,
    client: Any = None,
    kind: str = "spot1h",
) -> Dict[str, Any]:
    min_len = min(len(bars.get(s) or []) for s in symbols)
    if min_len < window + step_bars + 2:
        raise ValueError(f"Insufficient aligned bars ({min_len}) for window={window} step={step_bars}")

    if client is None:
        client, auth_mode = build_client(min_credits=max_steps)
    else:
        auth_mode = "injected"

    adapter = ThamaraVaultRiskAdapter(client=client, kind=kind, max_weight=max_weight, band=0.02)
    idxs = list(range(window, min_len - step_bars, step_bars))[-max_steps:]

    strats = ["thamara_vault", "equal_weight", "inv_vol"]
    rets: Dict[str, List[float]] = {k: [] for k in strats}
    turns: Dict[str, List[float]] = {k: [] for k in strats}
    cashes: Dict[str, List[float]] = {k: [] for k in strats}
    prev: Dict[str, Dict[str, float]] = {k: {} for k in strats}
    latencies_ms: List[float] = []
    skfolio_used = False
    lp_used = False
    sk_rets, sk_turns, sk_cash, sk_prev = [], [], [], {}
    lp_rets, lp_turns, lp_cash, lp_prev = [], [], [], {}

    for idx in idxs:
        win = {s: [float(bars[s][j][2]) for j in range(idx - window, idx)] for s in symbols}
        fwd = {
            s: (float(bars[s][idx + step_bars][2]) / max(float(bars[s][idx][2]), 1e-12)) - 1.0
            for s in symbols
        }

        t0 = time.perf_counter()
        adapter.fit(win, vault_id="orion-benchmark", prev_weights=prev["thamara_vault"])
        latencies_ms.append(round((time.perf_counter() - t0) * 1000.0, 1))

        ew_w = {s: min(max_weight, 1.0 / len(symbols)) for s in symbols}
        iv_w = _inv_vol_weights(win, max_weight=max_weight)
        w_map: Dict[str, Dict[str, float]] = {
            "thamara_vault": adapter.weights_,
            "equal_weight": ew_w,
            "inv_vol": iv_w,
        }

        for name in strats:
            w = w_map[name]
            step_r = sum(w.get(s, 0.0) * fwd[s] for s in symbols)
            tv = sum(abs(w.get(s, 0.0) - prev[name].get(s, 0.0)) for s in symbols)
            rets[name].append(step_r)
            turns[name].append(tv)
            cashes[name].append(max(0.0, 1.0 - sum(w.values())))
            prev[name] = dict(w)

        w_sk = _try_skfolio_min_cvar(win, max_weight=max_weight)
        if w_sk is not None:
            skfolio_used = True
            sk_rets.append(sum(w_sk.get(s, 0.0) * fwd[s] for s in symbols))
            sk_turns.append(sum(abs(w_sk.get(s, 0.0) - sk_prev.get(s, 0.0)) for s in symbols))
            sk_cash.append(max(0.0, 1.0 - sum(w_sk.values())))
            sk_prev = dict(w_sk)

        w_lp = _try_hist_min_cvar_lp(win, max_weight=max_weight)
        if w_lp is not None:
            lp_used = True
            lp_rets.append(sum(w_lp.get(s, 0.0) * fwd[s] for s in symbols))
            lp_turns.append(sum(abs(w_lp.get(s, 0.0) - lp_prev.get(s, 0.0)) for s in symbols))
            lp_cash.append(max(0.0, 1.0 - sum(w_lp.values())))
            lp_prev = dict(w_lp)

    periods_yr = (365.0 * 24.0) / step_bars
    lat_sorted = sorted(latencies_ms)
    results = {k: _portfolio_stats(rets[k], turns[k], cashes[k], periods_yr) for k in strats}
    if lp_used:
        results["hist_min_cvar_lp"] = _portfolio_stats(lp_rets, lp_turns, lp_cash, periods_yr)
    if skfolio_used:
        results["skfolio_min_cvar"] = _portfolio_stats(sk_rets, sk_turns, sk_cash, periods_yr)

    return {
        "updated_utc": utc_now_iso(),
        "auth_mode": auth_mode,
        "symbols": list(symbols),
        "window_bars": window,
        "rebalance_every_bars": step_bars,
        "n_rebalances": len(idxs),
        "skfolio_installed": skfolio_used,
        "hist_min_cvar_lp_enabled": lp_used,
        "latency_ms": {
            "p50": lat_sorted[len(lat_sorted) // 2] if lat_sorted else 0.0,
            "p90": lat_sorted[min(len(lat_sorted) - 1, int(0.9 * len(lat_sorted)))] if lat_sorted else 0.0,
        },
        "note": "Small window sample (8 rebalances) is an integration sanity check; run larger --max-steps for statistical significance.",
        "results": results,
        "last_attestation": adapter.last_attestation_,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Walk-forward benchmark: Thamara Vault Adapter vs skfolio / Min-CVaR LP")
    ap.add_argument("--symbols", default="BTC/USD,ETH/USD,SOL/USD")
    ap.add_argument("--window", type=int, default=120)
    ap.add_argument("--step-bars", type=int, default=16)
    ap.add_argument("--max-steps", type=int, default=8)
    ap.add_argument("--max-weight", type=float, default=0.45)
    ap.add_argument("--offline", default=None)
    args = ap.parse_args()

    syms = tuple(s.strip() for s in args.symbols.split(",") if s.strip())
    bars = json.load(open(args.offline, encoding="utf-8")) if args.offline else fetch_alpaca_crypto_bars(syms, days=30)
    res = run_benchmark(
        bars,
        symbols=syms,
        window=args.window,
        step_bars=args.step_bars,
        max_steps=args.max_steps,
        max_weight=args.max_weight,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
