# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-24T03:16:36+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `66` · **SHA-256 Chain Integrity:** `VALID` (`verified 66 chained records`)
- **OpenTimestamps Proof:** `2026-12-24T031626Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **64**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004107** | 0.004237 | Thamara (+3.06%) |
| Calibration error MACE (lower is better) | **0.05646** | 0.04431 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 73.4% | 75.0% | — |
| ≥2% Drawdown Brier (base rate 6.2%) | **0.062196** | 0.062298 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **64**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002585** | 0.002593 | Thamara (+0.32%) |
| Calibration error MACE (lower is better) | **0.02153** | 0.02340 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.2% | 89.1% | — |
| ≥2% Drawdown Brier (base rate 7.8%) | **0.088195** | 0.092979 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000096** | 0.000037 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **60**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002782** | 0.002767 | EWMA (-0.52%) |
| Calibration error MACE (lower is better) | **0.05185** | 0.05000 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.3% | 88.3% | — |
| ≥2% Drawdown Brier (base rate 35.0%) | **0.322252** | 0.280086 | EWMA |
| ≥5% Drawdown Brier (base rate 3.3%) | **0.040190** | 0.043519 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **46**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002377** | 0.002415 | Thamara (+1.59%) |
| Calibration error MACE (lower is better) | **0.02415** | 0.02899 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 89.1% | 89.1% | — |
| ≥2% Drawdown Brier (base rate 76.1%) | **0.225728** | 0.212609 | EWMA |
| ≥5% Drawdown Brier (base rate 39.1%) | **0.277166** | 0.280902 | Thamara |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-23T16:00` | $46,698.78 | 91.8% | `7933326b15b320` | `84cb5dc5eb442a` |
| ETH/USD | `2026-12-23T16:00` | $1,500.61 | 94.0% | `71940eaef588b5` | `2613843949fe45` |
| BTC/USD | `2026-12-23T21:00` | $46,907.90 | 92.0% | `7dcb6dcca30f7e` | `ca117dab94eb8b` |
| ETH/USD | `2026-12-23T21:00` | $1,517.18 | 93.9% | `623703594180c6` | `7d690b3b61128c` |
| BTC/USD | `2026-12-24T02:00` | $47,114.98 | 89.0% | `be69253f1c8e99` | `2e9b326d750085` |
| ETH/USD | `2026-12-24T02:00` | $1,533.07 | 94.5% | `dc7f785ee7c0ad` | `2bdf4ef9bb5dd8` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
