# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)

- **Updated (UTC):** `2026-12-31T10:57:25+00:00`
- **API Source:** `https://thamara.onrender.com` *(zero local weights or private training code)*
- **Total Hash-Chained Forecasts:** `114` · **SHA-256 Chain Integrity:** `VALID` (`verified 114 chained records`)
- **OpenTimestamps Proof:** `2026-12-31T105717Z_batch.json.ots` (`upgraded: 23` pending proofs)

Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.

## 1-Hour Horizon (`h1`)
Matured forecasts: **112**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.003137** | 0.003174 | Thamara (+1.16%) |
| Calibration error MACE (lower is better) | **0.03488** | 0.03389 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 82.1% | 82.1% | — |
| ≥2% Drawdown Brier (base rate 3.6%) | **0.035551** | 0.035601 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000002** | 0.000000 | EWMA |

## 4-Hour Horizon (`h4`)
Matured forecasts: **112**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002676** | 0.002676 | Thamara (+0.01%) |
| Calibration error MACE (lower is better) | **0.02242** | 0.02619 | Thamara |
| 90% interval coverage (ideal `90.0%`) | 90.2% | 84.8% | — |
| ≥2% Drawdown Brier (base rate 7.1%) | **0.073233** | 0.079308 | Thamara |
| ≥5% Drawdown Brier (base rate 0.0%) | **0.000061** | 0.000021 | EWMA |

## 16-Hour Horizon (`h16`)
Matured forecasts: **108**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002412** | 0.002388 | EWMA (-1.01%) |
| Calibration error MACE (lower is better) | **0.03086** | 0.02453 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 91.7% | 87.0% | — |
| ≥2% Drawdown Brier (base rate 26.9%) | **0.273632** | 0.236071 | EWMA |
| ≥5% Drawdown Brier (base rate 1.8%) | **0.023090** | 0.024655 | Thamara |

## 64-Hour Horizon (`h64`)
Matured forecasts: **98**

| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |
|---|---:|---:|---|
| CRPS / pinball loss (lower is better) | **0.002181** | 0.002142 | EWMA (-1.84%) |
| Calibration error MACE (lower is better) | **0.05329** | 0.04082 | EWMA |
| 90% interval coverage (ideal `90.0%`) | 92.9% | 91.8% | — |
| ≥2% Drawdown Brier (base rate 58.2%) | **0.375726** | 0.290753 | EWMA |
| ≥5% Drawdown Brier (base rate 18.4%) | **0.276053** | 0.180301 | EWMA |

## Latest Committed Ex-Ante Records

| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |
|---|---|---:|---:|---|---|
| BTC/USD | `2026-12-30T20:00` | $48,226.28 | 81.8% | `1814dae8e7a84e` | `a29a45bd05572b` |
| ETH/USD | `2026-12-30T20:00` | $1,557.20 | 86.4% | `b36732ab357524` | `3d01c9fe16f956` |
| BTC/USD | `2026-12-31T01:00` | $50,801.47 | 96.6% | `1b9f07c388513a` | `74b2310e70d5ee` |
| ETH/USD | `2026-12-31T01:00` | $1,640.27 | 97.0% | `a3ba44f6901bdd` | `1fa7d4d04f02bb` |
| BTC/USD | `2026-12-31T09:00` | $50,827.38 | 93.7% | `e665ce70de2577` | `cb371580f8d2b2` |
| ETH/USD | `2026-12-31T09:00` | $1,632.29 | 93.6% | `5a7bdc58fb23d8` | `f407c8848b32d1` |

## Independent Cryptographic Verification

```bash
# Verify full SHA-256 chain & deterministic server forecast hashes locally:
python scripts/oracle_ledger.py --verify-only

# Verify any immutable snapshot against Bitcoin via OpenTimestamps:
ots verify oracle/stamps/<timestamp>_batch.json.ots
```
