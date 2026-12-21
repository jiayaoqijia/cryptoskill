"""Zero-weights API-only adapter for AutoGluon fev-bench (https://github.com/autogluon/fev).

Wraps the live Thamara Risk Oracle endpoint (`POST /v1/risk/forecast`) without exposing private weights.
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional, Sequence

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from gift_eval_adapter import ThamaraGiftEvalPredictor  # noqa: E402


class ThamaraFevModel:
    """API-only wrapper matching `fev` task prediction dictionary outputs."""

    name = "thamara-v18-s30m"
    is_closed_api = True

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://thamara.onrender.com",
        kind: str = "eq1d",
        client: Any = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("THAMARA_API_KEY")
        self.base_url = base_url
        self.kind = kind
        self.client = client

    def predict(
        self,
        past_targets: Sequence[Sequence[float]],
        horizon: int = 16,
        quantile_levels: Sequence[float] = (0.10, 0.25, 0.50, 0.75, 0.90),
        item_ids: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        predictor = ThamaraGiftEvalPredictor(
            api_key=self.api_key,
            base_url=self.base_url,
            kind=self.kind,
            prediction_length=horizon,
            quantile_levels=quantile_levels,
            client=self.client,
        )
        out: List[Dict[str, Any]] = []
        for idx, series in enumerate(past_targets):
            sym = item_ids[idx] if item_ids is not None else f"SERIES_{idx}"
            res = predictor.predict_series(series, symbol=sym)
            pq = res["price_quantiles"]
            row: Dict[str, Any] = {
                "predictions": pq.get("0.50") or next(iter(pq.values())),
                "forecast_hash": res["forecast_hash"],
            }
            for qk, qvals in pq.items():
                row[qk] = qvals
            out.append(row)
        return out
