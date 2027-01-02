# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2027-01-02T06:18:56+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `124` · **SHA-256 Chain Integrity:** `VALID` (`verified 124 chained records`)
- **OpenTimestamps Proof:** `2027-01-02T061848Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **122**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002985** | 0.003032 | Thamara (+1.58%) |
| Calibration error MACE (lower is better) | **0.03002** | 0.03275 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 83.6% | 83.6% | — |
| ≥2% Drawdown Brier (base rate 3.3%) | **0.032639** | 0.032684 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **122**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002569** | 0.002576 | Thamara (+0.25%) |
| Calibration error MACE (lower is better) | **0.01603** | 0.02058 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.0% | 86.1% | — |
| ≥2% Drawdown Brier (base rate 6.6%) | **0.067448** | 0.073893 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000057** | 0.000020 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **118**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002529** | 0.002514 | EWMA (-0.59%) |
| Calibration error MACE (lower is better) | **0.02731** | 0.02603 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.8% | 85.6% | — |
| ≥2% Drawdown Brier (base rate 29.7%) | **0.268200** | 0.236434 | EWMA |
| ≥5% Drawdown Brier (base rate 1.7%) | **0.021272** | 0.022903 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **106**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002112** | 0.002062 | EWMA (-2.42%) |
| Calibration error MACE (lower is better) | **0.05304** | 0.04193 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 93.4% | 92.5% | — |
| ≥2% Drawdown Brier (base rate 55.7%) | **0.389263** | 0.290924 | EWMA |
| ≥5% Drawdown Brier (base rate 17.0%) | **0.263263** | 0.168756 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2027-01-01T16:00` | $49,097.97 | 81.4% | `1ea49940f65956` | `c004e461f50941` |
| ETH/USD | `2027-01-01T16:00` | $1,614.32 | 92.4% | `163c93af4bbf3f` | `f291241e63e958` |
| BTC/USD | `2027-01-01T22:00` | $47,519.25 | 87.6% | `c20b84045b39b2` | `9576274c56b204` |
| ETH/USD | `2027-01-01T22:00` | $1,560.99 | 92.4% | `a5b4e2948f88e3` | `80e616a8e58bde` |
| BTC/USD | `2027-01-02T05:00` | $46,813.01 | 90.2% | `02b71859764ee2` | `d737db6c120a5f` |
| ETH/USD | `2027-01-02T05:00` | $1,524.55 | 93.1% | `ac6cd3042aaa4b` | `4278e14899ebbe` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
