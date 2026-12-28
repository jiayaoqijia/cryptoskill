# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-28T17:50:58+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `98` · **SHA-256 Chain Integrity:** `VALID` (`verified 98 chained records`)
- **OpenTimestamps Proof:** `2026-12-28T175050Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **96**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003362** | 0.003430 | Thamara (+1.97%) |
| Calibration error MACE (lower is better) | **0.04199** | 0.03389 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 80.2% | 80.2% | — |
| ≥2% Drawdown Brier (base rate 4.2%) | **0.041473** | 0.041533 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **96**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002435** | 0.002461 | Thamara (+1.05%) |
| Calibration error MACE (lower is better) | **0.01944** | 0.02523 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 92.7% | 86.5% | — |
| ≥2% Drawdown Brier (base rate 8.3%) | **0.084826** | 0.091528 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000069** | 0.000025 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **94**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002523** | 0.002485 | EWMA (-1.56%) |
| Calibration error MACE (lower is better) | **0.02955** | 0.01905 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.4% | 88.3% | — |
| ≥2% Drawdown Brier (base rate 30.9%) | **0.295171** | 0.261655 | EWMA |
| ≥5% Drawdown Brier (base rate 2.1%) | **0.026469** | 0.028309 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **76**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002393** | 0.002425 | Thamara (+1.31%) |
| Calibration error MACE (lower is better) | **0.07310** | 0.06140 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.8% | 89.5% | — |
| ≥2% Drawdown Brier (base rate 53.9%) | **0.418736** | 0.304194 | EWMA |
| ≥5% Drawdown Brier (base rate 23.7%) | **0.292721** | 0.225661 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-27T22:00` | $49,549.87 | 90.5% | `cdc970eccff46d` | `03004683f1cfed` |
| ETH/USD | `2026-12-27T22:00` | $1,586.00 | 93.3% | `bcddd7e83a4653` | `32eee3b3cf03e1` |
| BTC/USD | `2026-12-28T05:00` | $48,370.78 | 89.3% | `b444a98afdb276` | `c62eea1e11265c` |
| ETH/USD | `2026-12-28T05:00` | $1,555.58 | 91.4% | `1197ad459d6cf4` | `5540f1d177bd69` |
| BTC/USD | `2026-12-28T16:00` | $48,598.59 | 85.4% | `a01589da7a6b61` | `c4f2b7f0141e9f` |
| ETH/USD | `2026-12-28T16:00` | $1,545.86 | 90.0% | `042272a9dd570e` | `1628100d5a83f8` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
