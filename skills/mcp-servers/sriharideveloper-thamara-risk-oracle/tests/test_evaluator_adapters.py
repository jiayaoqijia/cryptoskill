"""Offline unit tests for public API-only independent evaluator adapters."""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL_DIR = os.path.join(ROOT, "submissions", "evaluators")
sys.path.insert(0, EVAL_DIR)
sys.path.insert(0, os.path.join(ROOT, "sdk"))

import hashlib  # noqa: E402
from fev_bench_adapter import ThamaraFevModel  # noqa: E402
from gift_eval_adapter import ThamaraGiftEvalPredictor, price_quantile_matrix  # noqa: E402


class _StubForecastClient:
    def forecast(self, closes, symbol="SERIES", kind="eq1d", volumes=None):
        core = {
            "model": "thamara-v18-s30m",
            "symbol": symbol,
            "kind": kind,
            "quantiles": {
                "h1": {"0.01": -0.04, "0.05": -0.025, "0.10": -0.018, "0.25": -0.009, "0.50": 0.0, "0.75": 0.009, "0.90": 0.018, "0.95": 0.025, "0.99": 0.04},
                "h4": {"0.01": -0.08, "0.05": -0.050, "0.10": -0.036, "0.25": -0.018, "0.50": 0.0, "0.75": 0.018, "0.90": 0.036, "0.95": 0.050, "0.99": 0.08},
                "h16": {"0.01": -0.16, "0.05": -0.100, "0.10": -0.072, "0.25": -0.036, "0.50": 0.0, "0.75": 0.036, "0.90": 0.072, "0.95": 0.100, "0.99": 0.16},
                "h64": {"0.01": -0.32, "0.05": -0.200, "0.10": -0.144, "0.25": -0.072, "0.50": 0.0, "0.75": 0.072, "0.90": 0.144, "0.95": 0.200, "0.99": 0.32},
            },
        }
        core["forecast_hash"] = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return core


def test_gift_eval_adapter_monotonic_prices_and_config():
    cfg = json.load(open(os.path.join(EVAL_DIR, "gift_eval_config.json"), encoding="utf-8"))
    assert cfg["model"] == "thamara-v18-s30m" and cfg["model_type"] == "zero-shot" and cfg["proprietary_api_only"] is True

    pred = ThamaraGiftEvalPredictor(client=_StubForecastClient(), prediction_length=12)
    closes = [100.0 + i * 0.2 for i in range(60)]
    res = pred.predict_series(closes, symbol="SPY")
    pq = res["price_quantiles"]
    assert set(pq) == {"0.10", "0.25", "0.50", "0.75", "0.90"}
    assert all(len(v) == 12 for v in pq.values())
    for step in range(12):
        assert pq["0.10"][step] <= pq["0.25"][step] <= pq["0.50"][step] <= pq["0.75"][step] <= pq["0.90"][step]


def test_fev_bench_adapter_predicts_all_series():
    mdl = ThamaraFevModel(client=_StubForecastClient())
    series = [[50.0 + i * 0.1 for i in range(45)], [200.0 + i * 0.3 for i in range(45)]]
    rows = mdl.predict(series, horizon=8, item_ids=["A", "B"])
    assert len(rows) == 2
    assert len(rows[0]["predictions"]) == 8 and len(rows[1]["0.10"]) == 8
    assert rows[0]["forecast_hash"]
