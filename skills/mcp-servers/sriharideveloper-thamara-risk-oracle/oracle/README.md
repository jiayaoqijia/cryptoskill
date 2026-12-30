# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-30T06:30:04+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `106` · **SHA-256 Chain Integrity:** `VALID` (`verified 106 chained records`)
- **OpenTimestamps Proof:** `2026-12-30T062955Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **104**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003172** | 0.003231 | Thamara (+1.83%) |
| Calibration error MACE (lower is better) | **0.03397** | 0.03504 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 81.7% | 81.7% | — |
| ≥2% Drawdown Brier (base rate 3.9%) | **0.038283** | 0.038338 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **104**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002334** | 0.002350 | Thamara (+0.68%) |
| Calibration error MACE (lower is better) | **0.01889** | 0.02380 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 93.3% | 87.5% | — |
| ≥2% Drawdown Brier (base rate 7.7%) | **0.078370** | 0.084511 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000065** | 0.000023 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **102**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002424** | 0.002373 | EWMA (-2.17%) |
| Calibration error MACE (lower is better) | **0.02397** | 0.01521 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.2% | 89.2% | — |
| ≥2% Drawdown Brier (base rate 28.4%) | **0.283170** | 0.245406 | EWMA |
| ≥5% Drawdown Brier (base rate 2.0%) | **0.024429** | 0.026090 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **90**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002241** | 0.002214 | EWMA (-1.23%) |
| Calibration error MACE (lower is better) | **0.05556** | 0.04074 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.2% | 91.1% | — |
| ≥2% Drawdown Brier (base rate 58.9%) | **0.373629** | 0.292926 | EWMA |
| ≥5% Drawdown Brier (base rate 20.0%) | **0.284601** | 0.194866 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-29T08:00` | $48,631.21 | 84.3% | `30916194fc6cc8` | `4b0556811c6a94` |
| ETH/USD | `2026-12-29T08:00` | $1,558.99 | 89.3% | `893f413e1573cd` | `e5359ec0cc55ba` |
| BTC/USD | `2026-12-29T22:00` | $48,108.57 | 78.4% | `67b6fc44a897d3` | `470e26ce6ac44c` |
| ETH/USD | `2026-12-29T22:00` | $1,537.28 | 86.5% | `ca8a6e683bfda6` | `fcc9de96be94df` |
| BTC/USD | `2026-12-30T05:00` | $48,631.29 | 85.0% | `e9ea787bcdc02f` | `4b8a020838a606` |
| ETH/USD | `2026-12-30T05:00` | $1,573.68 | 90.4% | `0fcd1704e05619` | `60d886b8a066ac` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
