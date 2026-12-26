# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-26T03:02:10+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `78` · **SHA-256 Chain Integrity:** `VALID` (`verified 78 chained records`)
- **OpenTimestamps Proof:** `2026-12-26T030159Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **76**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003730** | 0.003823 | Thamara (+2.44%) |
| Calibration error MACE (lower is better) | **0.04193** | 0.03316 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 77.6% | 79.0% | — |
| ≥2% Drawdown Brier (base rate 5.3%) | **0.052382** | 0.052462 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **76**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002543** | 0.002562 | Thamara (+0.74%) |
| Calibration error MACE (lower is better) | **0.02339** | 0.02678 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.1% | 88.2% | — |
| ≥2% Drawdown Brier (base rate 9.2%) | **0.094184** | 0.102435 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000085** | 0.000031 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **74**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002697** | 0.002644 | EWMA (-2.01%) |
| Calibration error MACE (lower is better) | **0.04354** | 0.03904 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.5% | 90.5% | — |
| ≥2% Drawdown Brier (base rate 32.4%) | **0.306172** | 0.272463 | EWMA |
| ≥5% Drawdown Brier (base rate 2.7%) | **0.033243** | 0.035918 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **60**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002578** | 0.002646 | Thamara (+2.58%) |
| Calibration error MACE (lower is better) | **0.06852** | 0.05926 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 88.3% | 86.7% | — |
| ≥2% Drawdown Brier (base rate 60.0%) | **0.367918** | 0.285226 | EWMA |
| ≥5% Drawdown Brier (base rate 30.0%) | **0.286405** | 0.258402 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-25T02:00` | $49,343.39 | 97.5% | `44132977c80346` | `dd8b8ab01b94e9` |
| ETH/USD | `2026-12-25T02:00` | $1,562.77 | 96.3% | `b4c9671e8e7331` | `d809bfc6057f0b` |
| BTC/USD | `2026-12-25T16:00` | $49,515.72 | 96.1% | `e8be5e747bdd0b` | `e274032a16578f` |
| ETH/USD | `2026-12-25T16:00` | $1,577.45 | 96.3% | `3a351f11ed25eb` | `1ee08b535207df` |
| BTC/USD | `2026-12-26T02:00` | $49,496.39 | 94.4% | `9da7dea4164e22` | `d00d7501c154e1` |
| ETH/USD | `2026-12-26T02:00` | $1,570.61 | 94.8% | `a1683b2cdd75ca` | `ed55e43ad2c8a1` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
