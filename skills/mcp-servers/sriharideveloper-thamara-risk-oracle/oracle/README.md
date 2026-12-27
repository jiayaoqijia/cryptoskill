# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-27T07:16:41+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `88` · **SHA-256 Chain Integrity:** `VALID` (`verified 88 chained records`)
- **OpenTimestamps Proof:** `2026-12-27T071632Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **86**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003558** | 0.003639 | Thamara (+2.23%) |
| Calibration error MACE (lower is better) | **0.04196** | 0.03680 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 77.9% | 77.9% | — |
| ≥2% Drawdown Brier (base rate 4.7%) | **0.046294** | 0.046362 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **86**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002423** | 0.002419 | EWMA (-0.15%) |
| Calibration error MACE (lower is better) | **0.02403** | 0.02134 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 93.0% | 89.5% | — |
| ≥2% Drawdown Brier (base rate 8.1%) | **0.083630** | 0.090722 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000077** | 0.000028 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **80**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002601** | 0.002533 | EWMA (-2.66%) |
| Calibration error MACE (lower is better) | **0.04306** | 0.03611 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.2% | 91.2% | — |
| ≥2% Drawdown Brier (base rate 30.0%) | **0.306394** | 0.261157 | EWMA |
| ≥5% Drawdown Brier (base rate 2.5%) | **0.030928** | 0.033260 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **68**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002496** | 0.002552 | Thamara (+2.21%) |
| Calibration error MACE (lower is better) | **0.07843** | 0.06699 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 89.7% | 88.2% | — |
| ≥2% Drawdown Brier (base rate 54.4%) | **0.413197** | 0.304283 | EWMA |
| ≥5% Drawdown Brier (base rate 26.5%) | **0.279450** | 0.241707 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-26T19:00` | $49,467.71 | 92.3% | `bd06c778c26114` | `6716ee41279c7c` |
| ETH/USD | `2026-12-26T19:00` | $1,579.78 | 93.6% | `3284f9bae15642` | `c4686e0cd29d15` |
| BTC/USD | `2026-12-26T23:00` | $49,306.25 | 89.9% | `c8e02b0f5fe06f` | `6c2192ea48cf13` |
| ETH/USD | `2026-12-26T23:00` | $1,578.05 | 93.2% | `c5dee9514db187` | `efd0870ed776a4` |
| BTC/USD | `2026-12-27T06:00` | $49,297.21 | 86.3% | `4a18fea56f2467` | `3f9a7cca7e53ce` |
| ETH/USD | `2026-12-27T06:00` | $1,581.08 | 92.7% | `b9b962c69a3b87` | `ac616d3b80d187` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
