# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-29T23:40:28+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `104` · **SHA-256 Chain Integrity:** `VALID` (`verified 104 chained records`)
- **OpenTimestamps Proof:** `2026-12-29T234018Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **102**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003219** | 0.003280 | Thamara (+1.86%) |
| Calibration error MACE (lower is better) | **0.03529** | 0.03420 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 81.4% | 81.4% | — |
| ≥2% Drawdown Brier (base rate 3.9%) | **0.039034** | 0.039089 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **102**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002361** | 0.002381 | Thamara (+0.81%) |
| Calibration error MACE (lower is better) | **0.01834** | 0.02357 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 93.1% | 87.2% | — |
| ≥2% Drawdown Brier (base rate 7.8%) | **0.079892** | 0.086167 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000066** | 0.000023 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **100**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002447** | 0.002399 | EWMA (-2.00%) |
| Calibration error MACE (lower is better) | **0.02667** | 0.01667 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.0% | 89.0% | — |
| ≥2% Drawdown Brier (base rate 29.0%) | **0.286135** | 0.249151 | EWMA |
| ≥5% Drawdown Brier (base rate 2.0%) | **0.024908** | 0.026611 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **88**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002261** | 0.002245 | EWMA (-0.71%) |
| Calibration error MACE (lower is better) | **0.05808** | 0.04293 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.0% | 90.9% | — |
| ≥2% Drawdown Brier (base rate 58.0%) | **0.381983** | 0.293615 | EWMA |
| ≥5% Drawdown Brier (base rate 20.4%) | **0.285941** | 0.199139 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-29T00:00` | $48,890.41 | 84.8% | `afb7f1d28df8d4` | `6368b8335328c8` |
| ETH/USD | `2026-12-29T00:00` | $1,567.70 | 91.4% | `351179a2a92cd1` | `bffcce2efc8c87` |
| BTC/USD | `2026-12-29T08:00` | $48,631.21 | 84.3% | `30916194fc6cc8` | `4b0556811c6a94` |
| ETH/USD | `2026-12-29T08:00` | $1,558.99 | 89.3% | `893f413e1573cd` | `e5359ec0cc55ba` |
| BTC/USD | `2026-12-29T22:00` | $48,108.57 | 78.4% | `67b6fc44a897d3` | `470e26ce6ac44c` |
| ETH/USD | `2026-12-29T22:00` | $1,537.28 | 86.5% | `ca8a6e683bfda6` | `fcc9de96be94df` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
