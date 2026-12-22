# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-22T08:55:54+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `52` · **SHA-256 Chain Integrity:** `VALID` (`verified 52 chained records`)
- **OpenTimestamps Proof:** `2026-12-22T085545Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **50**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004370** | 0.004464 | Thamara (+2.11%) |
| Calibration error MACE (lower is better) | **0.06444** | 0.06000 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 70.0% | 74.0% | — |
| ≥2% Drawdown Brier (base rate 8.0%) | **0.079222** | 0.079438 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000001** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **50**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002841** | 0.002799 | EWMA (-1.48%) |
| Calibration error MACE (lower is better) | **0.03333** | 0.03778 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.0% | 86.0% | — |
| ≥2% Drawdown Brier (base rate 10.0%) | **0.101017** | 0.102994 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000068** | 0.000018 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **46**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002794** | 0.002732 | EWMA (-2.25%) |
| Calibration error MACE (lower is better) | **0.06522** | 0.06039 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.1% | 89.1% | — |
| ≥2% Drawdown Brier (base rate 43.5%) | **0.306484** | 0.279493 | EWMA |
| ≥5% Drawdown Brier (base rate 4.3%) | **0.048500** | 0.050188 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **28**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002872** | 0.002950 | Thamara (+2.64%) |
| Calibration error MACE (lower is better) | **0.06825** | 0.04841 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 82.1% | 82.1% | — |
| ≥2% Drawdown Brier (base rate 60.7%) | **0.367092** | 0.275221 | EWMA |
| ≥5% Drawdown Brier (base rate 32.1%) | **0.324063** | 0.275209 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-21T17:00` | $44,819.79 | 93.2% | `b8acef96a7b6dd` | `283630c5fce218` |
| ETH/USD | `2026-12-21T17:00` | $1,477.95 | 94.7% | `08a890dc06c8b1` | `39a785502be43b` |
| BTC/USD | `2026-12-22T00:00` | $44,972.41 | 90.7% | `de4723b83e11a1` | `54a0e1398b1ce2` |
| ETH/USD | `2026-12-22T00:00` | $1,483.22 | 93.3% | `39c29c7c9e0c6f` | `9527c0a4c530d7` |
| BTC/USD | `2026-12-22T07:00` | $44,905.85 | 93.1% | `af59d029ceec35` | `f3e69a5562c9a7` |
| ETH/USD | `2026-12-22T07:00` | $1,451.35 | 95.3% | `ec64e4b7f7e059` | `f27a017d2644a6` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
