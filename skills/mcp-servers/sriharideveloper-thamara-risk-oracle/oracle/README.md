# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-22T01:27:24+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `50` · **SHA-256 Chain Integrity:** `VALID` (`verified 50 chained records`)
- **OpenTimestamps Proof:** `2026-12-22T012714Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **48**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004507** | 0.004601 | Thamara (+2.03%) |
| Calibration error MACE (lower is better) | **0.07093** | 0.06630 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 68.8% | 72.9% | — |
| ≥2% Drawdown Brier (base rate 8.3%) | **0.082522** | 0.082748 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000001** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **48**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002879** | 0.002837 | EWMA (-1.48%) |
| Calibration error MACE (lower is better) | **0.03333** | 0.03602 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 89.6% | 85.4% | — |
| ≥2% Drawdown Brier (base rate 10.4%) | **0.104949** | 0.106992 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000070** | 0.000019 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **46**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002794** | 0.002732 | EWMA (-2.25%) |
| Calibration error MACE (lower is better) | **0.06522** | 0.06039 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.1% | 89.1% | — |
| ≥2% Drawdown Brier (base rate 43.5%) | **0.306484** | 0.279493 | EWMA |
| ≥5% Drawdown Brier (base rate 4.3%) | **0.048500** | 0.050188 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **26**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002878** | 0.002965 | Thamara (+2.93%) |
| Calibration error MACE (lower is better) | **0.08718** | 0.06581 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 80.8% | 80.8% | — |
| ≥2% Drawdown Brier (base rate 57.7%) | **0.395149** | 0.289783 | EWMA |
| ≥5% Drawdown Brier (base rate 26.9%) | **0.332231** | 0.264047 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-21T07:00` | $45,939.57 | 91.2% | `30381e9291e8c1` | `b1d2fc5362f40c` |
| ETH/USD | `2026-12-21T07:00` | $1,523.00 | 94.4% | `aab5b2a627b95e` | `d6c1e7fc333de2` |
| BTC/USD | `2026-12-21T17:00` | $44,819.79 | 93.2% | `b8acef96a7b6dd` | `283630c5fce218` |
| ETH/USD | `2026-12-21T17:00` | $1,477.95 | 94.7% | `08a890dc06c8b1` | `39a785502be43b` |
| BTC/USD | `2026-12-22T00:00` | $44,972.41 | 90.7% | `de4723b83e11a1` | `54a0e1398b1ce2` |
| ETH/USD | `2026-12-22T00:00` | $1,483.22 | 93.3% | `39c29c7c9e0c6f` | `9527c0a4c530d7` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
