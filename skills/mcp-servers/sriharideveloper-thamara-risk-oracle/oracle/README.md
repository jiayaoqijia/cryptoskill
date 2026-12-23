# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-22T21:58:55+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `56` · **SHA-256 Chain Integrity:** `VALID` (`verified 56 chained records`)
- **OpenTimestamps Proof:** `2026-12-22T215846Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **54**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004343** | 0.004440 | Thamara (+2.17%) |
| Calibration error MACE (lower is better) | **0.06733** | 0.05909 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 68.5% | 72.2% | — |
| ≥2% Drawdown Brier (base rate 7.4%) | **0.073361** | 0.073557 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000001** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **54**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002745** | 0.002710 | EWMA (-1.32%) |
| Calibration error MACE (lower is better) | **0.02716** | 0.03062 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.7% | 87.0% | — |
| ≥2% Drawdown Brier (base rate 9.3%) | **0.094725** | 0.097173 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000067** | 0.000017 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **50**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002694** | 0.002621 | EWMA (-2.77%) |
| Calibration error MACE (lower is better) | **0.05778** | 0.05333 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.0% | 90.0% | — |
| ≥2% Drawdown Brier (base rate 42.0%) | **0.302385** | 0.273379 | EWMA |
| ≥5% Drawdown Brier (base rate 4.0%) | **0.045144** | 0.046390 | Thamara |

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
| BTC/USD | `2026-12-22T07:00` | $44,905.85 | 93.1% | `af59d029ceec35` | `f3e69a5562c9a7` |
| ETH/USD | `2026-12-22T07:00` | $1,451.35 | 95.3% | `ec64e4b7f7e059` | `f27a017d2644a6` |
| BTC/USD | `2026-12-22T15:00` | $45,513.75 | 91.5% | `19e346658d3435` | `3705edbf612cec` |
| ETH/USD | `2026-12-22T15:00` | $1,474.36 | 92.9% | `0a262bb6d67553` | `fca0d722740133` |
| BTC/USD | `2026-12-22T20:00` | $47,003.96 | 97.0% | `001bd484a564d6` | `b07d8139993380` |
| ETH/USD | `2026-12-22T20:00` | $1,524.16 | 97.2% | `799a050d2ec085` | `76edead2a296df` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
