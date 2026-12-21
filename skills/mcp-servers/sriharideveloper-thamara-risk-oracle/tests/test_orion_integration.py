"""Rigorous unit, security, edge-case, and property-based tests for Orion Finance × skfolio kit."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORION_DIR = os.path.join(ROOT, "integrations", "orion-skfolio")
sys.path.insert(0, ORION_DIR)
sys.path.insert(0, os.path.join(ROOT, "sdk"))

import benchmark_vs_skfolio  # noqa: E402
from orion_risk_oracle import (  # noqa: E402
    ThamaraVaultRiskAdapter,
    apply_vault_circuit_breaker,
    commit_price_matrix,
    verify_attestation,
)


class _StubPortfolioClient:
    base_url = "https://thamara.onrender.com"
    api_key = "thm_eval_stub"

    def __init__(self, stress: bool = False, tamper_hash: bool = False, fail_times: int = 0, error_msg: str = "HTTP 503"):
        self.stress = stress
        self.tamper_hash = tamper_hash
        self.fail_times = fail_times
        self.error_msg = error_msg
        self.calls = 0

    def portfolio(self, assets, dd_throttle=0.22, dd_strength=1.5, max_weight=0.35, band=0.0):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError(self.error_msg)
        n = len(assets)
        w = {a["symbol"]: round(min(max_weight, 0.9 / n), 4) for a in assets}
        per_asset = {}
        for i, a in enumerate(assets):
            per_asset[a["symbol"]] = {
                "weight": w[a["symbol"]],
                "ewma_vol": 0.015,
                "cvar_95_daily": 0.032,
                "p_dd_h16": 0.80 if (self.stress and i == n - 1) else (0.52 if self.stress else 0.12),
            }
        core = {
            "model": "thamara-v14-s30m",
            "n_bars_aligned": min(len(a["closes"]) for a in assets),
            "cash_weight": round(max(0.0, 1.0 - sum(w.values())), 4),
            "weights": w,
            "assets": per_asset,
        }
        digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        core["forecast_hash"] = ("0" * 64) if self.tamper_hash else digest
        core["latency_ms"] = 18.4
        return core


def _panel(n: int = 180):
    t0 = dt.datetime(2026, 11, 1, 0, 0, tzinfo=dt.timezone.utc)
    bars = {}
    for sym, p0 in (("BTC/USD", 88000.0), ("ETH/USD", 3000.0), ("SOL/USD", 170.0)):
        px = p0
        rows = []
        for i in range(n):
            px = round(px * math.exp(0.003 * math.sin(i * 0.2)), 4)
            rows.append([(t0 + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:00"), px, px, 100.0, px * 0.99])
        bars[sym] = rows
    return bars


def test_orion_adapter_privacy_attestation_and_circuit_breaker():
    prices = {
        "SPY": [500.0 + i * 0.3 for i in range(80)],
        "TLT": [92.0 + math.sin(i * 0.2) for i in range(80)],
        "BTC": [60000.0 - i * 10.0 for i in range(80)],
    }
    adapter = ThamaraVaultRiskAdapter(
        client=_StubPortfolioClient(stress=True),
        max_weight=0.35,
        max_single_dd_prob=0.65,
        max_portfolio_dd_prob=0.45,
        stress_cash_floor=0.50,
    )
    adapter.fit(
        prices,
        vault_id="orion-dt-test",
        include_weights_in_public_receipt=False,
        commitment_salt="secret-orion-salt-01",
    )

    assert adapter.weights_["BTC"] == 0.0
    assert adapter.cash_weight_ >= 0.50 - 1e-6
    assert any("asset_dd_veto:BTC" in ev for ev in adapter.guardrail_events_)
    assert any("portfolio_stress_cash_floor" in ev for ev in adapter.guardrail_events_)

    att = adapter.last_attestation_
    assert att is not None and att["thamara_hash_verified"] is True and att["commitment_salted"] is True
    assert "weights" not in att and len(att["weights_sha256"]) == 64
    ok, msg = verify_attestation(att)
    assert ok, msg
    tampered = dict(att)
    tampered["vault_id"] = "evil-vault"
    ok_bad, _ = verify_attestation(tampered)
    assert not ok_bad
    blob = json.dumps(att)
    assert "60000.0" not in blob and "500.0" not in blob and "secret-orion-salt-01" not in blob


def test_veto_never_overridden_by_turnover_band():
    """Regression test: a crashed asset with small prior weight inside rebalance_band MUST stay 0.0."""
    w, cash, events = apply_vault_circuit_breaker(
        weights={"SPY": 0.30, "BTC": 0.25},
        cash_weight=0.45,
        per_asset_risk={"SPY": {"p_dd_h16": 0.10}, "BTC": {"p_dd_h16": 0.85}},
        prev_weights={"SPY": 0.30, "BTC": 0.015},
        rebalance_band=0.02,
        max_single_dd_prob=0.65,
    )
    assert w["BTC"] == 0.0
    assert w["SPY"] == 0.30
    assert cash == 0.70
    assert any("asset_dd_veto:BTC" in e for e in events)


def test_salted_commitments_prevent_rainbow_table_guessing():
    a = [{"symbol": "SPY", "kind": "eq1d", "closes": [100.0, 101.0, 102.0]}]
    a_vol = [{"symbol": "SPY", "kind": "eq1d", "closes": [100.0, 101.0, 102.0], "volumes": [10.0, 20.0, 30.0]}]
    h_plain = commit_price_matrix(a)
    h_s1 = commit_price_matrix(a, salt="nonce-alpha")
    h_s2 = commit_price_matrix(a, salt="nonce-beta")
    h_vol = commit_price_matrix(a_vol)
    assert len({h_plain, h_s1, h_s2, h_vol}) == 4
    assert commit_price_matrix(a, salt="nonce-alpha") == h_s1


def test_strict_input_validation_rejects_bad_matrices():
    adapter = ThamaraVaultRiskAdapter(client=_StubPortfolioClient())
    good = [100.0 + i * 0.1 for i in range(70)]
    bad_cases = [
        {"ONLY_ONE": good},
        {"A": [100.0] * 40, "B": [100.0] * 40},
        {"A": [float("nan")] * 70, "B": good},
        {"A": [float("inf")] * 70, "B": good},
        {"A": [0.0] * 70, "B": good},
        {"A": [-5.0] * 70, "B": good},
    ]
    for bc in bad_cases:
        with pytest.raises(ValueError):
            adapter.fit(bc)
    with pytest.raises(ValueError):
        adapter.fit({"A": good, "B": good}, volumes={"A": [1.0] * 10})
    with pytest.raises(ValueError):
        adapter.fit({"A": good, "B": good}, volumes={"A": [-1.0] * 70})


def test_pandas_dataframe_numpy_and_sklearn_estimator_api():
    np = pytest.importorskip("numpy")
    pd = pytest.importorskip("pandas")

    df = pd.DataFrame({
        "SPY": [500.0 + i * 0.4 for i in range(80)],
        "TLT": [92.0 + math.sin(i * 0.2) for i in range(80)],
        "GLD": [210.0 + i * 0.2 for i in range(80)],
    })
    adapter = ThamaraVaultRiskAdapter(client=_StubPortfolioClient(), max_weight=0.35)
    assert "max_weight" in adapter.get_params()
    adapter.set_params(max_weight=0.30)
    res = adapter.transform(df, vault_id="orion-df")
    assert set(res["weights"]) == {"SPY", "TLT", "GLD"}
    assert all(w <= 0.30 + 1e-6 for w in res["weights"].values())
    ok, _ = verify_attestation(res["attestation"])
    assert ok

    arr = np.column_stack([df["SPY"].values, df["TLT"].values, df["GLD"].values])
    pred_w = adapter.predict(arr, asset_names=["SPY", "TLT", "GLD"])
    assert set(pred_w) == {"SPY", "TLT", "GLD"}


def test_transient_retry_tamper_rejection_and_fail_closed():
    prices = {"A": [100.0 + i for i in range(70)], "B": [50.0 + i for i in range(70)]}

    # Transient HTTP 503 recovers cleanly on retry
    flaky = _StubPortfolioClient(fail_times=1, error_msg="HTTP 503: cold start")
    ad_retry = ThamaraVaultRiskAdapter(client=flaky, retries=2, retry_backoff_s=0.01)
    ad_retry.fit(prices)
    assert flaky.calls == 2 and ad_retry.last_attestation_ is not None

    # Tampered forecast_hash MUST raise by default
    ad_bad = ThamaraVaultRiskAdapter(client=_StubPortfolioClient(tamper_hash=True))
    with pytest.raises(RuntimeError, match="forecast_hash"):
        ad_bad.fit(prices)

    # fail_closed_to_cash=True forces 100% cash on tampered hash or outage
    ad_safe = ThamaraVaultRiskAdapter(client=_StubPortfolioClient(tamper_hash=True), fail_closed_to_cash=True)
    ad_safe.fit(prices)
    assert ad_safe.cash_weight_ == 1.0 and all(w == 0.0 for w in ad_safe.weights_.values())
    assert ad_safe.guardrail_events_ and "fail_closed_to_cash" in ad_safe.guardrail_events_[0]


def test_fuzz_circuit_breaker_invariants_100_random_portfolios():
    rng = random.Random(20261220)
    for _ in range(100):
        n = rng.randint(2, 16)
        syms = [f"A{i}" for i in range(n)]
        weights = {s: rng.uniform(-0.1, 0.8) for s in syms}
        per_asset = {s: {"p_dd_h16": rng.uniform(0.0, 1.0)} for s in syms}
        prev = {s: rng.uniform(0.0, 0.5) for s in syms}
        max_w = rng.uniform(0.1, 1.0)
        dd_cap = rng.uniform(0.2, 0.9)
        cash_in = rng.uniform(0.0, 0.8)
        stress_floor = rng.uniform(0.3, 0.9)
        w, cash, _ = apply_vault_circuit_breaker(
            weights,
            cash_in,
            per_asset,
            max_weight=max_w,
            max_single_dd_prob=dd_cap,
            stress_cash_floor=stress_floor,
            prev_weights=prev,
            rebalance_band=0.05,
        )
        assert all(0.0 <= v <= max_w + 1e-6 for v in w.values())
        assert all(w[s] == 0.0 for s in syms if per_asset[s]["p_dd_h16"] >= dd_cap)
        assert 0.0 <= cash <= 1.0
        assert abs(sum(w.values()) + cash - 1.0) <= 1e-4


def test_orion_walkforward_benchmark_runs_cleanly_with_min_cvar_lp():
    res = benchmark_vs_skfolio.run_benchmark(
        _panel(n=180),
        symbols=("BTC/USD", "ETH/USD", "SOL/USD"),
        window=80,
        step_bars=16,
        max_steps=4,
        client=_StubPortfolioClient(stress=False),
    )
    assert res["n_rebalances"] == 4
    assert {"thamara_vault", "equal_weight", "inv_vol"} <= set(res["results"])
    assert "hist_min_cvar_lp" in res["results"]
    assert res["last_attestation"]["thamara_hash_verified"] is True
    ok, _ = verify_attestation(res["last_attestation"])
    assert ok
    for st in res["results"].values():
        assert {"cum_return_pct", "max_drawdown_pct", "cvar_95_step_pct", "sharpe_ann", "sortino_ann", "avg_cash_pct"} <= set(st)


def test_stale_cached_key_refreshes_once_but_explicit_key_never_overridden(monkeypatch, tmp_path):
    import orion_risk_oracle

    cache = tmp_path / "trial_key"
    cache.write_text("thm_stale_cached_key", encoding="utf-8")
    monkeypatch.setenv("THAMARA_KEY_CACHE", str(cache))
    monkeypatch.delenv("THAMARA_API_KEY", raising=False)

    real_verify_hash = orion_risk_oracle.ThamaraClient.verify_hash

    class _AuthStubClient(_StubPortfolioClient):
        verify_hash = staticmethod(real_verify_hash)

        def __init__(self, api_key=None, base_url="", timeout=60.0):
            super().__init__()
            self.api_key = api_key
            self.minted = 0

        def mint_trial(self):
            self.minted += 1
            self.api_key = "thm_fresh_after_401"
            return {"api_key": self.api_key, "credits_remaining": 25}

        def portfolio(self, assets, dd_throttle=0.22, dd_strength=1.5, max_weight=0.35, band=0.0):
            if self.api_key in ("thm_stale_cached_key", "thm_explicit_bad"):
                raise RuntimeError("HTTP 401: Invalid API key")
            return super().portfolio(assets, dd_throttle, dd_strength, max_weight, band)

    monkeypatch.setattr(orion_risk_oracle, "ThamaraClient", _AuthStubClient)
    prices = {"A": [100.0 + i for i in range(70)], "B": [50.0 + i for i in range(70)]}

    # Cached stale key auto-clears and refreshes once even when retries=0
    ad_cached = ThamaraVaultRiskAdapter(retries=0)
    ad_cached.fit(prices)
    assert ad_cached.client.minted == 1
    assert cache.read_text(encoding="utf-8").strip() == "thm_fresh_after_401"

    # Explicit api_key must raise HTTP 401 and NOT silently swap to a trial key
    ad_explicit = ThamaraVaultRiskAdapter(api_key="thm_explicit_bad", retries=0)
    with pytest.raises(RuntimeError, match="HTTP 401"):
        ad_explicit.fit(prices)
    assert ad_explicit.client.minted == 0
