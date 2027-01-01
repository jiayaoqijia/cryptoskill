# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2027-01-01T17:26:39+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `120` · **SHA-256 Chain Integrity:** `VALID` (`verified 120 chained records`)
- **OpenTimestamps Proof:** `2027-01-01T172632Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **118**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003028** | 0.003077 | Thamara (+1.58%) |
| Calibration error MACE (lower is better) | **0.03036** | 0.03412 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 83.0% | 83.0% | — |
| ≥2% Drawdown Brier (base rate 3.4%) | **0.033744** | 0.033791 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **118**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002601** | 0.002609 | Thamara (+0.30%) |
| Calibration error MACE (lower is better) | **0.02203** | 0.02505 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.7% | 85.6% | — |
| ≥2% Drawdown Brier (base rate 6.8%) | **0.069610** | 0.075975 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000058** | 0.000020 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **116**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002498** | 0.002491 | EWMA (-0.29%) |
| Calibration error MACE (lower is better) | **0.03065** | 0.02939 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.5% | 86.2% | — |
| ≥2% Drawdown Brier (base rate 28.4%) | **0.266287** | 0.233610 | EWMA |
| ≥5% Drawdown Brier (base rate 1.7%) | **0.021629** | 0.023288 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **104**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002131** | 0.002080 | EWMA (-2.42%) |
| Calibration error MACE (lower is better) | **0.05491** | 0.04380 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 93.3% | 92.3% | — |
| ≥2% Drawdown Brier (base rate 56.7%) | **0.381949** | 0.288511 | EWMA |
| ≥5% Drawdown Brier (base rate 17.3%) | **0.266485** | 0.170747 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-31T23:00` | $49,316.70 | 91.0% | `255ef6bfbf9d0a` | `1be4cb3c353c65` |
| ETH/USD | `2026-12-31T23:00` | $1,597.61 | 93.6% | `10b86fd5ef8d83` | `13b2d67f9cec31` |
| BTC/USD | `2027-01-01T07:00` | $49,351.62 | 87.2% | `3455d5bbc8ab01` | `9dee287c866454` |
| ETH/USD | `2027-01-01T07:00` | $1,598.20 | 91.9% | `f3e4bd04c28f1a` | `67e57303f641fa` |
| BTC/USD | `2027-01-01T16:00` | $49,097.97 | 81.4% | `1ea49940f65956` | `c004e461f50941` |
| ETH/USD | `2027-01-01T16:00` | $1,614.32 | 92.4% | `163c93af4bbf3f` | `f291241e63e958` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
