# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-23T17:19:17+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `62` · **SHA-256 Chain Integrity:** `VALID` (`verified 62 chained records`)
- **OpenTimestamps Proof:** `2026-12-23T171908Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **60**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.004274** | 0.004396 | Thamara (+2.77%) |
| Calibration error MACE (lower is better) | **0.05519** | 0.04778 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 71.7% | 73.3% | — |
| ≥2% Drawdown Brier (base rate 6.7%) | **0.066341** | 0.066449 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **60**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002642** | 0.002642 | EWMA (-0.00%) |
| Calibration error MACE (lower is better) | **0.01667** | 0.02074 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 91.7% | 88.3% | — |
| ≥2% Drawdown Brier (base rate 8.3%) | **0.093799** | 0.097317 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000102** | 0.000040 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **56**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002883** | 0.002829 | EWMA (-1.90%) |
| Calibration error MACE (lower is better) | **0.05754** | 0.05556 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 87.5% | 87.5% | — |
| ≥2% Drawdown Brier (base rate 37.5%) | **0.313509** | 0.273776 | EWMA |
| ≥5% Drawdown Brier (base rate 3.6%) | **0.042341** | 0.043541 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **42**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002485** | 0.002515 | Thamara (+1.22%) |
| Calibration error MACE (lower is better) | **0.02381** | 0.02381 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 88.1% | 88.1% | — |
| ≥2% Drawdown Brier (base rate 73.8%) | **0.246669** | 0.224695 | EWMA |
| ≥5% Drawdown Brier (base rate 42.9%) | **0.282196** | 0.295768 | Thamara |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-23T01:00` | $47,169.16 | 97.5% | `ec8b900157a540` | `416f17ad1ac6cd` |
| ETH/USD | `2026-12-23T01:00` | $1,522.64 | 97.3% | `dd0b2b85502b22` | `41071f4460b0c6` |
| BTC/USD | `2026-12-23T09:00` | $47,107.55 | 95.7% | `7cba2e5faf1be4` | `031902daa739ca` |
| ETH/USD | `2026-12-23T09:00` | $1,518.11 | 96.1% | `7ebe60ffbeafb6` | `0626decc753f29` |
| BTC/USD | `2026-12-23T16:00` | $46,698.78 | 91.8% | `7933326b15b320` | `84cb5dc5eb442a` |
| ETH/USD | `2026-12-23T16:00` | $1,500.61 | 94.0% | `71940eaef588b5` | `2613843949fe45` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
