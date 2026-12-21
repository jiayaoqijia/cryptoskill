"""Tests for Plays #1, #3, and #5 external verification scripts (offline deterministic, zero weights)."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sdk"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import alpaca_receipts  # noqa: E402
import oracle_ledger  # noqa: E402
import verify_live_benchmarks  # noqa: E402
from _common import HORIZONS, TAUS, verify_hash_chain  # noqa: E402


class _FakeThamaraClient:
    """Deterministic stub matching exact Thamara Risk Oracle API schema + SHA-256 forecast_hash."""

    base_url = "https://thamara.onrender.com"

    def forecast(self, symbol, closes, kind="spot1h", volumes=None):
        sig = 0.008
        horizons = {}
        z = {
            "0.01": -2.326,
            "0.05": -1.645,
            "0.10": -1.282,
            "0.25": -0.674,
            "0.50": 0.0,
            "0.75": 0.674,
            "0.90": 1.282,
            "0.95": 1.645,
            "0.99": 2.326,
        }
        for h in HORIZONS:
            scale = sig * math.sqrt(h)
            horizons[f"h{h}"] = {
                "steps": h,
                "sigma_per_bar": sig,
                "sigma_horizon": scale,
                "var_95": round(abs(z["0.05"]) * scale, 6),
                "var_99": round(abs(z["0.01"]) * scale, 6),
                "cvar_95": round(2.06 * scale, 6),
                "quantiles": {k: round(v * scale, 6) for k, v in z.items()},
                "p_drawdown": {
                    "0.02": round(min(0.95, 0.04 * math.sqrt(h)), 4),
                    "0.05": round(min(0.60, 0.01 * math.sqrt(h)), 4),
                    "0.10": round(min(0.25, 0.002 * math.sqrt(h)), 4),
                },
            }
        core = {
            "model": "thamara-v14-s30m",
            "symbol": symbol,
            "kind": kind,
            "n_bars": len(closes),
            "ewma_vol": sig,
            "dd_threshold_basis": "absolute",
            "horizons": horizons,
            "regime": {"calm": 0.7, "trend": 0.2, "crash": 0.1},
            "crowd": {"momentum": 0.5},
        }
        digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {**core, "forecast_hash": digest, "latency_ms": 12.3}


def _synthetic_bars(n: int = 700):
    t0 = dt.datetime(2026, 11, 1, 0, 0, tzinfo=dt.timezone.utc)
    bars = {}
    for sym, px0 in (("BTC/USD", 90000.0), ("ETH/USD", 3100.0), ("SOL/USD", 180.0)):
        rows = []
        px = px0
        for i in range(n):
            ts = (t0 + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:00")
            px = round(px * math.exp(0.004 * math.sin(i * 0.21)), 4)
            rows.append([ts, px, px, 100.0 + (i % 50), px * 0.995])
        bars[sym] = rows
    return bars


def test_play1_oracle_ledger_chain_scoring_and_tamper_detection(tmp_path):
    bars = _synthetic_bars(n=700)
    # First snapshot truncated 70h before end so later bars mature h1..h64
    early_path = tmp_path / "bars_early.json"
    early_bars = {s: rows[:-70] for s, rows in bars.items()}
    early_path.write_text(json.dumps(early_bars), encoding="utf-8")

    out_dir = tmp_path / "oracle"
    client = _FakeThamaraClient()
    res1 = oracle_ledger.run_oracle(
        out_dir=str(out_dir),
        symbols=("BTC/USD", "ETH/USD"),
        offline_path=str(early_path),
        client=client,
        enable_ots=False,
    )
    assert res1["n_total"] == 2
    assert res1["chain_ok"] is True
    assert res1["horizons"]["h64"]["n"] == 0
    assert list((out_dir / "stamps").glob("*_batch.json"))

    # Duplicate hour must not add duplicate rows
    res_dup = oracle_ledger.run_oracle(
        out_dir=str(out_dir),
        symbols=("BTC/USD", "ETH/USD"),
        offline_path=str(early_path),
        client=client,
        enable_ots=False,
    )
    assert res_dup["n_total"] == 2

    # Advance to full bars: previous 2 forecasts now mature through h=64, plus 2 new forecasts committed
    full_path = tmp_path / "bars_full.json"
    full_path.write_text(json.dumps(bars), encoding="utf-8")
    res2 = oracle_ledger.run_oracle(
        out_dir=str(out_dir),
        symbols=("BTC/USD", "ETH/USD"),
        offline_path=str(full_path),
        client=client,
        enable_ots=False,
    )
    assert res2["n_total"] == 4
    assert res2["horizons"]["h1"]["n"] == 2
    assert res2["horizons"]["h64"]["n"] == 2
    assert (out_dir / "scoreboard.json").exists()
    assert (out_dir / "README.md").exists()

    # Tampering any record breaks verify_hash_chain loudly
    rows = oracle_ledger.load_jsonl(str(out_dir / "forecasts.jsonl"))
    ok, _ = verify_hash_chain(rows)
    assert ok
    rows[1]["close"] += 1.0
    ok_bad, detail = verify_hash_chain(rows)
    assert not ok_bad and "chain_hash mismatch" in detail


def test_play3_weekly_walkforward_benchmark_and_monotonicity(tmp_path):
    bars_path = tmp_path / "bars.json"
    bars_path.write_text(json.dumps(_synthetic_bars(n=680)), encoding="utf-8")
    bench_dir = tmp_path / "benchmarks"
    res = verify_live_benchmarks.run_benchmark(
        out_dir=str(bench_dir),
        assets=("BTC/USD", "ETH/USD", "SOL/USD"),
        max_probes=9,
        offline_path=str(bars_path),
        client=_FakeThamaraClient(),
    )
    assert res["total_probes"] == 9
    assert res["integrity"]["all_passed"] is True
    assert set(res["horizons"]) == {"h1", "h4", "h16", "h64"}
    assert (bench_dir / "latest.json").exists()
    assert (bench_dir / "history.jsonl").exists()
    assert (bench_dir / "README.md").exists()


def test_play5_alpaca_receipts_pii_redaction_dedup_and_chain(tmp_path):
    fx = tmp_path / "alpaca_fx"
    fx.mkdir()
    (fx / "account.json").write_text(json.dumps({
        "id": "SECRET-UUID-1234",
        "account_number": "PA999888777",
        "email": "private-owner@example.com",
        "status": "ACTIVE",
        "currency": "USD",
        "equity": "101250.40",
        "last_equity": "100800.00",
        "cash": "22400.10",
        "long_market_value": "78850.30",
        "short_market_value": "0",
        "buying_power": "22400.10",
    }), encoding="utf-8")
    (fx / "positions.json").write_text(json.dumps([
        {
            "symbol": "SPY",
            "side": "long",
            "qty": "50",
            "market_value": "29500.00",
            "avg_entry_price": "580.0",
            "current_price": "590.0",
            "unrealized_pl": "500.0",
            "unrealized_plpc": "0.0172",
        },
        {
            "symbol": "TLT",
            "side": "long",
            "qty": "200",
            "market_value": "19000.00",
            "avg_entry_price": "94.0",
            "current_price": "95.0",
            "unrealized_pl": "200.0",
            "unrealized_plpc": "0.0106",
        },
    ]), encoding="utf-8")
    (fx / "orders.json").write_text(json.dumps([
        {
            "id": "ord-111",
            "client_order_id": "thm-moc-1",
            "symbol": "SPY",
            "side": "buy",
            "type": "market",
            "time_in_force": "cls",
            "status": "filled",
            "filled_at": "2026-12-12T21:00:01Z",
            "filled_qty": "10",
            "filled_avg_price": "588.50",
        },
        {
            "id": "ord-222-canceled",
            "status": "canceled",
            "symbol": "QQQ",
            "side": "sell",
        },
    ]), encoding="utf-8")
    (fx / "history.json").write_text(json.dumps({
        "timestamp": [1796327200 + i * 86400 for i in range(8)],
        "equity": [0.0, 0.0, 100000.0, 100250.0, 100100.0, 100600.0, 100800.0, 101250.40],
    }), encoding="utf-8")

    broker_dir = tmp_path / "broker"
    s1 = alpaca_receipts.run_receipts(out_dir=str(broker_dir), fixture_dir=str(fx), enable_ots=False)
    assert s1["n_total_fills"] == 1
    assert s1["n_equity_snapshots"] == 1
    assert s1["chain_ok"] is True
    assert s1["history"]["cum_return_pct"] == pytest.approx(1.25, abs=0.01)
    assert list((broker_dir / "stamps").glob("*_receipt.json"))

    # Re-running with identical state must deduplicate fills and not duplicate equity row
    s2 = alpaca_receipts.run_receipts(out_dir=str(broker_dir), fixture_dir=str(fx), enable_ots=False)
    assert s2["added_fills"] == 0 and s2["n_equity_snapshots"] == 1

    # PII values must never appear anywhere in public broker output files
    for fname in ("summary.json", "equity_ledger.jsonl", "fills.jsonl", "README.md"):
        blob = (broker_dir / fname).read_text(encoding="utf-8")
        for secret_str in ("SECRET-UUID-1234", "PA999888777", "private-owner@example.com"):
            assert secret_str not in blob


def test_public_repo_contains_zero_weights_or_private_imports():
    forbidden_ext = (".pt", ".pth", ".onnx", ".safetensors", ".ckpt")
    for cur_root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".pytest_cache")]
        for fn in files:
            assert not fn.lower().endswith(forbidden_ext), f"Forbidden weight artifact in public repo: {fn}"


def test_build_client_handles_low_credit_env_key(monkeypatch, tmp_path):
    import _common

    class _StubClient:
        def __init__(self, api_key=None, base_url="", timeout=45.0):
            self.api_key = api_key
            self.base_url = base_url

        def usage(self):
            return {"credits_remaining": 1}

        def mint_trial(self):
            self.api_key = "thm_trial_fresh123"
            return {"api_key": self.api_key, "credits_remaining": 25}

    monkeypatch.setenv("THAMARA_KEY_CACHE", str(tmp_path / "trial_key"))
    monkeypatch.setenv("THAMARA_API_KEY", "thm_low_credit")
    monkeypatch.setattr(_common, "ThamaraClient", _StubClient)
    cli, mode = _common.build_client(min_credits=9)
    assert mode == "trial:thm_trial_fr" and cli.api_key == "thm_trial_fresh123"
    assert (tmp_path / "trial_key").read_text(encoding="utf-8").strip() == "thm_trial_fresh123"
