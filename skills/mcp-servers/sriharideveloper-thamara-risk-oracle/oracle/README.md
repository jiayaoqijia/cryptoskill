# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-28T06:36:52+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `96` · **SHA-256 Chain Integrity:** `VALID` (`verified 96 chained records`)
- **OpenTimestamps Proof:** `2026-12-28T063644Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **94**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003405** | 0.003476 | Thamara (+2.04%) |
| Calibration error MACE (lower is better) | **0.04246** | 0.03418 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 79.8% | 79.8% | — |
| ≥2% Drawdown Brier (base rate 4.3%) | **0.042355** | 0.042416 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **94**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002451** | 0.002477 | Thamara (+1.04%) |
| Calibration error MACE (lower is better) | **0.02151** | 0.02742 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.5% | 86.2% | — |
| ≥2% Drawdown Brier (base rate 8.5%) | **0.086592** | 0.093468 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000071** | 0.000025 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **90**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002470** | 0.002387 | EWMA (-3.47%) |
| Calibration error MACE (lower is better) | **0.04198** | 0.03210 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.2% | 91.1% | — |
| ≥2% Drawdown Brier (base rate 27.8%) | **0.295602** | 0.245096 | EWMA |
| ≥5% Drawdown Brier (base rate 2.2%) | **0.027614** | 0.029567 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **74**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002414** | 0.002452 | Thamara (+1.58%) |
| Calibration error MACE (lower is better) | **0.07658** | 0.06456 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.5% | 89.2% | — |
| ≥2% Drawdown Brier (base rate 52.7%) | **0.430014** | 0.309213 | EWMA |
| ≥5% Drawdown Brier (base rate 24.3%) | **0.290147** | 0.229821 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-27T18:00` | $50,171.31 | 91.8% | `3c434e503b9a99` | `911ab395bc3206` |
| ETH/USD | `2026-12-27T18:00` | $1,606.81 | 95.8% | `b882cb21aac582` | `6d03f54e90fc91` |
| BTC/USD | `2026-12-27T22:00` | $49,549.87 | 90.5% | `cdc970eccff46d` | `03004683f1cfed` |
| ETH/USD | `2026-12-27T22:00` | $1,586.00 | 93.3% | `bcddd7e83a4653` | `32eee3b3cf03e1` |
| BTC/USD | `2026-12-28T05:00` | $48,370.78 | 89.3% | `b444a98afdb276` | `c62eea1e11265c` |
| ETH/USD | `2026-12-28T05:00` | $1,555.58 | 91.4% | `1197ad459d6cf4` | `5540f1d177bd69` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
