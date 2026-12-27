# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-27T00:51:02+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `86` · **SHA-256 Chain Integrity:** `VALID` (`verified 86 chained records`)
- **OpenTimestamps Proof:** `2026-12-27T005053Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **84**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003623** | 0.003704 | Thamara (+2.18%) |
| Calibration error MACE (lower is better) | **0.04249** | 0.03587 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 77.4% | 77.4% | — |
| ≥2% Drawdown Brier (base rate 4.8%) | **0.047396** | 0.047466 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **84**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002460** | 0.002459 | EWMA (-0.08%) |
| Calibration error MACE (lower is better) | **0.02434** | 0.02233 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.9% | 89.3% | — |
| ≥2% Drawdown Brier (base rate 8.3%) | **0.085583** | 0.092877 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000078** | 0.000028 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **78**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002629** | 0.002567 | EWMA (-2.42%) |
| Calibration error MACE (lower is better) | **0.03989** | 0.03561 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.0% | 91.0% | — |
| ≥2% Drawdown Brier (base rate 30.8%) | **0.306901** | 0.265220 | EWMA |
| ≥5% Drawdown Brier (base rate 2.6%) | **0.031678** | 0.034108 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **66**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002533** | 0.002592 | Thamara (+2.28%) |
| Calibration error MACE (lower is better) | **0.07912** | 0.06734 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.4% | 87.9% | — |
| ≥2% Drawdown Brier (base rate 54.5%) | **0.412326** | 0.305174 | EWMA |
| ≥5% Drawdown Brier (base rate 27.3%) | **0.278939** | 0.246530 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-26T15:00` | $49,340.01 | 93.0% | `ce83fb3a71032a` | `548559ced2e687` |
| ETH/USD | `2026-12-26T15:00` | $1,573.98 | 94.9% | `c7c37024f5119b` | `50067e5f311554` |
| BTC/USD | `2026-12-26T19:00` | $49,467.71 | 92.3% | `bd06c778c26114` | `6716ee41279c7c` |
| ETH/USD | `2026-12-26T19:00` | $1,579.78 | 93.6% | `3284f9bae15642` | `c4686e0cd29d15` |
| BTC/USD | `2026-12-26T23:00` | $49,306.25 | 89.9% | `c8e02b0f5fe06f` | `6c2192ea48cf13` |
| ETH/USD | `2026-12-26T23:00` | $1,578.05 | 93.2% | `c5dee9514db187` | `efd0870ed776a4` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
