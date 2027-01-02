# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2027-01-01T23:39:39+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `122` · **SHA-256 Chain Integrity:** `VALID` (`verified 122 chained records`)
- **OpenTimestamps Proof:** `2027-01-01T233930Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **120**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002993** | 0.003044 | Thamara (+1.69%) |
| Calibration error MACE (lower is better) | **0.02833** | 0.03296 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 83.3% | 83.3% | — |
| ≥2% Drawdown Brier (base rate 3.3%) | **0.033182** | 0.033228 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **120**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002579** | 0.002587 | Thamara (+0.32%) |
| Calibration error MACE (lower is better) | **0.01852** | 0.02315 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.8% | 85.8% | — |
| ≥2% Drawdown Brier (base rate 6.7%) | **0.068466** | 0.074762 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000058** | 0.000020 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **116**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002498** | 0.002491 | EWMA (-0.29%) |
| Calibration error MACE (lower is better) | **0.03065** | 0.02939 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.5% | 86.2% | — |
| ≥2% Drawdown Brier (base rate 28.4%) | **0.266287** | 0.233610 | EWMA |
| ≥5% Drawdown Brier (base rate 1.7%) | **0.021629** | 0.023288 | Thamara |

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
| BTC/USD | `2027-01-01T07:00` | $49,351.62 | 87.2% | `3455d5bbc8ab01` | `9dee287c866454` |
| ETH/USD | `2027-01-01T07:00` | $1,598.20 | 91.9% | `f3e4bd04c28f1a` | `67e57303f641fa` |
| BTC/USD | `2027-01-01T16:00` | $49,097.97 | 81.4% | `1ea49940f65956` | `c004e461f50941` |
| ETH/USD | `2027-01-01T16:00` | $1,614.32 | 92.4% | `163c93af4bbf3f` | `f291241e63e958` |
| BTC/USD | `2027-01-01T22:00` | $47,519.25 | 87.6% | `c20b84045b39b2` | `9576274c56b204` |
| ETH/USD | `2027-01-01T22:00` | $1,560.99 | 92.4% | `a5b4e2948f88e3` | `80e616a8e58bde` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
