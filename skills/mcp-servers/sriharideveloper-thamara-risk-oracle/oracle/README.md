# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-31T02:44:22+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `112` · **SHA-256 Chain Integrity:** `VALID` (`verified 112 chained records`)
- **OpenTimestamps Proof:** `2026-12-31T024413Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **110**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003159** | 0.003199 | Thamara (+1.23%) |
| Calibration error MACE (lower is better) | **0.03818** | 0.03515 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 81.8% | 81.8% | — |
| ≥2% Drawdown Brier (base rate 3.6%) | **0.036195** | 0.036247 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **110**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002689** | 0.002690 | Thamara (+0.03%) |
| Calibration error MACE (lower is better) | **0.02121** | 0.02525 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.0% | 84.5% | — |
| ≥2% Drawdown Brier (base rate 7.3%) | **0.074160** | 0.080030 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000061** | 0.000022 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **106**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002397** | 0.002355 | EWMA (-1.78%) |
| Calibration error MACE (lower is better) | **0.02621** | 0.01874 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.5% | 88.7% | — |
| ≥2% Drawdown Brier (base rate 27.4%) | **0.277356** | 0.239069 | EWMA |
| ≥5% Drawdown Brier (base rate 1.9%) | **0.023523** | 0.025120 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **96**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002179** | 0.002134 | EWMA (-2.10%) |
| Calibration error MACE (lower is better) | **0.05093** | 0.03727 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.7% | 91.7% | — |
| ≥2% Drawdown Brier (base rate 59.4%) | **0.367519** | 0.290555 | EWMA |
| ≥5% Drawdown Brier (base rate 18.8%) | **0.279266** | 0.183675 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-30T14:00` | $49,070.37 | 83.9% | `3187681c9b9070` | `0a689bf12ea850` |
| ETH/USD | `2026-12-30T14:00` | $1,584.56 | 87.5% | `3b57b4e5885910` | `da2d352f4a9d9d` |
| BTC/USD | `2026-12-30T20:00` | $48,226.28 | 81.8% | `1814dae8e7a84e` | `a29a45bd05572b` |
| ETH/USD | `2026-12-30T20:00` | $1,557.20 | 86.4% | `b36732ab357524` | `3d01c9fe16f956` |
| BTC/USD | `2026-12-31T01:00` | $50,801.47 | 96.6% | `1b9f07c388513a` | `74b2310e70d5ee` |
| ETH/USD | `2026-12-31T01:00` | $1,640.27 | 97.0% | `a3ba44f6901bdd` | `1fa7d4d04f02bb` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
