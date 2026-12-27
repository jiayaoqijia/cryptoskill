# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-26T20:55:15+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `84` · **SHA-256 Chain Integrity:** `VALID` (`verified 84 chained records`)
- **OpenTimestamps Proof:** `2026-12-26T205507Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **82**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003694** | 0.003773 | Thamara (+2.09%) |
| Calibration error MACE (lower is better) | **0.04439** | 0.03626 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 76.8% | 76.8% | — |
| ≥2% Drawdown Brier (base rate 4.9%) | **0.048551** | 0.048623 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **82**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002495** | 0.002496 | Thamara (+0.04%) |
| Calibration error MACE (lower is better) | **0.02602** | 0.02472 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.7% | 89.0% | — |
| ≥2% Drawdown Brier (base rate 8.5%) | **0.087627** | 0.095129 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000080** | 0.000029 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **78**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002629** | 0.002567 | EWMA (-2.42%) |
| Calibration error MACE (lower is better) | **0.03989** | 0.03561 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.0% | 91.0% | — |
| ≥2% Drawdown Brier (base rate 30.8%) | **0.306901** | 0.265220 | EWMA |
| ≥5% Drawdown Brier (base rate 2.6%) | **0.031678** | 0.034108 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **66**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002533** | 0.002592 | Thamara (+2.28%) |
| Calibration error MACE (lower is better) | **0.07912** | 0.06734 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.4% | 87.9% | — |
| ≥2% Drawdown Brier (base rate 54.5%) | **0.412326** | 0.305174 | EWMA |
| ≥5% Drawdown Brier (base rate 27.3%) | **0.278939** | 0.246530 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-26T09:00` | $48,795.86 | 92.2% | `144ec0c2f3adac` | `7cda79c6afe875` |
| ETH/USD | `2026-12-26T09:00` | $1,558.24 | 93.7% | `14e28efe34ee6f` | `3e40ebb3602f04` |
| BTC/USD | `2026-12-26T15:00` | $49,340.01 | 93.0% | `ce83fb3a71032a` | `548559ced2e687` |
| ETH/USD | `2026-12-26T15:00` | $1,573.98 | 94.9% | `c7c37024f5119b` | `50067e5f311554` |
| BTC/USD | `2026-12-26T19:00` | $49,467.71 | 92.3% | `bd06c778c26114` | `6716ee41279c7c` |
| ETH/USD | `2026-12-26T19:00` | $1,579.78 | 93.6% | `3284f9bae15642` | `c4686e0cd29d15` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
