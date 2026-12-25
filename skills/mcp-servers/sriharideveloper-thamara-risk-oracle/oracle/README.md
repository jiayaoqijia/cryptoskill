# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-25T17:47:52+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `76` · **SHA-256 Chain Integrity:** `VALID` (`verified 76 chained records`)
- **OpenTimestamps Proof:** `2026-12-25T174742Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **74**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003789** | 0.003886 | Thamara (+2.51%) |
| Calibration error MACE (lower is better) | **0.04102** | 0.03351 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 77.0% | 78.4% | — |
| ≥2% Drawdown Brier (base rate 5.4%) | **0.053797** | 0.053880 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **74**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002576** | 0.002599 | Thamara (+0.90%) |
| Calibration error MACE (lower is better) | **0.02553** | 0.02955 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.9% | 87.8% | — |
| ≥2% Drawdown Brier (base rate 9.5%) | **0.096509** | 0.105039 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000087** | 0.000032 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **72**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002732** | 0.002682 | EWMA (-1.85%) |
| Calibration error MACE (lower is better) | **0.04475** | 0.04012 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.3% | 90.3% | — |
| ≥2% Drawdown Brier (base rate 33.3%) | **0.303877** | 0.275173 | EWMA |
| ≥5% Drawdown Brier (base rate 2.8%) | **0.034064** | 0.036862 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **56**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002596** | 0.002660 | Thamara (+2.43%) |
| Calibration error MACE (lower is better) | **0.06151** | 0.05556 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 87.5% | 85.7% | — |
| ≥2% Drawdown Brier (base rate 64.3%) | **0.327477** | 0.260312 | EWMA |
| ≥5% Drawdown Brier (base rate 32.1%) | **0.279639** | 0.257448 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-24T21:00` | $48,574.03 | 96.4% | `bda767746c9991` | `397a2eca434379` |
| ETH/USD | `2026-12-24T21:00` | $1,547.78 | 95.7% | `ae38e1be5e843e` | `fac59867906add` |
| BTC/USD | `2026-12-25T02:00` | $49,343.39 | 97.5% | `44132977c80346` | `dd8b8ab01b94e9` |
| ETH/USD | `2026-12-25T02:00` | $1,562.77 | 96.3% | `b4c9671e8e7331` | `d809bfc6057f0b` |
| BTC/USD | `2026-12-25T16:00` | $49,515.72 | 96.1% | `e8be5e747bdd0b` | `e274032a16578f` |
| ETH/USD | `2026-12-25T16:00` | $1,577.45 | 96.3% | `3a351f11ed25eb` | `1ee08b535207df` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
