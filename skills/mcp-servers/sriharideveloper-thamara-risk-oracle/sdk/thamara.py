"""Official zero-dependency Python client for Thamara Risk Oracle (Python 3.9+).

Download once:
    curl -fsSLO https://thamara.onrender.com/sdk/thamara.py
"""
from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Optional, Sequence


class ThamaraPaymentRequired(RuntimeError):
    """Raised on HTTP 402 when API credits reach zero; carries parsed x-payment-info."""

    def __init__(self, message: str, payment_info: Dict[str, Any]):
        super().__init__(message)
        self.payment_info = payment_info


class ThamaraClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://thamara.onrender.com",
        timeout: float = 30.0,
        on_402: Optional[Callable[[Dict[str, Any], "ThamaraClient"], Optional[str]]] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.on_402 = on_402

    def _req(self, method: str, path: str, body: Optional[Dict[str, Any]] = None, auth: bool = True) -> Dict[str, Any]:
        headers = {"user-agent": "thamara-py-sdk/1.0"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["content-type"] = "application/json"
        if auth and self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            try:
                err_obj = json.loads(raw)
            except Exception:
                err_obj = {"detail": raw}
            if exc.code == 402:
                pay_hdr = exc.headers.get("x-payment-info", "{}")
                try:
                    info = json.loads(pay_hdr)
                except Exception:
                    info = {}
                if self.on_402 is not None:
                    new_key = self.on_402(info, self)
                    if new_key:
                        self.api_key = new_key
                        return self._req(method, path, body=body, auth=auth)
                raise ThamaraPaymentRequired(str(err_obj.get("detail", "HTTP 402 Payment Required")), info) from None
            raise RuntimeError(f"HTTP {exc.code}: {err_obj.get('detail', raw)}") from None

    def mint_trial(self) -> Dict[str, Any]:
        out = self._req("POST", "/v1/billing/trial", auth=False)
        self.api_key = out["api_key"]
        return out

    def usage(self) -> Dict[str, Any]:
        return self._req("GET", "/v1/usage", auth=True)

    def payment_tx(self, chain: str = "base", usdc: float = 5.0) -> Dict[str, Any]:
        q = urllib.parse.urlencode({"chain": chain, "usdc": usdc})
        return self._req("GET", f"/v1/billing/payment-request?{q}", auth=False)

    def claim(self, chain: str, tx_hash: str, api_key: Optional[str] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"chain": chain, "tx_hash": tx_hash}
        if api_key or self.api_key:
            payload["api_key"] = api_key or self.api_key
        out = self._req("POST", "/v1/billing/claim", body=payload, auth=False)
        self.api_key = out["api_key"]
        return out

    def roll_key(self, grace_seconds: int = 0) -> Dict[str, Any]:
        out = self._req("POST", "/v1/keys/roll", body={"grace_seconds": grace_seconds}, auth=True)
        self.api_key = out["new_api_key"]
        return out

    def revoke_key(self) -> Dict[str, Any]:
        return self._req("POST", "/v1/keys/revoke", auth=True)

    def subscription_status(self) -> Dict[str, Any]:
        return self._req("GET", "/v1/billing/subscriptions/status", auth=True)

    def cancel_subscription(self, revoke_tx_hash: Optional[str] = None) -> Dict[str, Any]:
        body = {"revoke_tx_hash": revoke_tx_hash} if revoke_tx_hash else {}
        return self._req("POST", "/v1/billing/subscriptions/cancel", body=body, auth=True)

    def forecast(
        self,
        symbol: str,
        closes: Sequence[float],
        kind: str = "spot1h",
        volumes: Optional[Sequence[float]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"symbol": symbol, "kind": kind, "closes": list(closes)}
        if volumes is not None:
            payload["volumes"] = list(volumes)
        return self._req("POST", "/v1/risk/forecast", body=payload, auth=True)

    def portfolio(
        self,
        assets: Sequence[Dict[str, Any]],
        dd_throttle: float = 0.22,
        dd_strength: float = 1.5,
        max_weight: float = 0.35,
        band: float = 0.0,
    ) -> Dict[str, Any]:
        return self._req(
            "POST",
            "/v1/risk/portfolio",
            body={
                "assets": list(assets),
                "dd_throttle": dd_throttle,
                "dd_strength": dd_strength,
                "max_weight": max_weight,
                "band": band,
            },
            auth=True,
        )

    @staticmethod
    def verify_hash(response: Dict[str, Any]) -> bool:
        """Verify deterministic SHA-256 forecast_hash on forecast/portfolio payloads."""
        got = response.get("forecast_hash", "")
        core = {k: v for k, v in response.items() if k not in ("forecast_hash", "latency_ms")}
        expected = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return bool(got) and got == expected
