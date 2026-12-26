# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-26T10:00:36+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `80` · **SHA-256 Chain Integrity:** `VALID` (`verified 80 chained records`)
- **OpenTimestamps Proof:** `2026-12-26T100028Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **78**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003714** | 0.003815 | Thamara (+2.66%) |
| Calibration error MACE (lower is better) | **0.04422** | 0.03852 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 78.2% | 78.2% | — |
| ≥2% Drawdown Brier (base rate 5.1%) | **0.051040** | 0.051117 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **78**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002524** | 0.002542 | Thamara (+0.72%) |
| Calibration error MACE (lower is better) | **0.01994** | 0.02131 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.3% | 88.5% | — |
| ≥2% Drawdown Brier (base rate 9.0%) | **0.091906** | 0.099913 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000083** | 0.000030 | EWMA |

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
Matured forecasts: **62**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002564** | 0.002631 | Thamara (+2.55%) |
| Calibration error MACE (lower is better) | **0.07168** | 0.06272 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.7% | 87.1% | — |
| ≥2% Drawdown Brier (base rate 58.1%) | **0.383884** | 0.293766 | EWMA |
| ≥5% Drawdown Brier (base rate 29.0%) | **0.284150** | 0.255494 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-25T16:00` | $49,515.72 | 96.1% | `e8be5e747bdd0b` | `e274032a16578f` |
| ETH/USD | `2026-12-25T16:00` | $1,577.45 | 96.3% | `3a351f11ed25eb` | `1ee08b535207df` |
| BTC/USD | `2026-12-26T02:00` | $49,496.39 | 94.4% | `9da7dea4164e22` | `d00d7501c154e1` |
| ETH/USD | `2026-12-26T02:00` | $1,570.61 | 94.8% | `a1683b2cdd75ca` | `ed55e43ad2c8a1` |
| BTC/USD | `2026-12-26T09:00` | $48,795.86 | 92.2% | `144ec0c2f3adac` | `7cda79c6afe875` |
| ETH/USD | `2026-12-26T09:00` | $1,558.24 | 93.7% | `14e28efe34ee6f` | `3e40ebb3602f04` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
