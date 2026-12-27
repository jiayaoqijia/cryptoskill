# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-27T14:40:26+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `90` · **SHA-256 Chain Integrity:** `VALID` (`verified 90 chained records`)
- **OpenTimestamps Proof:** `2026-12-27T144016Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **88**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003524** | 0.003605 | Thamara (+2.26%) |
| Calibration error MACE (lower is better) | **0.04273** | 0.03515 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 78.4% | 78.4% | — |
| ≥2% Drawdown Brier (base rate 4.5%) | **0.045242** | 0.045308 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **88**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002400** | 0.002397 | EWMA (-0.14%) |
| Calibration error MACE (lower is better) | **0.02626** | 0.02545 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 93.2% | 89.8% | — |
| ≥2% Drawdown Brier (base rate 8.0%) | **0.081742** | 0.088660 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000075** | 0.000027 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **84**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002543** | 0.002464 | EWMA (-3.23%) |
| Calibration error MACE (lower is better) | **0.04365** | 0.03704 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.7% | 91.7% | — |
| ≥2% Drawdown Brier (base rate 28.6%) | **0.302224** | 0.252413 | EWMA |
| ≥5% Drawdown Brier (base rate 2.4%) | **0.029527** | 0.031679 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **72**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002437** | 0.002481 | Thamara (+1.80%) |
| Calibration error MACE (lower is better) | **0.07716** | 0.06481 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.3% | 88.9% | — |
| ≥2% Drawdown Brier (base rate 54.2%) | **0.415881** | 0.304751 | EWMA |
| ≥5% Drawdown Brier (base rate 25.0%) | **0.285891** | 0.233504 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-26T23:00` | $49,306.25 | 89.9% | `c8e02b0f5fe06f` | `6c2192ea48cf13` |
| ETH/USD | `2026-12-26T23:00` | $1,578.05 | 93.2% | `c5dee9514db187` | `efd0870ed776a4` |
| BTC/USD | `2026-12-27T06:00` | $49,297.21 | 86.3% | `4a18fea56f2467` | `3f9a7cca7e53ce` |
| ETH/USD | `2026-12-27T06:00` | $1,581.08 | 92.7% | `b9b962c69a3b87` | `ac616d3b80d187` |
| BTC/USD | `2026-12-27T13:00` | $49,567.73 | 90.7% | `69445f8fa7d8ae` | `03e008dd997579` |
| ETH/USD | `2026-12-27T13:00` | $1,584.88 | 94.0% | `50f40435ac6f3b` | `d7c63c60edc2cb` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
