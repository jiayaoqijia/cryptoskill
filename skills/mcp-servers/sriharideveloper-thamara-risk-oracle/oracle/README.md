# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-24T22:56:40+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `72` · **SHA-256 Chain Integrity:** `VALID` (`verified 72 chained records`)
- **OpenTimestamps Proof:** `2026-12-24T225630Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **70**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003890** | 0.003999 | Thamara (+2.72%) |
| Calibration error MACE (lower is better) | **0.04540** | 0.03905 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 75.7% | 77.1% | — |
| ≥2% Drawdown Brier (base rate 5.7%) | **0.056869** | 0.056959 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **70**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002584** | 0.002619 | Thamara (+1.32%) |
| Calibration error MACE (lower is better) | **0.01905** | 0.02444 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.4% | 87.1% | — |
| ≥2% Drawdown Brier (base rate 10.0%) | **0.101456** | 0.110202 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000091** | 0.000034 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **66**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002803** | 0.002769 | EWMA (-1.23%) |
| Calibration error MACE (lower is better) | **0.05219** | 0.04714 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.4% | 89.4% | — |
| ≥2% Drawdown Brier (base rate 31.8%) | **0.311957** | 0.273865 | EWMA |
| ≥5% Drawdown Brier (base rate 3.0%) | **0.036669** | 0.040044 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **50**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002477** | 0.002548 | Thamara (+2.77%) |
| Calibration error MACE (lower is better) | **0.04000** | 0.03556 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.0% | 88.0% | — |
| ≥2% Drawdown Brier (base rate 72.0%) | **0.259524** | 0.224399 | EWMA |
| ≥5% Drawdown Brier (base rate 36.0%) | **0.276775** | 0.265875 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-24T09:00` | $48,196.71 | 94.0% | `2ce6c561bea169` | `11c55ccdde6f17` |
| ETH/USD | `2026-12-24T09:00` | $1,571.65 | 97.1% | `4c1d039449b756` | `9e981b8cfd5d47` |
| BTC/USD | `2026-12-24T16:00` | $49,759.65 | 97.7% | `430243e0883afc` | `d05df7d30b1a51` |
| ETH/USD | `2026-12-24T16:00` | $1,581.20 | 96.7% | `f24052f64d0557` | `8f30e872cb04f8` |
| BTC/USD | `2026-12-24T21:00` | $48,574.03 | 96.4% | `bda767746c9991` | `397a2eca434379` |
| ETH/USD | `2026-12-24T21:00` | $1,547.78 | 95.7% | `ae38e1be5e843e` | `fac59867906add` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
