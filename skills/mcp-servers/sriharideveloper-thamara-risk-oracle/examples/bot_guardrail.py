"""Drop-in trading bot risk guardrail powered by Thamara Risk Oracle (Python 3.9+, zero deps).

Usage:
    # Mints a free 25-call trial key automatically if THAMARA_API_KEY is unset
    python examples/bot_guardrail.py
"""
from __future__ import annotations

import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sdk"))

from thamara import ThamaraClient, ThamaraPaymentRequired  # noqa: E402


def sample_series(start: float, n: int = 80, drift: float = 0.0002, vol: float = 0.012) -> list[float]:
    closes = [start]
    for i in range(1, n):
        closes.append(round(closes[-1] * math.exp(drift + vol * math.sin(i * 0.45)), 4))
    return closes


def main() -> None:
    api_key = os.environ.get("THAMARA_API_KEY")
    client = ThamaraClient(api_key=api_key, base_url=os.environ.get("THAMARA_URL", "https://thamara.onrender.com"))

    if not api_key:
        trial = client.mint_trial()
        print(f"Minted trial key: {trial['api_key'][:12]}... ({trial['credits_remaining']} free calls)")

    btc_closes = sample_series(92000.0)
    eth_closes = sample_series(3200.0, vol=0.015)

    try:
        fc = client.forecast(symbol="BTCUSDT", kind="spot1h", closes=btc_closes)
        assert ThamaraClient.verify_hash(fc), "Integrity check failed: forecast_hash mismatch"

        h64 = fc["horizons"]["h64"]
        p_dd2 = h64["p_drawdown"]["0.02"]
        cvar_95 = h64["cvar_95"]
        allow_leverage = (p_dd2 < 0.20) and (cvar_95 < 0.05)

        print(f"[Forecast] h64 p_dd>=2%: {p_dd2:.1%} | CVaR95 loss: {cvar_95:.2%} | Allow trade: {allow_leverage}")

        pf = client.portfolio(
            assets=[
                {"symbol": "BTCUSDT", "kind": "spot1h", "closes": btc_closes},
                {"symbol": "ETHUSDT", "kind": "spot1h", "closes": eth_closes},
            ],
            dd_throttle=0.22,
            max_weight=0.50,
        )
        print(f"[Portfolio] Cash safety reserve: {pf['cash_weight']:.1%} | Weights: {pf['weights']}")
    except ThamaraPaymentRequired as exc:
        print("Credits exhausted. Send native USDC on any supported EVM chain:")
        print(client.payment_tx(chain="base", usdc=5.0))
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
