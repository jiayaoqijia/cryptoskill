# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-30T21:25:49+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `110` · **SHA-256 Chain Integrity:** `VALID` (`verified 110 chained records`)
- **OpenTimestamps Proof:** `2026-12-30T212539Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **108**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003119** | 0.003166 | Thamara (+1.48%) |
| Calibration error MACE (lower is better) | **0.03560** | 0.03457 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 82.4% | 82.4% | — |
| ≥2% Drawdown Brier (base rate 3.7%) | **0.036866** | 0.036918 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **108**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002350** | 0.002350 | EWMA (-0.01%) |
| Calibration error MACE (lower is better) | **0.01704** | 0.02218 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.7% | 86.1% | — |
| ≥2% Drawdown Brier (base rate 7.4%) | **0.075522** | 0.081500 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000062** | 0.000022 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **104**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002423** | 0.002380 | EWMA (-1.82%) |
| Calibration error MACE (lower is better) | **0.02671** | 0.02021 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.3% | 88.5% | — |
| ≥2% Drawdown Brier (base rate 27.9%) | **0.279730** | 0.241166 | EWMA |
| ≥5% Drawdown Brier (base rate 1.9%) | **0.023966** | 0.025588 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **94**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002201** | 0.002161 | EWMA (-1.88%) |
| Calibration error MACE (lower is better) | **0.05083** | 0.03641 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.5% | 91.5% | — |
| ≥2% Drawdown Brier (base rate 60.6%) | **0.357962** | 0.290130 | EWMA |
| ≥5% Drawdown Brier (base rate 19.1%) | **0.282230** | 0.187152 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-30T05:00` | $48,631.29 | 85.0% | `e9ea787bcdc02f` | `4b8a020838a606` |
| ETH/USD | `2026-12-30T05:00` | $1,573.68 | 90.4% | `0fcd1704e05619` | `60d886b8a066ac` |
| BTC/USD | `2026-12-30T14:00` | $49,070.37 | 83.9% | `3187681c9b9070` | `0a689bf12ea850` |
| ETH/USD | `2026-12-30T14:00` | $1,584.56 | 87.5% | `3b57b4e5885910` | `da2d352f4a9d9d` |
| BTC/USD | `2026-12-30T20:00` | $48,226.28 | 81.8% | `1814dae8e7a84e` | `a29a45bd05572b` |
| ETH/USD | `2026-12-30T20:00` | $1,557.20 | 86.4% | `b36732ab357524` | `3d01c9fe16f956` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
