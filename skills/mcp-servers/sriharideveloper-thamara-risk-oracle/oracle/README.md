# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-23T10:01:54+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `60` · **SHA-256 Chain Integrity:** `VALID` (`verified 60 chained records`)
- **OpenTimestamps Proof:** `2026-12-23T100143Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **58**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004385** | 0.004488 | Thamara (+2.28%) |
| Calibration error MACE (lower is better) | **0.06023** | 0.05065 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 70.7% | 72.4% | — |
| ≥2% Drawdown Brier (base rate 6.9%) | **0.068627** | 0.068718 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **58**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002682** | 0.002666 | EWMA (-0.62%) |
| Calibration error MACE (lower is better) | **0.02184** | 0.02444 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.4% | 87.9% | — |
| ≥2% Drawdown Brier (base rate 8.6%) | **0.096704** | 0.098407 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000104** | 0.000040 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **54**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002932** | 0.002864 | EWMA (-2.38%) |
| Calibration error MACE (lower is better) | **0.06173** | 0.05967 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 87.0% | 87.0% | — |
| ≥2% Drawdown Brier (base rate 38.9%) | **0.301001** | 0.269645 | EWMA |
| ≥5% Drawdown Brier (base rate 3.7%) | **0.042505** | 0.043418 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **40**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002544** | 0.002573 | Thamara (+1.15%) |
| Calibration error MACE (lower is better) | **0.02500** | 0.02222 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 87.5% | 87.5% | — |
| ≥2% Drawdown Brier (base rate 72.5%) | **0.258577** | 0.231310 | EWMA |
| ≥5% Drawdown Brier (base rate 42.5%) | **0.286456** | 0.298464 | Thamara |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-22T20:00` | $47,003.96 | 97.0% | `001bd484a564d6` | `b07d8139993380` |
| ETH/USD | `2026-12-22T20:00` | $1,524.16 | 97.2% | `799a050d2ec085` | `76edead2a296df` |
| BTC/USD | `2026-12-23T01:00` | $47,169.16 | 97.5% | `ec8b900157a540` | `416f17ad1ac6cd` |
| ETH/USD | `2026-12-23T01:00` | $1,522.64 | 97.3% | `dd0b2b85502b22` | `41071f4460b0c6` |
| BTC/USD | `2026-12-23T09:00` | $47,107.55 | 95.7% | `7cba2e5faf1be4` | `031902daa739ca` |
| ETH/USD | `2026-12-23T09:00` | $1,518.11 | 96.1% | `7ebe60ffbeafb6` | `0626decc753f29` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
