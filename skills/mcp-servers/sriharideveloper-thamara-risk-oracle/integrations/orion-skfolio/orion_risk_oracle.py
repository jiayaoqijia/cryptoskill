"""Orion Finance × skfolio-compatible Sandbox Adapter for Thamara Risk Oracle.

Zero required dependencies beyond Python 3.9+ stdlib (compatible with pandas DataFrames,
numpy arrays, dicts, and scikit-learn / skfolio fit-predict-transform workflows).

Designed for institutional onchain vaults that need:
  1. Calibrated forward tail-loss (CVaR 95), drawdown odds (P_dd_h16), and cash-throttled weights.
  2. Privacy-preserving, salted SHA-256 verifiable rebalance attestations (zero raw prices leaked).
  3. Fail-closed crash circuit-breakers before smart-contract vault execution.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import hmac
import json
import math
import os
import sys
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.join(_ROOT, "sdk") not in sys.path:
    sys.path.insert(0, os.path.join(_ROOT, "sdk"))

from thamara import ThamaraClient  # noqa: E402

_TRANSIENT_MARKERS = ("HTTP 502", "HTTP 503", "HTTP 504", "timed out", "Temporary failure", "RemoteDisconnected")


def _canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _trial_cache_path() -> str:
    return os.environ.get("THAMARA_KEY_CACHE") or os.path.join(os.path.expanduser("~"), ".thamara", "trial_key")


def _load_cached_key() -> Optional[str]:
    p = _trial_cache_path()
    try:
        if os.path.exists(p):
            val = open(p, encoding="utf-8").read().strip()
            return val or None
    except OSError:
        pass
    return None


def _save_cached_key(key: str) -> None:
    p = _trial_cache_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(key.strip())
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    except OSError:
        pass


def _clear_cached_key() -> None:
    p = _trial_cache_path()
    try:
        if os.path.exists(p):
            os.remove(p)
    except OSError:
        pass


def _validate_series(symbol: str, closes: Sequence[float], volumes: Optional[Sequence[float]] = None) -> Tuple[List[float], Optional[List[float]]]:
    if not symbol or not str(symbol).strip():
        raise ValueError("Asset symbol must be a non-empty string")
    cs: List[float] = []
    for i, x in enumerate(closes):
        fx = float(x)
        if not math.isfinite(fx) or fx <= 0.0:
            raise ValueError(f"{symbol}: closes[{i}]={x!r} must be finite and strictly positive")
        cs.append(fx)
    if len(cs) < 60:
        raise ValueError(f"{symbol}: need >= 60 bars for /v1/risk/portfolio (got {len(cs)})")
    if len(cs) > 4000:
        cs = cs[-4000:]
    vs: Optional[List[float]] = None
    if volumes is not None:
        raw_v = [float(v) for v in volumes]
        if len(raw_v) != len(closes):
            raise ValueError(f"{symbol}: volumes length ({len(raw_v)}) must match closes length ({len(closes)})")
        for i, fv in enumerate(raw_v):
            if not math.isfinite(fv) or fv < 0.0:
                raise ValueError(f"{symbol}: volumes[{i}]={fv!r} must be finite and non-negative")
        vs = raw_v[-len(cs):]
    return cs, vs


def commit_price_matrix(assets: Sequence[Mapping[str, Any]], *, salt: Optional[str] = None) -> str:
    """Compute a privacy-preserving SHA-256 commitment of input asset series (closes + optional volumes).

    Pass a secret `salt` (e.g. random 128-bit hex nonce stored privately offchain) to prevent
    rainbow-table / brute-force recovery of public asset price histories from the commitment.
    """
    payload: List[Dict[str, Any]] = []
    for a in assets:
        entry: Dict[str, Any] = {
            "symbol": str(a["symbol"]),
            "kind": str(a.get("kind", "eq1d")),
            "n_bars": len(a["closes"]),
            "closes_sha256": _sha256_hex(_canonical_json([round(float(x), 8) for x in a["closes"]])),
        }
        if a.get("volumes") is not None:
            entry["volumes_sha256"] = _sha256_hex(_canonical_json([round(float(v), 8) for v in a["volumes"]]))
        payload.append(entry)
    raw = _canonical_json(payload)
    if salt:
        return hmac.new(salt.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return _sha256_hex(raw)


def apply_vault_circuit_breaker(
    weights: Mapping[str, float],
    cash_weight: float,
    per_asset_risk: Mapping[str, Mapping[str, float]],
    *,
    max_single_dd_prob: float = 0.65,
    max_portfolio_dd_prob: float = 0.45,
    max_weight: float = 0.35,
    stress_cash_floor: float = 0.50,
    prev_weights: Optional[Mapping[str, float]] = None,
    rebalance_band: float = 0.0,
) -> Tuple[Dict[str, float], float, List[str]]:
    """Enforce hard institutional vault risk guardrails on top of Thamara weights.

    Guarantees:
      - Vetoed assets (`p_dd_h16 >= max_single_dd_prob`) stay strictly `0.0` even if within `rebalance_band`.
      - Every weight satisfies `0.0 <= w_i <= max_weight` (ignoring prior weights above `max_weight`).
      - `sum(weights.values()) + final_cash == 1.0` within rounding precision.
    """
    max_w = max(0.0, min(1.0, float(max_weight)))
    cash_in = max(0.0, min(1.0, float(cash_weight)))
    stress_floor = max(0.0, min(1.0, float(stress_cash_floor)))
    reasons: List[str] = []
    vetoed: set[str] = set()
    out: Dict[str, float] = {}

    # 1. Clamp raw weights and identify per-asset crash vetoes
    for sym, w_raw in weights.items():
        w = float(w_raw)
        if not math.isfinite(w) or w < 0.0:
            w = 0.0
        w = min(max_w, w)
        p_dd = float(per_asset_risk.get(sym, {}).get("p_dd_h16", 0.0))
        if not math.isfinite(p_dd):
            p_dd = 1.0
        if p_dd >= max_single_dd_prob:
            if w > 0.0 or (prev_weights and float(prev_weights.get(sym, 0.0)) > 0.0):
                reasons.append(f"asset_dd_veto:{sym}:{p_dd:.3f}>={max_single_dd_prob:.2f}")
            vetoed.add(sym)
            w = 0.0
        out[sym] = w

    # 2. Apply turnover hysteresis ONLY to non-vetoed assets (never un-veto a crashed asset!)
    if prev_weights and rebalance_band > 0.0:
        for sym, w in list(out.items()):
            if sym in vetoed:
                continue
            w_prev = max(0.0, min(max_w, float(prev_weights.get(sym, 0.0))))
            if abs(w - w_prev) < rebalance_band:
                out[sym] = w_prev

    # 3. Portfolio-level stress check -> enforce minimum defensive cash reserve
    total_w = sum(out.values())
    w_avg_dd = (
        sum((out[s] / total_w) * float(per_asset_risk.get(s, {}).get("p_dd_h16", 0.0)) for s in out)
        if total_w > 1e-9
        else 0.0
    )

    max_invested = max(0.0, 1.0 - cash_in)
    if total_w > 1e-9 and w_avg_dd >= max_portfolio_dd_prob:
        cap_invested = max(0.0, 1.0 - stress_floor)
        if cap_invested < max_invested:
            reasons.append(f"portfolio_stress_cash_floor:{w_avg_dd:.3f}>={max_portfolio_dd_prob:.2f}")
            max_invested = cap_invested

    max_invested = max(0.0, min(1.0, max_invested))
    if total_w > max_invested and total_w > 1e-9:
        scale = max_invested / total_w
        out = {s: round(w * scale, 6) for s, w in out.items()}
    else:
        out = {s: round(w, 6) for s, w in out.items()}

    # Final safety guard against rounding overshoot above 1.0
    s_out = sum(out.values())
    if s_out > 1.0:
        out = {s: round(w / s_out, 6) for s, w in out.items()}
        s_out = sum(out.values())
    final_cash = round(max(0.0, 1.0 - s_out), 6)
    return out, final_cash, reasons


def build_rebalance_attestation(
    vault_id: str,
    assets: Sequence[Mapping[str, Any]],
    api_response: Mapping[str, Any],
    *,
    final_weights: Mapping[str, float],
    final_cash_weight: float,
    guardrail_events: Sequence[str],
    include_weights_in_public_receipt: bool = True,
    commitment_salt: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a verifiable, zero-PII vault rebalance attestation for Orion's sandbox/digital twin."""
    if not ThamaraClient.verify_hash(dict(api_response)):
        raise RuntimeError("Thamara forecast_hash verification failed; refusing to attest rebalance.")

    weights_obj = {s: round(float(w), 6) for s, w in sorted(final_weights.items())}
    body: Dict[str, Any] = {
        "schema": "thamara.orion.vault-attestation.v1",
        "vault_id": vault_id,
        "asof_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "model": api_response.get("model"),
        "n_bars_aligned": api_response.get("n_bars_aligned"),
        "commitment_salted": bool(commitment_salt),
        "input_commitment_sha256": commit_price_matrix(assets, salt=commitment_salt),
        "thamara_forecast_hash": api_response["forecast_hash"],
        "thamara_hash_verified": True,
        "weights_sha256": _sha256_hex(
            _canonical_json({"weights": weights_obj, "cash_weight": round(float(final_cash_weight), 6)})
        ),
        "guardrail_events": list(guardrail_events),
        "summary_risk": {
            "n_assets": len(assets),
            "cash_weight": round(float(final_cash_weight), 6),
            "max_p_dd_h16": round(
                max((float(v.get("p_dd_h16", 0.0)) for v in api_response.get("assets", {}).values()), default=0.0), 4
            ),
            "mean_cvar_95_daily": round(
                sum(float(v.get("cvar_95_daily", 0.0)) for v in api_response.get("assets", {}).values())
                / max(len(api_response.get("assets", {})), 1),
                6,
            ),
        },
        "disclaimer": "Informational probabilistic risk attestation only; not investment advice.",
    }
    if include_weights_in_public_receipt:
        body["weights"] = weights_obj
    body["attestation_sha256"] = _sha256_hex(_canonical_json(body))
    return body


def verify_attestation(attestation: Mapping[str, Any]) -> Tuple[bool, str]:
    """Independently verify any emitted rebalance attestation digest (and weights commitment if present)."""
    got = str(attestation.get("attestation_sha256") or "")
    if len(got) != 64:
        return False, "missing or malformed attestation_sha256"
    body = {k: v for k, v in attestation.items() if k != "attestation_sha256"}
    expected = _sha256_hex(_canonical_json(body))
    if not hmac.compare_digest(got, expected):
        return False, "attestation_sha256 mismatch (payload modified)"
    if "weights" in body:
        cash = round(float(body.get("summary_risk", {}).get("cash_weight", 0.0)), 6)
        w_obj = {s: round(float(w), 6) for s, w in sorted(body["weights"].items())}
        w_digest = _sha256_hex(_canonical_json({"weights": w_obj, "cash_weight": cash}))
        if not hmac.compare_digest(str(body.get("weights_sha256") or ""), w_digest):
            return False, "weights_sha256 mismatch"
    return True, "attestation valid"


class ThamaraVaultRiskAdapter:
    """Drop-in risk engine adapter following skfolio / scikit-learn fit-predict-transform conventions."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://thamara.onrender.com",
        kind: str = "eq1d",
        dd_throttle: float = 0.22,
        dd_strength: float = 1.5,
        max_weight: float = 0.35,
        band: float = 0.02,
        max_single_dd_prob: float = 0.65,
        max_portfolio_dd_prob: float = 0.45,
        stress_cash_floor: float = 0.50,
        fail_closed_to_cash: bool = False,
        retries: int = 2,
        retry_backoff_s: float = 1.5,
        client: Optional[ThamaraClient] = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.kind = kind
        self.dd_throttle = dd_throttle
        self.dd_strength = dd_strength
        self.max_weight = max_weight
        self.band = band
        self.max_single_dd_prob = max_single_dd_prob
        self.max_portfolio_dd_prob = max_portfolio_dd_prob
        self.stress_cash_floor = stress_cash_floor
        self.fail_closed_to_cash = fail_closed_to_cash
        self.retries = retries
        self.retry_backoff_s = retry_backoff_s
        self._injected_client = client
        explicit_key = api_key or os.environ.get("THAMARA_API_KEY")
        cached_key = None if explicit_key else _load_cached_key()
        self._using_cached_key = bool(client is None and not explicit_key and cached_key)
        self.client = client or ThamaraClient(
            api_key=explicit_key or cached_key,
            base_url=base_url,
            timeout=60.0,
        )
        self.weights_: Dict[str, float] = {}
        self.cash_weight_: float = 1.0
        self.last_response_: Optional[Dict[str, Any]] = None
        self.last_attestation_: Optional[Dict[str, Any]] = None
        self.guardrail_events_: List[str] = []
        self._is_fitted: bool = False

    def get_params(self, deep: bool = True) -> Dict[str, Any]:
        del deep
        return {
            "api_key": self.api_key,
            "base_url": self.base_url,
            "kind": self.kind,
            "dd_throttle": self.dd_throttle,
            "dd_strength": self.dd_strength,
            "max_weight": self.max_weight,
            "band": self.band,
            "max_single_dd_prob": self.max_single_dd_prob,
            "max_portfolio_dd_prob": self.max_portfolio_dd_prob,
            "stress_cash_floor": self.stress_cash_floor,
            "fail_closed_to_cash": self.fail_closed_to_cash,
            "retries": self.retries,
            "retry_backoff_s": self.retry_backoff_s,
            "client": self._injected_client,
        }

    def set_params(self, **params: Any) -> "ThamaraVaultRiskAdapter":
        valid = self.get_params()
        for k, v in params.items():
            if k not in valid:
                raise ValueError(f"Invalid parameter {k!r} for {type(self).__name__}")
            setattr(self, k, v)
        if "client" in params and params["client"] is not None:
            self._injected_client = params["client"]
            self.client = params["client"]
        return self

    def _ensure_auth(self) -> None:
        if self._injected_client is not None:
            return
        if not getattr(self.client, "api_key", None) and hasattr(self.client, "mint_trial"):
            trial = self.client.mint_trial()
            self._using_cached_key = True
            _save_cached_key(trial["api_key"])

    def _call_portfolio_with_retry(self, assets: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        max_transient = max(1, int(self.retries) + 1)
        transient_tries = 0
        refreshed_cache = False
        while True:
            try:
                return self.client.portfolio(
                    assets=assets,
                    dd_throttle=self.dd_throttle,
                    dd_strength=self.dd_strength,
                    max_weight=self.max_weight,
                    band=self.band,
                )
            except Exception as exc:
                msg = str(exc)
                if (
                    self._using_cached_key
                    and not refreshed_cache
                    and ("HTTP 401" in msg or "HTTP 402" in msg)
                    and hasattr(self.client, "mint_trial")
                ):
                    refreshed_cache = True
                    _clear_cached_key()
                    self.client.api_key = None
                    trial = self.client.mint_trial()
                    _save_cached_key(trial["api_key"])
                    continue
                transient_tries += 1
                if transient_tries < max_transient and any(tok in msg for tok in _TRANSIENT_MARKERS):
                    time.sleep(self.retry_backoff_s * (2 ** (transient_tries - 1)))
                    continue
                raise

    @staticmethod
    def _coerce_assets(
        prices: Any,
        *,
        volumes: Any = None,
        asset_names: Optional[Sequence[str]] = None,
        kind: str = "eq1d",
    ) -> List[Dict[str, Any]]:
        """Accept dict[symbol->closes], pandas DataFrame, numpy ndarray, or 2D sequence [T][N]."""
        raw_pairs: List[Tuple[str, Sequence[float], Optional[Sequence[float]]]] = []
        if isinstance(prices, Mapping):
            if len(prices) < 2:
                raise ValueError("Portfolio requires at least 2 assets")
            for k, v in prices.items():
                vv = volumes.get(k) if isinstance(volumes, Mapping) else None
                raw_pairs.append((str(k), list(v), list(vv) if vv is not None else None))
        elif hasattr(prices, "columns") and hasattr(prices, "to_dict"):
            cols = [str(c) for c in prices.columns]
            if len(cols) < 2:
                raise ValueError("Portfolio DataFrame requires at least 2 columns")
            for c in cols:
                vv = list(volumes[c].tolist()) if (volumes is not None and hasattr(volumes, "columns") and c in volumes.columns) else None
                raw_pairs.append((c, list(prices[c].tolist()), vv))
        else:
            rows = [list(r) for r in prices]
            if not rows or len(rows[0]) < 2:
                raise ValueError("Price matrix must be 2D [T, N] with N >= 2 assets")
            n_assets = len(rows[0])
            if any(len(r) != n_assets for r in rows):
                raise ValueError("All rows in price matrix must have identical asset count")
            names = list(asset_names) if asset_names is not None else [f"ASSET_{i}" for i in range(n_assets)]
            if len(names) != n_assets:
                raise ValueError(f"asset_names length ({len(names)}) must match columns ({n_assets})")
            v_rows = [list(r) for r in volumes] if volumes is not None else None
            for j in range(n_assets):
                vv = [v_rows[i][j] for i in range(len(v_rows))] if v_rows is not None else None
                raw_pairs.append((str(names[j]), [r[j] for r in rows], vv))

        if len(raw_pairs) > 64:
            raise ValueError(f"Portfolio supports at most 64 assets (got {len(raw_pairs)})")
        seen: set[str] = set()
        out: List[Dict[str, Any]] = []
        lengths: List[int] = []
        for sym, cs, vs in raw_pairs:
            if sym in seen:
                raise ValueError(f"Duplicate asset symbol: {sym!r}")
            seen.add(sym)
            vc, vv = _validate_series(sym, cs, vs)
            lengths.append(len(vc))
            item: Dict[str, Any] = {"symbol": sym, "kind": kind, "closes": vc}
            if vv is not None:
                item["volumes"] = vv
            out.append(item)

        min_len = min(lengths)
        if min_len < 60:
            raise ValueError(f"Aligned length must be >= 60 bars (got {min_len})")
        for item in out:
            if len(item["closes"]) > min_len:
                item["closes"] = item["closes"][-min_len:]
            if "volumes" in item and len(item["volumes"]) > min_len:
                item["volumes"] = item["volumes"][-min_len:]
        return out

    def fit(
        self,
        prices: Any,
        y: Any = None,  # noqa: ARG002 - scikit-learn / skfolio signature compatibility
        *,
        volumes: Any = None,
        asset_names: Optional[Sequence[str]] = None,
        vault_id: str = "orion-sandbox-vault",
        prev_weights: Optional[Mapping[str, float]] = None,
        include_weights_in_public_receipt: bool = True,
        commitment_salt: Optional[str] = None,
    ) -> "ThamaraVaultRiskAdapter":
        del y
        assets = self._coerce_assets(prices, volumes=volumes, asset_names=asset_names, kind=self.kind)
        syms = [a["symbol"] for a in assets]
        try:
            self._ensure_auth()
            resp = self._call_portfolio_with_retry(assets)
            if not ThamaraClient.verify_hash(dict(resp)):
                raise RuntimeError("Thamara forecast_hash verification failed")
        except Exception as exc:
            if not self.fail_closed_to_cash:
                raise
            self.last_response_ = None
            self.weights_ = {s: 0.0 for s in syms}
            self.cash_weight_ = 1.0
            self.guardrail_events_ = [f"fail_closed_to_cash:{type(exc).__name__}"]
            self.last_attestation_ = None
            self._is_fitted = True
            return self

        final_w, final_cash, events = apply_vault_circuit_breaker(
            resp["weights"],
            resp["cash_weight"],
            resp.get("assets", {}),
            max_single_dd_prob=self.max_single_dd_prob,
            max_portfolio_dd_prob=self.max_portfolio_dd_prob,
            max_weight=self.max_weight,
            stress_cash_floor=self.stress_cash_floor,
            prev_weights=prev_weights,
            rebalance_band=self.band,
        )
        self.last_response_ = resp
        self.weights_ = final_w
        self.cash_weight_ = final_cash
        self.guardrail_events_ = events
        self.last_attestation_ = build_rebalance_attestation(
            vault_id=vault_id,
            assets=assets,
            api_response=resp,
            final_weights=final_w,
            final_cash_weight=final_cash,
            guardrail_events=events,
            include_weights_in_public_receipt=include_weights_in_public_receipt,
            commitment_salt=commitment_salt,
        )
        self._is_fitted = True
        return self

    def predict(self, prices: Any = None, **fit_kwargs: Any) -> Dict[str, float]:
        """Return target allocation weights (fits first if `prices` is supplied)."""
        if prices is not None:
            self.fit(prices, **fit_kwargs)
        elif not self._is_fitted:
            raise RuntimeError("ThamaraVaultRiskAdapter is not fitted yet; call fit(prices) first.")
        return dict(self.weights_)

    def transform(self, prices: Any, **fit_kwargs: Any) -> Dict[str, Any]:
        """Fit on `prices` and return structured allocation, cash reserve, guardrails, and attestation."""
        self.fit(prices, **fit_kwargs)
        return {
            "weights": dict(self.weights_),
            "cash_weight": self.cash_weight_,
            "guardrail_events": list(self.guardrail_events_),
            "attestation": self.last_attestation_,
        }


def _demo_cli() -> None:
    parser = argparse.ArgumentParser(description="Orion Finance x skfolio sandbox adapter demo for Thamara Risk Oracle")
    parser.add_argument("--vault-id", default="orion-sandbox-demo-01")
    parser.add_argument("--max-weight", type=float, default=0.35)
    parser.add_argument("--band", type=float, default=0.02)
    parser.add_argument("--hide-weights", action="store_true", help="Omit raw weights from public receipt (commit hash only)")
    parser.add_argument("--salt", default=None, help="Optional HMAC salt for privacy-preserving price commitments")
    args = parser.parse_args()

    n = 120
    panel = {
        "SPY": [500.0 * math.exp(0.0005 * i + 0.006 * math.sin(i * 0.25)) for i in range(n)],
        "TLT": [92.0 * math.exp(0.0002 * i + 0.004 * math.cos(i * 0.20)) for i in range(n)],
        "GLD": [220.0 * math.exp(0.0004 * i + 0.005 * math.sin(i * 0.17 + 1.0)) for i in range(n)],
        "BTC": [60000.0 * math.exp(-0.0004 * i + 0.025 * math.sin(i * 0.40)) for i in range(n)],
    }
    adapter = ThamaraVaultRiskAdapter(kind="eq1d", max_weight=args.max_weight, band=args.band)
    adapter.fit(
        panel,
        vault_id=args.vault_id,
        include_weights_in_public_receipt=not args.hide_weights,
        commitment_salt=args.salt,
    )
    ok, msg = verify_attestation(adapter.last_attestation_)
    assert ok, msg
    print(json.dumps(adapter.last_attestation_, indent=2))


if __name__ == "__main__":
    _demo_cli()
