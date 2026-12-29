# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-29T01:55:44+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `100` · **SHA-256 Chain Integrity:** `VALID` (`verified 100 chained records`)
- **OpenTimestamps Proof:** `2026-12-29T015535Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **98**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003312** | 0.003378 | Thamara (+1.95%) |
| Calibration error MACE (lower is better) | **0.04041** | 0.03474 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 80.6% | 80.6% | — |
| ≥2% Drawdown Brier (base rate 4.1%) | **0.040626** | 0.040685 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **98**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002407** | 0.002429 | Thamara (+0.92%) |
| Calibration error MACE (lower is better) | **0.01973** | 0.02540 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.9% | 86.7% | — |
| ≥2% Drawdown Brier (base rate 8.2%) | **0.083111** | 0.089667 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000068** | 0.000024 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **96**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002491** | 0.002450 | EWMA (-1.67%) |
| Calibration error MACE (lower is better) | **0.02778** | 0.01745 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.6% | 88.5% | — |
| ≥2% Drawdown Brier (base rate 30.2%) | **0.292639** | 0.257408 | EWMA |
| ≥5% Drawdown Brier (base rate 2.1%) | **0.025929** | 0.027720 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **78**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002371** | 0.002394 | Thamara (+0.99%) |
| Calibration error MACE (lower is better) | **0.06980** | 0.05840 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.0% | 89.7% | — |
| ≥2% Drawdown Brier (base rate 55.1%) | **0.408073** | 0.299757 | EWMA |
| ≥5% Drawdown Brier (base rate 23.1%) | **0.292223** | 0.221390 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-28T05:00` | $48,370.78 | 89.3% | `b444a98afdb276` | `c62eea1e11265c` |
| ETH/USD | `2026-12-28T05:00` | $1,555.58 | 91.4% | `1197ad459d6cf4` | `5540f1d177bd69` |
| BTC/USD | `2026-12-28T16:00` | $48,598.59 | 85.4% | `a01589da7a6b61` | `c4f2b7f0141e9f` |
| ETH/USD | `2026-12-28T16:00` | $1,545.86 | 90.0% | `042272a9dd570e` | `1628100d5a83f8` |
| BTC/USD | `2026-12-29T00:00` | $48,890.41 | 84.8% | `afb7f1d28df8d4` | `6368b8335328c8` |
| ETH/USD | `2026-12-29T00:00` | $1,567.70 | 91.4% | `351179a2a92cd1` | `bffcce2efc8c87` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
