# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-23T02:22:42+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `58` · **SHA-256 Chain Integrity:** `VALID` (`verified 58 chained records`)
- **OpenTimestamps Proof:** `2026-12-23T022233Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **56**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004477** | 0.004564 | Thamara (+1.91%) |
| Calibration error MACE (lower is better) | **0.06762** | 0.05571 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 69.6% | 71.4% | — |
| ≥2% Drawdown Brier (base rate 7.1%) | **0.071069** | 0.071013 | EWMA |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **56**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002724** | 0.002688 | EWMA (-1.33%) |
| Calibration error MACE (lower is better) | **0.02738** | 0.02841 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.1% | 87.5% | — |
| ≥2% Drawdown Brier (base rate 8.9%) | **0.098886** | 0.097420 | EWMA |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000105** | 0.000023 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **52**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002911** | 0.002838 | EWMA (-2.56%) |
| Calibration error MACE (lower is better) | **0.06197** | 0.05983 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 86.5% | 86.5% | — |
| ≥2% Drawdown Brier (base rate 40.4%) | **0.303771** | 0.271749 | EWMA |
| ≥5% Drawdown Brier (base rate 3.9%) | **0.044009** | 0.044886 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **36**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002675** | 0.002724 | Thamara (+1.78%) |
| Calibration error MACE (lower is better) | **0.03519** | 0.02593 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 86.1% | 86.1% | — |
| ≥2% Drawdown Brier (base rate 69.4%) | **0.286427** | 0.241028 | EWMA |
| ≥5% Drawdown Brier (base rate 41.7%) | **0.297502** | 0.300286 | Thamara |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-22T15:00` | $45,513.75 | 91.5% | `19e346658d3435` | `3705edbf612cec` |
| ETH/USD | `2026-12-22T15:00` | $1,474.36 | 92.9% | `0a262bb6d67553` | `fca0d722740133` |
| BTC/USD | `2026-12-22T20:00` | $47,003.96 | 97.0% | `001bd484a564d6` | `b07d8139993380` |
| ETH/USD | `2026-12-22T20:00` | $1,524.16 | 97.2% | `799a050d2ec085` | `76edead2a296df` |
| BTC/USD | `2026-12-23T01:00` | $47,169.16 | 97.5% | `ec8b900157a540` | `416f17ad1ac6cd` |
| ETH/USD | `2026-12-23T01:00` | $1,522.64 | 97.3% | `dd0b2b85502b22` | `41071f4460b0c6` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
