# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-25T03:09:02+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `74` · **SHA-256 Chain Integrity:** `VALID` (`verified 74 chained records`)
- **OpenTimestamps Proof:** `2026-12-25T030853Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **72**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003864** | 0.003962 | Thamara (+2.48%) |
| Calibration error MACE (lower is better) | **0.04469** | 0.03389 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 76.4% | 77.8% | — |
| ≥2% Drawdown Brier (base rate 5.6%) | **0.055291** | 0.055377 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **72**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002603** | 0.002631 | Thamara (+1.04%) |
| Calibration error MACE (lower is better) | **0.02315** | 0.02938 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.7% | 87.5% | — |
| ≥2% Drawdown Brier (base rate 9.7%) | **0.098901** | 0.107642 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000089** | 0.000033 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **68**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002776** | 0.002739 | EWMA (-1.33%) |
| Calibration error MACE (lower is better) | **0.05065** | 0.04575 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.7% | 89.7% | — |
| ≥2% Drawdown Brier (base rate 32.4%) | **0.308322** | 0.273305 | EWMA |
| ≥5% Drawdown Brier (base rate 2.9%) | **0.035662** | 0.038899 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **52**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002533** | 0.002606 | Thamara (+2.78%) |
| Calibration error MACE (lower is better) | **0.04701** | 0.04274 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.5% | 86.5% | — |
| ≥2% Drawdown Brier (base rate 69.2%) | **0.283677** | 0.235883 | EWMA |
| ≥5% Drawdown Brier (base rate 34.6%) | **0.278084** | 0.261186 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-24T16:00` | $49,759.65 | 97.7% | `430243e0883afc` | `d05df7d30b1a51` |
| ETH/USD | `2026-12-24T16:00` | $1,581.20 | 96.7% | `f24052f64d0557` | `8f30e872cb04f8` |
| BTC/USD | `2026-12-24T21:00` | $48,574.03 | 96.4% | `bda767746c9991` | `397a2eca434379` |
| ETH/USD | `2026-12-24T21:00` | $1,547.78 | 95.7% | `ae38e1be5e843e` | `fac59867906add` |
| BTC/USD | `2026-12-25T02:00` | $49,343.39 | 97.5% | `44132977c80346` | `dd8b8ab01b94e9` |
| ETH/USD | `2026-12-25T02:00` | $1,562.77 | 96.3% | `b4c9671e8e7331` | `d809bfc6057f0b` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
