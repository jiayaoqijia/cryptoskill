"""Play #3: Independent Weekly Live-Data Walk-Forward Benchmark Verification.

Evaluates the live public Thamara Risk Oracle API (`https://thamara.onrender.com/v1/risk/forecast`)
on strictly causal windows of recent public crypto bars (zero lookahead, zero private weights,
zero private source) and compares proper scoring rules against causal EWMA (`lambda=0.94`).

Usage:
    python scripts/verify_live_benchmarks.py
    python scripts/verify_live_benchmarks.py --max-probes 21
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _common import (  # noqa: E402
    HORIZONS,
    ROOT,
    TAUS,
    brier_skill,
    build_client,
    causal_ewma_vol,
    ewma_dd_prob,
    ewma_quantiles,
    fetch_alpaca_crypto_bars,
    pinball_crps,
    utc_now_iso,
)
from thamara import ThamaraClient  # noqa: E402

DEFAULT_ASSETS = ("BTC/USD", "ETH/USD", "SOL/USD")


def _select_probe_indices(n_bars: int, window_bars: int, horizon_max: int, n_probes: int) -> List[int]:
    lo = max(window_bars - 1, 64)
    hi = n_bars - horizon_max - 1
    if hi < lo or n_probes <= 0:
        return []
    span = hi - lo + 1
    if span <= n_probes:
        return list(range(lo, hi + 1))
    step = (hi - lo) / max(n_probes - 1, 1)
    idxs = sorted({lo + int(round(i * step)) for i in range(n_probes)})
    return [i for i in idxs if lo <= i <= hi]


def _check_monotonicity(fc: Dict[str, Any]) -> Tuple[bool, bool]:
    q_mono = True
    dd_mono = True
    q_keys = [f"{t:.2f}" for t in TAUS]
    for h_steps in HORIZONS:
        hk = f"h{h_steps}"
        h_obj = fc["horizons"][hk]
        qs = [float(h_obj["quantiles"][k]) for k in q_keys]
        if any(qs[i] > qs[i + 1] + 1e-6 for i in range(len(qs) - 1)):
            q_mono = False
        p2, p5, p10 = float(h_obj["p_drawdown"]["0.02"]), float(h_obj["p_drawdown"]["0.05"]), float(h_obj["p_drawdown"]["0.10"])
        if p2 + 1e-6 < p5 or p5 + 1e-6 < p10:
            dd_mono = False
    return q_mono, dd_mono


def evaluate_walkforward(
    bars: Dict[str, List[list]],
    client: ThamaraClient,
    assets: Sequence[str],
    max_probes: int,
    window_bars: int = 512,
) -> Dict[str, Any]:
    per_asset_budget = max(1, max_probes // max(len(assets), 1))
    horizon_max = max(HORIZONS)

    latencies_ms: List[float] = []
    hash_ok_count = 0
    q_mono_count = 0
    dd_mono_count = 0
    total_probes = 0
    by_asset: Dict[str, Dict[str, Any]] = {}

    per_h: Dict[str, Dict[str, Any]] = {
        f"h{h}": {
            "crps_th": [],
            "crps_ew": [],
            "hits_th": {f"{t:.2f}": [] for t in TAUS},
            "hits_ew": {f"{t:.2f}": [] for t in TAUS},
            "brier_th_2": [],
            "brier_ew_2": [],
            "dd2_obs": [],
            "brier_th_5": [],
            "brier_ew_5": [],
            "dd5_obs": [],
        }
        for h in HORIZONS
    }

    for sym in assets:
        rows = bars.get(sym) or []
        idxs = _select_probe_indices(len(rows), min(window_bars, max(len(rows) // 2, 64)), horizon_max, per_asset_budget)
        a_crps_th, a_crps_ew = [], []
        for idx in idxs:
            w = rows[max(0, idx - window_bars + 1):idx + 1]
            closes = [float(r[2]) for r in w]
            vols = [float(r[3]) if len(r) > 3 else 1.0 for r in w]

            t0 = time.perf_counter()
            fc = client.forecast(symbol=sym, kind="spot1h", closes=closes, volumes=vols)
            wall_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(round(wall_ms, 1))
            total_probes += 1

            if ThamaraClient.verify_hash(fc):
                hash_ok_count += 1
            qm, dm = _check_monotonicity(fc)
            if qm:
                q_mono_count += 1
            if dm:
                dd_mono_count += 1

            ew = causal_ewma_vol(closes)
            c0 = closes[-1]
            for h_steps in HORIZONS:
                hk = f"h{h_steps}"
                y = math.log(max(float(rows[idx + h_steps][2]), 1e-12) / max(c0, 1e-12))
                q_th = fc["horizons"][hk]["quantiles"]
                q_ew = ewma_quantiles(ew, h_steps)
                c_th = pinball_crps(q_th, y, h_steps)
                c_ew = pinball_crps(q_ew, y, h_steps)
                per_h[hk]["crps_th"].append(c_th)
                per_h[hk]["crps_ew"].append(c_ew)
                if h_steps == 64:
                    a_crps_th.append(c_th)
                    a_crps_ew.append(c_ew)

                for t in TAUS:
                    tk = f"{t:.2f}"
                    per_h[hk]["hits_th"][tk].append(1.0 if y <= float(q_th[tk]) else 0.0)
                    per_h[hk]["hits_ew"][tk].append(1.0 if y <= float(q_ew[tk]) else 0.0)

                min_c = min(float(rows[j][2]) for j in range(idx + 1, idx + h_steps + 1))
                dd = min_c / c0 - 1.0
                o2 = 1.0 if dd <= -0.02 else 0.0
                o5 = 1.0 if dd <= -0.05 else 0.0
                per_h[hk]["brier_th_2"].append((float(fc["horizons"][hk]["p_drawdown"]["0.02"]) - o2) ** 2)
                per_h[hk]["brier_ew_2"].append((ewma_dd_prob(ew, 0.02, h_steps) - o2) ** 2)
                per_h[hk]["dd2_obs"].append(o2)
                per_h[hk]["brier_th_5"].append((float(fc["horizons"][hk]["p_drawdown"]["0.05"]) - o5) ** 2)
                per_h[hk]["brier_ew_5"].append((ewma_dd_prob(ew, 0.05, h_steps) - o5) ** 2)
                per_h[hk]["dd5_obs"].append(o5)

        if a_crps_th:
            m_th, m_ew = statistics.fmean(a_crps_th), statistics.fmean(a_crps_ew)
            by_asset[sym] = {
                "n_probes": len(idxs),
                "h64_thamara_crps": round(m_th, 7),
                "h64_ewma_crps": round(m_ew, 7),
                "h64_crps_improvement_pct": round((1.0 - m_th / max(m_ew, 1e-12)) * 100.0, 2),
            }

    horizon_summary: Dict[str, Any] = {}
    pooled_th, pooled_ew = [], []
    for hk, st in per_h.items():
        if not st["crps_th"]:
            continue
        pooled_th.extend(st["crps_th"])
        pooled_ew.extend(st["crps_ew"])
        m_th, m_ew = statistics.fmean(st["crps_th"]), statistics.fmean(st["crps_ew"])
        mace_th = sum(abs(statistics.fmean(st["hits_th"][f"{t:.2f}"]) - t) for t in TAUS) / len(TAUS)
        mace_ew = sum(abs(statistics.fmean(st["hits_ew"][f"{t:.2f}"]) - t) for t in TAUS) / len(TAUS)
        cov90_th = statistics.fmean(st["hits_th"]["0.95"]) - statistics.fmean(st["hits_th"]["0.05"])
        cov90_ew = statistics.fmean(st["hits_ew"]["0.95"]) - statistics.fmean(st["hits_ew"]["0.05"])
        b2_th, b2_ew = statistics.fmean(st["brier_th_2"]), statistics.fmean(st["brier_ew_2"])
        b5_th, b5_ew = statistics.fmean(st["brier_th_5"]), statistics.fmean(st["brier_ew_5"])
        horizon_summary[hk] = {
            "n": len(st["crps_th"]),
            "thamara_crps": round(m_th, 7),
            "ewma_crps": round(m_ew, 7),
            "crps_improvement_pct": round((1.0 - m_th / max(m_ew, 1e-12)) * 100.0, 2),
            "thamara_mace": round(mace_th, 5),
            "ewma_mace": round(mace_ew, 5),
            "thamara_cov90": round(cov90_th, 4),
            "ewma_cov90": round(cov90_ew, 4),
            "dd2_base_rate": round(statistics.fmean(st["dd2_obs"]), 4),
            "thamara_dd2_brier": round(b2_th, 6),
            "ewma_dd2_brier": round(b2_ew, 6),
            "thamara_dd2_skill": brier_skill(b2_th, st["dd2_obs"]),
            "dd5_base_rate": round(statistics.fmean(st["dd5_obs"]), 4),
            "thamara_dd5_brier": round(b5_th, 6),
            "ewma_dd5_brier": round(b5_ew, 6),
        }

    lat_sorted = sorted(latencies_ms)
    p50 = lat_sorted[len(lat_sorted) // 2] if lat_sorted else 0.0
    p90 = lat_sorted[min(len(lat_sorted) - 1, int(0.9 * len(lat_sorted)))] if lat_sorted else 0.0
    pool_th = statistics.fmean(pooled_th) if pooled_th else 0.0
    pool_ew = statistics.fmean(pooled_ew) if pooled_ew else 0.0
    win_rate = (
        sum(1 for a, b in zip(pooled_th, pooled_ew) if a <= b) / len(pooled_th)
        if pooled_th else 0.0
    )

    return {
        "updated_utc": utc_now_iso(),
        "api_base_url": client.base_url,
        "assets": list(assets),
        "total_probes": total_probes,
        "integrity": {
            "forecast_hash_verified": f"{hash_ok_count}/{total_probes}",
            "quantile_monotone": f"{q_mono_count}/{total_probes}",
            "dd_threshold_monotone": f"{dd_mono_count}/{total_probes}",
            "all_passed": (total_probes > 0 and hash_ok_count == total_probes and q_mono_count == total_probes and dd_mono_count == total_probes),
        },
        "latency_ms": {"p50": p50, "p90": p90},
        "pooled": {
            "n_horizon_evals": len(pooled_th),
            "thamara_crps": round(pool_th, 7),
            "ewma_crps": round(pool_ew, 7),
            "crps_improvement_pct": round((1.0 - pool_th / max(pool_ew, 1e-12)) * 100.0, 2) if pool_ew else 0.0,
            "pair_win_rate": round(win_rate, 4),
        },
        "horizons": horizon_summary,
        "by_asset": by_asset,
    }


def render_benchmarks_readme(res: Dict[str, Any]) -> str:
    p = res["pooled"]
    integ = res["integrity"]
    lines = [
        "# Thamara Live Walk-Forward Verification Benchmarks (`Play #3`)",
        "",
        f"- **Updated (UTC):** `{res['updated_utc']}`",
        f"- **Live Endpoint:** `{res['api_base_url']}/v1/risk/forecast`",
        f"- **Probes:** `{res['total_probes']}` causal walk-forward windows across `{', '.join(res['assets'])}`",
        f"- **Integrity:** SHA-256 `forecast_hash` `{integ['forecast_hash_verified']}` · Quantile monotonicity `{integ['quantile_monotone']}` · Drawdown threshold monotonicity `{integ['dd_threshold_monotone']}`",
        f"- **HTTP Wall-Clock Latency:** p50 `{res['latency_ms']['p50']} ms` · p90 `{res['latency_ms']['p90']} ms`",
        f"- **Pooled CRPS:** Thamara **{p['thamara_crps']:.6f}** vs Causal EWMA **{p['ewma_crps']:.6f}** (`{p['crps_improvement_pct']:+.2f}%` improvement · pair win rate `{p['pair_win_rate']:.1%}`)",
        "",
        "## Horizon Breakdown (Strictly Out-of-Sample Public Bars)",
        "",
        "| Horizon | Probes | Thamara CRPS ↓ | EWMA CRPS ↓ | CRPS Diff | Thamara MACE ↓ | EWMA MACE ↓ | Cov90 (Ideal `90%`) | `≥2%` DD Brier (Th / EW) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h_steps in HORIZONS:
        hk = f"h{h_steps}"
        m = res.get("horizons", {}).get(hk)
        if not m:
            continue
        lines.append(
            f"| `{hk}` | {m['n']} | **{m['thamara_crps']:.6f}** | {m['ewma_crps']:.6f} | `{m['crps_improvement_pct']:+.2f}%` | "
            f"**{m['thamara_mace']:.4f}** | {m['ewma_mace']:.4f} | {m['thamara_cov90']:.1%} / {m['ewma_cov90']:.1%} | "
            f"{m['thamara_dd2_brier']:.5f} / {m['ewma_dd2_brier']:.5f} |"
        )
    lines.extend([
        "",
        "## Reproduce Independently (Zero Weights / Zero Private Code)",
        "",
        "```bash",
        "git clone https://github.com/sriharideveloper/thamara-mcp.git && cd thamara-mcp",
        "python scripts/verify_live_benchmarks.py",
        "```",
        "",
        "Each probe passes only the strictly causal trailing bar slice `[t-511 : t+1]` to `https://thamara.onrender.com/v1/risk/forecast`, verifies deterministic `forecast_hash`, and evaluates against realized `[t+1 ... t+64]` market bars fetched live from Alpaca's public data feed.",
        "",
    ])
    return "\n".join(lines)


def run_benchmark(
    out_dir: str,
    assets: Sequence[str] = DEFAULT_ASSETS,
    max_probes: Optional[int] = None,
    offline_path: Optional[str] = None,
    base_url: str = "https://thamara.onrender.com",
    client: Optional[ThamaraClient] = None,
) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    bars = json.load(open(offline_path, encoding="utf-8")) if offline_path else fetch_alpaca_crypto_bars(assets, days=30)
    if client is None:
        client, auth_mode = build_client(base_url=base_url, min_credits=9)
    else:
        auth_mode = "injected"

    if max_probes is None:
        if auth_mode.startswith("env_key:"):
            rem = int(auth_mode.split(":", 1)[1])
            max_probes = max(3, min(60, rem - 4))
        else:
            max_probes = 21

    res = evaluate_walkforward(bars, client, assets=assets, max_probes=max_probes)
    res["auth_mode"] = auth_mode
    if not res["integrity"]["all_passed"]:
        raise RuntimeError(f"Live API integrity check failed: {res['integrity']}")

    with open(os.path.join(out_dir, "latest.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=True)
    with open(os.path.join(out_dir, "history.jsonl"), "a", encoding="utf-8") as f:
        hist_row = {
            "updated_utc": res["updated_utc"],
            "total_probes": res["total_probes"],
            "pooled": res["pooled"],
            "latency_ms": res["latency_ms"],
        }
        f.write(json.dumps(hist_row, ensure_ascii=True) + "\n")
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(render_benchmarks_readme(res))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="Independent live walk-forward benchmark verification against thamara.onrender.com")
    ap.add_argument("--out", default=os.path.join(ROOT, "benchmarks"))
    ap.add_argument("--assets", default=",".join(DEFAULT_ASSETS))
    ap.add_argument("--max-probes", type=int, default=None)
    ap.add_argument("--offline", default=None, help="Local JSON bars path for offline tests")
    ap.add_argument("--base-url", default=os.environ.get("THAMARA_URL", "https://thamara.onrender.com"))
    args = ap.parse_args()

    assets = tuple(a.strip() for a in args.assets.split(",") if a.strip())
    res = run_benchmark(
        out_dir=args.out,
        assets=assets,
        max_probes=args.max_probes,
        offline_path=args.offline,
        base_url=args.base_url,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
