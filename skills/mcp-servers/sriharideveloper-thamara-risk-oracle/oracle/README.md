# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-21T08:56:10+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `46` · **SHA-256 Chain Integrity:** `VALID` (`verified 46 chained records`)
- **OpenTimestamps Proof:** `2026-12-21T085601Z_batch.json.ots` (`upgraded: 22` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **44**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004316** | 0.004435 | Thamara (+2.70%) |
| Calibration error MACE (lower is better) | **0.06293** | 0.05030 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 70.5% | 75.0% | — |
| ≥2% Drawdown Brier (base rate 6.8%) | **0.067588** | 0.067751 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000001** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **44**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002918** | 0.002885 | EWMA (-1.14%) |
| Calibration error MACE (lower is better) | **0.03788** | 0.03960 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 88.6% | 84.1% | — |
| ≥2% Drawdown Brier (base rate 9.1%) | **0.095267** | 0.099538 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000074** | 0.000021 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **38**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002841** | 0.002782 | EWMA (-2.11%) |
| Calibration error MACE (lower is better) | **0.06140** | 0.04971 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 86.8% | 86.8% | — |
| ≥2% Drawdown Brier (base rate 31.6%) | **0.309120** | 0.275206 | EWMA |
| ≥5% Drawdown Brier (base rate 5.3%) | **0.058155** | 0.059789 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **20**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003328** | 0.003321 | EWMA (-0.22%) |
| Calibration error MACE (lower is better) | **0.12778** | 0.10000 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 75.0% | 75.0% | — |
| ≥2% Drawdown Brier (base rate 65.0%) | **0.326681** | 0.252972 | EWMA |
| ≥5% Drawdown Brier (base rate 35.0%) | **0.323030** | 0.276214 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-20T21:00` | $46,366.00 | 88.8% | `3563a3957680e8` | `d92a5a7b5409e7` |
| ETH/USD | `2026-12-20T21:00` | $1,536.33 | 93.3% | `c1f09f6f8e5ba3` | `83d19b8ee784f9` |
| BTC/USD | `2026-12-21T01:00` | $46,058.57 | 91.0% | `b5187bde6d924c` | `8341e6742d977a` |
| ETH/USD | `2026-12-21T01:00` | $1,518.29 | 93.2% | `316a427a6f6e0d` | `5720095707175d` |
| BTC/USD | `2026-12-21T07:00` | $45,939.57 | 91.2% | `30381e9291e8c1` | `b1d2fc5362f40c` |
| ETH/USD | `2026-12-21T07:00` | $1,523.00 | 94.4% | `aab5b2a627b95e` | `d6c1e7fc333de2` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
