# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-23T22:57:57+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `64` · **SHA-256 Chain Integrity:** `VALID` (`verified 64 chained records`)
- **OpenTimestamps Proof:** `2026-12-23T225747Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **62**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004210** | 0.004330 | Thamara (+2.76%) |
| Calibration error MACE (lower is better) | **0.05763** | 0.04509 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 72.6% | 74.2% | — |
| ≥2% Drawdown Brier (base rate 6.5%) | **0.064202** | 0.064308 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **62**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002626** | 0.002627 | Thamara (+0.05%) |
| Calibration error MACE (lower is better) | **0.02007** | 0.02301 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.9% | 88.7% | — |
| ≥2% Drawdown Brier (base rate 8.1%) | **0.090945** | 0.095322 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000099** | 0.000038 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **58**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002835** | 0.002805 | EWMA (-1.08%) |
| Calibration error MACE (lower is better) | **0.05556** | 0.05364 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 87.9% | 87.9% | — |
| ≥2% Drawdown Brier (base rate 36.2%) | **0.321163** | 0.278590 | EWMA |
| ≥5% Drawdown Brier (base rate 3.5%) | **0.041424** | 0.044168 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **44**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002427** | 0.002465 | Thamara (+1.51%) |
| Calibration error MACE (lower is better) | **0.02273** | 0.02525 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 88.6% | 88.6% | — |
| ≥2% Drawdown Brier (base rate 75.0%) | **0.235743** | 0.218087 | EWMA |
| ≥5% Drawdown Brier (base rate 40.9%) | **0.278897** | 0.288550 | Thamara |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-23T09:00` | $47,107.55 | 95.7% | `7cba2e5faf1be4` | `031902daa739ca` |
| ETH/USD | `2026-12-23T09:00` | $1,518.11 | 96.1% | `7ebe60ffbeafb6` | `0626decc753f29` |
| BTC/USD | `2026-12-23T16:00` | $46,698.78 | 91.8% | `7933326b15b320` | `84cb5dc5eb442a` |
| ETH/USD | `2026-12-23T16:00` | $1,500.61 | 94.0% | `71940eaef588b5` | `2613843949fe45` |
| BTC/USD | `2026-12-23T21:00` | $46,907.90 | 92.0% | `7dcb6dcca30f7e` | `ca117dab94eb8b` |
| ETH/USD | `2026-12-23T21:00` | $1,517.18 | 93.9% | `623703594180c6` | `7d690b3b61128c` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
