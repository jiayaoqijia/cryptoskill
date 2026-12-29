# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-29T09:37:58+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `102` · **SHA-256 Chain Integrity:** `VALID` (`verified 102 chained records`)
- **OpenTimestamps Proof:** `2026-12-29T093750Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **100**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003263** | 0.003328 | Thamara (+1.95%) |
| Calibration error MACE (lower is better) | **0.03667** | 0.03333 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 81.0% | 81.0% | — |
| ≥2% Drawdown Brier (base rate 4.0%) | **0.039814** | 0.039871 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **100**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002383** | 0.002404 | Thamara (+0.87%) |
| Calibration error MACE (lower is better) | **0.02111** | 0.02778 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 93.0% | 87.0% | — |
| ≥2% Drawdown Brier (base rate 8.0%) | **0.081462** | 0.087881 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000067** | 0.000024 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **98**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002463** | 0.002418 | EWMA (-1.87%) |
| Calibration error MACE (lower is better) | **0.02834** | 0.01705 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 90.8% | 88.8% | — |
| ≥2% Drawdown Brier (base rate 29.6%) | **0.289343** | 0.253246 | EWMA |
| ≥5% Drawdown Brier (base rate 2.0%) | **0.025409** | 0.027154 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **82**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002320** | 0.002328 | Thamara (+0.34%) |
| Calibration error MACE (lower is better) | **0.06640** | 0.05556 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.5% | 90.2% | — |
| ≥2% Drawdown Brier (base rate 54.9%) | **0.409337** | 0.298318 | EWMA |
| ≥5% Drawdown Brier (base rate 21.9%) | **0.290425** | 0.212637 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-28T16:00` | $48,598.59 | 85.4% | `a01589da7a6b61` | `c4f2b7f0141e9f` |
| ETH/USD | `2026-12-28T16:00` | $1,545.86 | 90.0% | `042272a9dd570e` | `1628100d5a83f8` |
| BTC/USD | `2026-12-29T00:00` | $48,890.41 | 84.8% | `afb7f1d28df8d4` | `6368b8335328c8` |
| ETH/USD | `2026-12-29T00:00` | $1,567.70 | 91.4% | `351179a2a92cd1` | `bffcce2efc8c87` |
| BTC/USD | `2026-12-29T08:00` | $48,631.21 | 84.3% | `30916194fc6cc8` | `4b0556811c6a94` |
| ETH/USD | `2026-12-29T08:00` | $1,558.99 | 89.3% | `893f413e1573cd` | `e5359ec0cc55ba` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
