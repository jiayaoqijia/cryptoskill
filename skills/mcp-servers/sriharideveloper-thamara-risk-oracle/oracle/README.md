# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2027-01-01T00:37:41+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `116` · **SHA-256 Chain Integrity:** `VALID` (`verified 116 chained records`)
- **OpenTimestamps Proof:** `2027-01-01T003733Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **114**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003100** | 0.003140 | Thamara (+1.28%) |
| Calibration error MACE (lower is better) | **0.03267** | 0.03365 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 82.5% | 82.5% | — |
| ≥2% Drawdown Brier (base rate 3.5%) | **0.034927** | 0.034977 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **114**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002650** | 0.002653 | Thamara (+0.12%) |
| Calibration error MACE (lower is better) | **0.02261** | 0.02612 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.3% | 85.1% | — |
| ≥2% Drawdown Brier (base rate 7.0%) | **0.071979** | 0.078231 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000060** | 0.000021 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **112**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002512** | 0.002504 | EWMA (-0.33%) |
| Calibration error MACE (lower is better) | **0.03373** | 0.03151 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.2% | 85.7% | — |
| ≥2% Drawdown Brier (base rate 27.7%) | **0.267285** | 0.232934 | EWMA |
| ≥5% Drawdown Brier (base rate 1.8%) | **0.022374** | 0.023985 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **100**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002160** | 0.002115 | EWMA (-2.12%) |
| Calibration error MACE (lower is better) | **0.05333** | 0.04111 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 93.0% | 92.0% | — |
| ≥2% Drawdown Brier (base rate 59.0%) | **0.368518** | 0.289370 | EWMA |
| ≥5% Drawdown Brier (base rate 18.0%) | **0.273060** | 0.177030 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-31T01:00` | $50,801.47 | 96.6% | `1b9f07c388513a` | `74b2310e70d5ee` |
| ETH/USD | `2026-12-31T01:00` | $1,640.27 | 97.0% | `a3ba44f6901bdd` | `1fa7d4d04f02bb` |
| BTC/USD | `2026-12-31T09:00` | $50,827.38 | 93.7% | `e665ce70de2577` | `cb371580f8d2b2` |
| ETH/USD | `2026-12-31T09:00` | $1,632.29 | 93.6% | `5a7bdc58fb23d8` | `f407c8848b32d1` |
| BTC/USD | `2026-12-31T23:00` | $49,316.70 | 91.0% | `255ef6bfbf9d0a` | `1be4cb3c353c65` |
| ETH/USD | `2026-12-31T23:00` | $1,597.61 | 93.6% | `10b86fd5ef8d83` | `13b2d67f9cec31` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
