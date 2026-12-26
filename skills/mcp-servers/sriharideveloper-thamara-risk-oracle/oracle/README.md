# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-26T16:27:03+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `82` · **SHA-256 Chain Integrity:** `VALID` (`verified 82 chained records`)
- **OpenTimestamps Proof:** `2026-12-26T162655Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **80**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003762** | 0.003843 | Thamara (+2.11%) |
| Calibration error MACE (lower is better) | **0.04778** | 0.03806 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 76.2% | 76.2% | — |
| ≥2% Drawdown Brier (base rate 5.0%) | **0.049764** | 0.049839 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **80**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002527** | 0.002533 | Thamara (+0.23%) |
| Calibration error MACE (lower is better) | **0.02500** | 0.02444 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.5% | 88.8% | — |
| ≥2% Drawdown Brier (base rate 8.8%) | **0.089727** | 0.097471 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000081** | 0.000030 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **76**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002663** | 0.002606 | EWMA (-2.19%) |
| Calibration error MACE (lower is better) | **0.03947** | 0.03509 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.8% | 90.8% | — |
| ≥2% Drawdown Brier (base rate 31.6%) | **0.307361** | 0.268987 | EWMA |
| ≥5% Drawdown Brier (base rate 2.6%) | **0.032465** | 0.034994 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **64**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002551** | 0.002614 | Thamara (+2.40%) |
| Calibration error MACE (lower is better) | **0.07639** | 0.06597 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.1% | 87.5% | — |
| ≥2% Drawdown Brier (base rate 56.2%) | **0.398884** | 0.300501 | EWMA |
| ≥5% Drawdown Brier (base rate 28.1%) | **0.281825** | 0.251541 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-26T02:00` | $49,496.39 | 94.4% | `9da7dea4164e22` | `d00d7501c154e1` |
| ETH/USD | `2026-12-26T02:00` | $1,570.61 | 94.8% | `a1683b2cdd75ca` | `ed55e43ad2c8a1` |
| BTC/USD | `2026-12-26T09:00` | $48,795.86 | 92.2% | `144ec0c2f3adac` | `7cda79c6afe875` |
| ETH/USD | `2026-12-26T09:00` | $1,558.24 | 93.7% | `14e28efe34ee6f` | `3e40ebb3602f04` |
| BTC/USD | `2026-12-26T15:00` | $49,340.01 | 93.0% | `ce83fb3a71032a` | `548559ced2e687` |
| ETH/USD | `2026-12-26T15:00` | $1,573.98 | 94.9% | `c7c37024f5119b` | `50067e5f311554` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
