# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-24T10:38:34+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `68` · **SHA-256 Chain Integrity:** `VALID` (`verified 68 chained records`)
- **OpenTimestamps Proof:** `2026-12-24T103824Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **66**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004016** | 0.004146 | Thamara (+3.15%) |
| Calibration error MACE (lower is better) | **0.05199** | 0.04189 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 74.2% | 75.8% | — |
| ≥2% Drawdown Brier (base rate 6.1%) | **0.060312** | 0.060411 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **66**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002551** | 0.002560 | Thamara (+0.37%) |
| Calibration error MACE (lower is better) | **0.02458** | 0.02545 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.4% | 89.4% | — |
| ≥2% Drawdown Brier (base rate 7.6%) | **0.085565** | 0.090423 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000093** | 0.000036 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **62**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002805** | 0.002784 | EWMA (-0.74%) |
| Calibration error MACE (lower is better) | **0.05376** | 0.05018 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.7% | 88.7% | — |
| ≥2% Drawdown Brier (base rate 33.9%) | **0.319316** | 0.279435 | EWMA |
| ≥5% Drawdown Brier (base rate 3.2%) | **0.038966** | 0.042441 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **48**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002406** | 0.002447 | Thamara (+1.69%) |
| Calibration error MACE (lower is better) | **0.03009** | 0.03009 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 89.6% | 89.6% | — |
| ≥2% Drawdown Brier (base rate 72.9%) | **0.253118** | 0.224059 | EWMA |
| ≥5% Drawdown Brier (base rate 37.5%) | **0.278215** | 0.273988 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-23T21:00` | $46,907.90 | 92.0% | `7dcb6dcca30f7e` | `ca117dab94eb8b` |
| ETH/USD | `2026-12-23T21:00` | $1,517.18 | 93.9% | `623703594180c6` | `7d690b3b61128c` |
| BTC/USD | `2026-12-24T02:00` | $47,114.98 | 89.0% | `be69253f1c8e99` | `2e9b326d750085` |
| ETH/USD | `2026-12-24T02:00` | $1,533.07 | 94.5% | `dc7f785ee7c0ad` | `2bdf4ef9bb5dd8` |
| BTC/USD | `2026-12-24T09:00` | $48,196.71 | 94.0% | `2ce6c561bea169` | `11c55ccdde6f17` |
| ETH/USD | `2026-12-24T09:00` | $1,571.65 | 97.1% | `4c1d039449b756` | `9e981b8cfd5d47` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
