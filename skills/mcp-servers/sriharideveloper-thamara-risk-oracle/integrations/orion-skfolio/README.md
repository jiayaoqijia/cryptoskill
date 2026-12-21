# Orion Finance × skfolio — Sandbox Pilot Integration Kit

<img src="../../assets/thamara-architecture-flow.png" alt="Thamara autonomous agent and onchain vault architecture diagram showing SHA-256 verified outputs, fail-closed circuit breakers, and non-custodial USDC settlement" width="100%" />

Drop-in, zero-dependency Python integration tailored for **Orion Finance's onchain smart-contract vault infrastructure** (privacy, permissions, and verifiable digital-twin track records) and **`skfolio` / `scikit-learn` workflows**.

- **Zero required dependencies:** Python 3.9+ stdlib only; accepts dicts, `pandas.DataFrame`, `numpy.ndarray`, or 2D lists with strict `NaN`/`inf`/non-positive/length validation.
- **Privacy-preserving salted attestations:** Optional `commitment_salt` switches `input_commitment_sha256` to HMAC-SHA256 (defends against brute-force guessing of public series); set `include_weights_in_public_receipt=False` to publish only `weights_sha256`. Verify any receipt offline via `verify_attestation(receipt)`.
- **Fail-closed vault safety:** Hard crash vetoes (`max_single_dd_prob`) strictly override `rebalance_band` hysteresis, `fail_closed_to_cash=True` forces 100% cash on tampered hashes or outages, and transient `502`/`503`/`504` responses retry with backoff.
- **Trial key caching:** Automatically caches minted trial keys at `~/.thamara/trial_key` (`0600`) so consecutive runs of `orion_risk_oracle.py` and `benchmark_vs_skfolio.py` never hit daily IP `429` limits.
- **Exact CVaR LP fallback:** `benchmark_vs_skfolio.py` runs `skfolio.optimization.MeanRisk(MINIMIZE_RISK, CVAR)` when installed, and automatically computes an exact Rockafellar-Uryasev Min-CVaR LP via `scipy.optimize.linprog` (`hist_min_cvar_lp`) when `skfolio` is absent.

---

## How It Fits Orion Finance Vaults

```text
Vault Price Matrix [T × N] (private in RAM)
   │
   ├─► SHA-256 input_commitment (local, zero leakage)
   │
   ├─► POST /v1/risk/portfolio (Thamara ONNX Risk Oracle)
   │       └─► returns Mean-CVaR weights, cash_weight, cvar_95_daily,
   │           p_dd_h16, and deterministic SHA-256 forecast_hash
   │
   ├─► apply_vault_circuit_breaker(...)
   │       └─► enforces max_weight, per-asset crash veto, turnover band,
   │           and portfolio stress cash floor
   │
   └─► build_rebalance_attestation(...)
           └─► vault digital-twin / smart-contract audit receipt
               (no raw prices; set include_weights_in_public_receipt=False
                to publish only weights_sha256)
```

---

## Quickstart (Zero Installs — Python 3.9+ Stdlib)

```bash
git clone https://github.com/sriharideveloper/thamara-mcp.git
cd thamara-mcp

# 1. Run sandbox vault adapter & print a SHA-256 verified attestation receipt
python integrations/orion-skfolio/orion_risk_oracle.py

# 2. Run causal walk-forward benchmark vs equal-weight / inv-vol (and skfolio MeanRisk CVaR if installed)
pip install skfolio pandas   # optional: enables direct skfolio_min_cvar comparison
python integrations/orion-skfolio/benchmark_vs_skfolio.py --max-steps 8
```

---

## Python Usage (`fit`-Style Drop-In)

```python
from orion_risk_oracle import ThamaraVaultRiskAdapter

adapter = ThamaraVaultRiskAdapter(
    api_key=None,              # auto-mints 25 free trial calls, or pass high-limit eval key
    kind="eq1d",
    dd_throttle=0.22,
    max_weight=0.35,
    band=0.02,
    max_single_dd_prob=0.65,   # veto single asset on acute crash risk
    stress_cash_floor=0.50,    # shift >=50% to cash during systemic stress
)
adapter.fit(price_df_or_dict, vault_id="orion-digital-twin-01", include_weights_in_public_receipt=False)

target_weights = adapter.weights_
cash_reserve = adapter.cash_weight_
audit_receipt = adapter.last_attestation_
```

---

## Suggested Zero-Risk Sandbox Pilot Structure

1. **Sandbox Evaluation (Free, No Capital at Risk):** Run `ThamaraVaultRiskAdapter` inside Orion's digital-twin testnet alongside `skfolio` baselines; we provide a higher-limit evaluation API key on request.
2. **Optional Commercial Rev-Share:** If Orion vaults adopt Thamara in production, settle cleanly via native EVM USDC (`Base` / `Arbitrum` / `Ethereum` / `Polygon` / `Optimism`) with an automated revenue share per `N` paid requests — zero upfront retainer required.
3. **Co-Marketing:** Joint benchmark write-up comparing calibrated forward CVaR/drawdown throttling vs classical `skfolio` estimators, verified via public OpenTimestamps proofs in [`oracle/`](../../oracle/README.md).

---

*Scope note: Thamara provides probabilistic tail-risk geometry and sizing estimates only — not directional buy/sell alpha or financial advice. Licensed MIT.*
