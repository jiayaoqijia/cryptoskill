# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-27T23:55:56+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `94` · **SHA-256 Chain Integrity:** `VALID` (`verified 94 chained records`)
- **OpenTimestamps Proof:** `2026-12-27T235547Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **92**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003433** | 0.003504 | Thamara (+2.02%) |
| Calibration error MACE (lower is better) | **0.04174** | 0.03449 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 79.3% | 79.3% | — |
| ≥2% Drawdown Brier (base rate 4.3%) | **0.043275** | 0.043338 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **92**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002414** | 0.002413 | EWMA (-0.03%) |
| Calibration error MACE (lower is better) | **0.02681** | 0.02831 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 93.5% | 88.0% | — |
| ≥2% Drawdown Brier (base rate 7.6%) | **0.078277** | 0.084808 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000072** | 0.000026 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **88**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002484** | 0.002394 | EWMA (-3.76%) |
| Calibration error MACE (lower is better) | **0.04545** | 0.04040 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.0% | 92.0% | — |
| ≥2% Drawdown Brier (base rate 27.3%) | **0.295625** | 0.242481 | EWMA |
| ≥5% Drawdown Brier (base rate 2.3%) | **0.028223** | 0.030239 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **74**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002414** | 0.002452 | Thamara (+1.58%) |
| Calibration error MACE (lower is better) | **0.07658** | 0.06456 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.5% | 89.2% | — |
| ≥2% Drawdown Brier (base rate 52.7%) | **0.430014** | 0.309213 | EWMA |
| ≥5% Drawdown Brier (base rate 24.3%) | **0.290147** | 0.229821 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-27T13:00` | $49,567.73 | 90.7% | `69445f8fa7d8ae` | `03e008dd997579` |
| ETH/USD | `2026-12-27T13:00` | $1,584.88 | 94.0% | `50f40435ac6f3b` | `d7c63c60edc2cb` |
| BTC/USD | `2026-12-27T18:00` | $50,171.31 | 91.8% | `3c434e503b9a99` | `911ab395bc3206` |
| ETH/USD | `2026-12-27T18:00` | $1,606.81 | 95.8% | `b882cb21aac582` | `6d03f54e90fc91` |
| BTC/USD | `2026-12-27T22:00` | $49,549.87 | 90.5% | `cdc970eccff46d` | `03004683f1cfed` |
| ETH/USD | `2026-12-27T22:00` | $1,586.00 | 93.3% | `bcddd7e83a4653` | `32eee3b3cf03e1` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
