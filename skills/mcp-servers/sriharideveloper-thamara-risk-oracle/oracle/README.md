# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2027-01-01T08:21:43+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `118` · **SHA-256 Chain Integrity:** `VALID` (`verified 118 chained records`)
- **OpenTimestamps Proof:** `2027-01-01T082135Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **116**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003066** | 0.003112 | Thamara (+1.45%) |
| Calibration error MACE (lower is better) | **0.03149** | 0.03437 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 82.8% | 82.8% | — |
| ≥2% Drawdown Brier (base rate 3.5%) | **0.034326** | 0.034374 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **116**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002625** | 0.002631 | Thamara (+0.26%) |
| Calibration error MACE (lower is better) | **0.02088** | 0.02414 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.5% | 85.3% | — |
| ≥2% Drawdown Brier (base rate 6.9%) | **0.070790** | 0.077196 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000059** | 0.000021 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **114**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002520** | 0.002509 | EWMA (-0.41%) |
| Calibration error MACE (lower is better) | **0.03216** | 0.03092 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.3% | 86.0% | — |
| ≥2% Drawdown Brier (base rate 28.9%) | **0.266778** | 0.234083 | EWMA |
| ≥5% Drawdown Brier (base rate 1.8%) | **0.021990** | 0.023630 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **102**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002142** | 0.002093 | EWMA (-2.35%) |
| Calibration error MACE (lower is better) | **0.05359** | 0.04139 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 93.1% | 92.2% | — |
| ≥2% Drawdown Brier (base rate 57.8%) | **0.376088** | 0.289730 | EWMA |
| ≥5% Drawdown Brier (base rate 17.6%) | **0.270036** | 0.173971 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-31T09:00` | $50,827.38 | 93.7% | `e665ce70de2577` | `cb371580f8d2b2` |
| ETH/USD | `2026-12-31T09:00` | $1,632.29 | 93.6% | `5a7bdc58fb23d8` | `f407c8848b32d1` |
| BTC/USD | `2026-12-31T23:00` | $49,316.70 | 91.0% | `255ef6bfbf9d0a` | `1be4cb3c353c65` |
| ETH/USD | `2026-12-31T23:00` | $1,597.61 | 93.6% | `10b86fd5ef8d83` | `13b2d67f9cec31` |
| BTC/USD | `2027-01-01T07:00` | $49,351.62 | 87.2% | `3455d5bbc8ab01` | `9dee287c866454` |
| ETH/USD | `2027-01-01T07:00` | $1,598.20 | 91.9% | `f3e4bd04c28f1a` | `67e57303f641fa` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
