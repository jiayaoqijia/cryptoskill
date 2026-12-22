# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-22T16:48:20+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `54` · **SHA-256 Chain Integrity:** `VALID` (`verified 54 chained records`)
- **OpenTimestamps Proof:** `2026-12-22T164811Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **52**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004444** | 0.004546 | Thamara (+2.22%) |
| Calibration error MACE (lower is better) | **0.06701** | 0.05846 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 67.3% | 71.2% | — |
| ≥2% Drawdown Brier (base rate 7.7%) | **0.076182** | 0.076385 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000001** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **52**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002802** | 0.002759 | EWMA (-1.55%) |
| Calibration error MACE (lower is better) | **0.03120** | 0.03513 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.4% | 86.5% | — |
| ≥2% Drawdown Brier (base rate 9.6%) | **0.098153** | 0.100075 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000069** | 0.000017 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **48**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002744** | 0.002678 | EWMA (-2.45%) |
| Calibration error MACE (lower is better) | **0.06019** | 0.05556 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.6% | 89.6% | — |
| ≥2% Drawdown Brier (base rate 41.7%) | **0.306480** | 0.275980 | EWMA |
| ≥5% Drawdown Brier (base rate 4.2%) | **0.046836** | 0.048275 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **34**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002751** | 0.002809 | Thamara (+2.07%) |
| Calibration error MACE (lower is better) | **0.03464** | 0.02810 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 85.3% | 85.3% | — |
| ≥2% Drawdown Brier (base rate 67.7%) | **0.302825** | 0.246436 | EWMA |
| ≥5% Drawdown Brier (base rate 41.2%) | **0.304014** | 0.301774 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-22T00:00` | $44,972.41 | 90.7% | `de4723b83e11a1` | `54a0e1398b1ce2` |
| ETH/USD | `2026-12-22T00:00` | $1,483.22 | 93.3% | `39c29c7c9e0c6f` | `9527c0a4c530d7` |
| BTC/USD | `2026-12-22T07:00` | $44,905.85 | 93.1% | `af59d029ceec35` | `f3e69a5562c9a7` |
| ETH/USD | `2026-12-22T07:00` | $1,451.35 | 95.3% | `ec64e4b7f7e059` | `f27a017d2644a6` |
| BTC/USD | `2026-12-22T15:00` | $45,513.75 | 91.5% | `19e346658d3435` | `3705edbf612cec` |
| ETH/USD | `2026-12-22T15:00` | $1,474.36 | 92.9% | `0a262bb6d67553` | `fca0d722740133` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
