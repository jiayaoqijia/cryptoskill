# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-21T18:58:53+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `48` · **SHA-256 Chain Integrity:** `VALID` (`verified 48 chained records`)
- **OpenTimestamps Proof:** `2026-12-21T185844Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **46**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004646** | 0.004740 | Thamara (+1.98%) |
| Calibration error MACE (lower is better) | **0.07556** | 0.06831 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 67.4% | 71.7% | — |
| ≥2% Drawdown Brier (base rate 8.7%) | **0.086107** | 0.086345 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000001** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **46**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002945** | 0.002906 | EWMA (-1.34%) |
| Calibration error MACE (lower is better) | **0.03816** | 0.04135 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 89.1% | 84.8% | — |
| ≥2% Drawdown Brier (base rate 10.9%) | **0.108792** | 0.110859 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000071** | 0.000020 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **44**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002821** | 0.002762 | EWMA (-2.15%) |
| Calibration error MACE (lower is better) | **0.06313** | 0.05808 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.6% | 88.6% | — |
| ≥2% Drawdown Brier (base rate 40.9%) | **0.308250** | 0.277763 | EWMA |
| ≥5% Drawdown Brier (base rate 4.5%) | **0.050540** | 0.052310 | Thamara |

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
| BTC/USD | `2026-12-21T01:00` | $46,058.57 | 91.0% | `b5187bde6d924c` | `8341e6742d977a` |
| ETH/USD | `2026-12-21T01:00` | $1,518.29 | 93.2% | `316a427a6f6e0d` | `5720095707175d` |
| BTC/USD | `2026-12-21T07:00` | $45,939.57 | 91.2% | `30381e9291e8c1` | `b1d2fc5362f40c` |
| ETH/USD | `2026-12-21T07:00` | $1,523.00 | 94.4% | `aab5b2a627b95e` | `d6c1e7fc333de2` |
| BTC/USD | `2026-12-21T17:00` | $44,819.79 | 93.2% | `b8acef96a7b6dd` | `283630c5fce218` |
| ETH/USD | `2026-12-21T17:00` | $1,477.95 | 94.7% | `08a890dc06c8b1` | `39a785502be43b` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
