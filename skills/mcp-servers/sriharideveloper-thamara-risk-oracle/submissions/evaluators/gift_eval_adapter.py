"""Zero-weights API-only adapter for Salesforce GIFT-Eval (https://github.com/SalesforceAIResearch/gift-eval).

Calls the live Thamara Risk Oracle HTTP API (`POST /v1/risk/forecast`) and translates calibrated
return quantiles (p01..p99 at horizons 1, 4, 16, 64) into price-level quantile forecasts.
No private model weights or training source code are required or exposed.

Usage:
    export THAMARA_API_KEY="thm_..."
    python gift_eval_adapter.py --demo
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.join(_ROOT, "sdk") not in sys.path:
    sys.path.insert(0, os.path.join(_ROOT, "sdk"))

from thamara import ThamaraClient  # noqa: E402

QUANTILES: Tuple[float, ...] = (0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99)
HORIZONS: Tuple[int, ...] = (1, 4, 16, 64)


def _interp_log_return_quantile(
    q_by_h: Mapping[int, Mapping[str, float]],
    step: int,
    tau_key: str,
) -> float:
    """Smooth sqrt-time interpolation between Thamara's calibrated native horizons (1, 4, 16, 64)."""
    if step in q_by_h:
        return float(q_by_h[step][tau_key])
    s = max(1.0, float(step))
    if s <= HORIZONS[0]:
        return float(q_by_h[HORIZONS[0]][tau_key]) * math.sqrt(s / HORIZONS[0])
    if s >= HORIZONS[-1]:
        return float(q_by_h[HORIZONS[-1]][tau_key]) * math.sqrt(s / HORIZONS[-1])
    for lo, hi in zip(HORIZONS, HORIZONS[1:]):
        if lo <= s <= hi:
            w = (math.sqrt(s) - math.sqrt(lo)) / (math.sqrt(hi) - math.sqrt(lo))
            return (1.0 - w) * float(q_by_h[lo][tau_key]) + w * float(q_by_h[hi][tau_key])
    return float(q_by_h[HORIZONS[-1]][tau_key])


def price_quantile_matrix(
    api_resp: Mapping[str, Any],
    last_close: float,
    prediction_length: int,
    quantile_levels: Sequence[float] = (0.10, 0.25, 0.50, 0.75, 0.90),
) -> Dict[str, List[float]]:
    """Convert Thamara log-return quantiles into monotonic price-level trajectories [H]."""
    q_by_h: Dict[int, Mapping[str, float]] = {}
    raw_q = api_resp.get("quantiles", {})
    for h in HORIZONS:
        node = raw_q.get(f"h{h}") or raw_q.get(str(h))
        if node is not None:
            q_by_h[h] = node
    if not q_by_h:
        raise ValueError("API response missing `quantiles` horizons h1/h4/h16/h64")

    # Map requested quantile levels to nearest calibrated API quantile key
    keys: List[tuple[float, str]] = []
    for tau in quantile_levels:
        nearest = min(QUANTILES, key=lambda t: abs(t - float(tau)))
        keys.append((float(tau), f"{nearest:.2f}"))

    out: Dict[str, List[float]] = {f"{t:.2f}": [] for t, _ in keys}
    for step in range(1, int(prediction_length) + 1):
        vals: List[float] = []
        for _, tk in keys:
            log_r = _interp_log_return_quantile(q_by_h, step, tk)
            vals.append(last_close * math.exp(max(-10.0, min(10.0, log_r))))
        # Enforce non-crossing quantiles per step
        for i in range(1, len(vals)):
            if vals[i] < vals[i - 1]:
                vals[i] = vals[i - 1]
        for (t, _), v in zip(keys, vals):
            out[f"{t:.2f}"].append(round(v, 8))
    return out


class ThamaraGiftEvalPredictor:
    """Drop-in API-backed predictor compatible with GluonTS / GIFT-Eval dataset iterators."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://thamara.onrender.com",
        kind: str = "eq1d",
        prediction_length: int = 16,
        quantile_levels: Sequence[float] = (0.10, 0.25, 0.50, 0.75, 0.90),
        client: Optional[ThamaraClient] = None,
    ) -> None:
        self.kind = kind
        self.prediction_length = int(prediction_length)
        self.quantile_levels = tuple(float(q) for q in quantile_levels)
        self.client = client or ThamaraClient(
            api_key=api_key or os.environ.get("THAMARA_API_KEY"),
            base_url=base_url,
            timeout=60.0,
        )

    def predict_series(
        self,
        closes: Sequence[float],
        volumes: Optional[Sequence[float]] = None,
        symbol: str = "SERIES",
    ) -> Dict[str, Any]:
        clean = [float(x) for x in closes if math.isfinite(float(x)) and float(x) > 0.0]
        if len(clean) < 30:
            raise ValueError(f"Thamara requires >= 30 strictly positive closes (got {len(clean)})")
        clean = clean[-4000:]
        vols = [max(0.0, float(v)) for v in volumes[-len(clean):]] if volumes is not None else None
        resp = self.client.forecast(closes=clean, symbol=symbol, kind=self.kind, volumes=vols)
        if not ThamaraClient.verify_hash(dict(resp)):
            raise RuntimeError("Thamara forecast_hash verification failed")
        q_mat = price_quantile_matrix(resp, clean[-1], self.prediction_length, self.quantile_levels)
        return {
            "model": resp.get("model", "thamara-v18-s30m"),
            "symbol": symbol,
            "kind": self.kind,
            "prediction_length": self.prediction_length,
            "forecast_hash": resp.get("forecast_hash"),
            "price_quantiles": q_mat,
        }

    def predict_gluonts(self, dataset: Any):
        """Yield GluonTS QuantileForecast objects when `gluonts` is installed."""
        import numpy as np
        from gluonts.model.forecast import QuantileForecast

        for entry in dataset:
            target = entry["target"]
            if getattr(target, "ndim", 1) > 1:
                target = target[0]
            res = self.predict_series(target, symbol=str(entry.get("item_id", "SERIES")))
            keys = [f"{q:.2f}" for q in self.quantile_levels]
            arr = np.asarray([res["price_quantiles"][k] for k in keys], dtype=np.float32)
            start = entry["start"] + len(target)
            yield QuantileForecast(
                forecast_arrays=arr,
                start_date=start,
                forecast_keys=keys,
                item_id=entry.get("item_id"),
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="GIFT-Eval API-only adapter for Thamara Risk Oracle")
    parser.add_argument("--demo", action="store_true", help="Emit sample config & dry-check schema")
    args = parser.parse_args()
    cfg_path = os.path.join(os.path.dirname(__file__), "gift_eval_config.json")
    print(json.dumps(json.load(open(cfg_path, encoding="utf-8")), indent=2))
    if args.demo:
        print("\nSet THAMARA_API_KEY and call ThamaraGiftEvalPredictor.predict_gluonts(dataset).")


if __name__ == "__main__":
    main()
