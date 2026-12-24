# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-24T17:45:51+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `70` · **SHA-256 Chain Integrity:** `VALID` (`verified 70 chained records`)
- **OpenTimestamps Proof:** `2026-12-24T174542Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **68**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003938** | 0.004062 | Thamara (+3.05%) |
| Calibration error MACE (lower is better) | **0.04614** | 0.03961 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 75.0% | 76.5% | — |
| ≥2% Drawdown Brier (base rate 5.9%) | **0.058539** | 0.058634 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **68**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002519** | 0.002524 | Thamara (+0.20%) |
| Calibration error MACE (lower is better) | **0.02418** | 0.02412 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.7% | 89.7% | — |
| ≥2% Drawdown Brier (base rate 7.3%) | **0.083316** | 0.087996 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000091** | 0.000035 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **64**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002820** | 0.002789 | EWMA (-1.10%) |
| Calibration error MACE (lower is better) | **0.05382** | 0.04861 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.1% | 89.1% | — |
| ≥2% Drawdown Brier (base rate 32.8%) | **0.316287** | 0.277406 | EWMA |
| ≥5% Drawdown Brier (base rate 3.1%) | **0.037792** | 0.041255 | Thamara |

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
| BTC/USD | `2026-12-24T02:00` | $47,114.98 | 89.0% | `be69253f1c8e99` | `2e9b326d750085` |
| ETH/USD | `2026-12-24T02:00` | $1,533.07 | 94.5% | `dc7f785ee7c0ad` | `2bdf4ef9bb5dd8` |
| BTC/USD | `2026-12-24T09:00` | $48,196.71 | 94.0% | `2ce6c561bea169` | `11c55ccdde6f17` |
| ETH/USD | `2026-12-24T09:00` | $1,571.65 | 97.1% | `4c1d039449b756` | `9e981b8cfd5d47` |
| BTC/USD | `2026-12-24T16:00` | $49,759.65 | 97.7% | `430243e0883afc` | `d05df7d30b1a51` |
| ETH/USD | `2026-12-24T16:00` | $1,581.20 | 96.7% | `f24052f64d0557` | `8f30e872cb04f8` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
