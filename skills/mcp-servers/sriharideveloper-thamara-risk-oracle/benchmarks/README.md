# Thamara Live Walk-Forward Verification Benchmarks (`Play #3`)

- **Updated (UTC):** `2026-12-20T09:36:29+00:00`
- **Live Endpoint:** `https://thamara.onrender.com/v1/risk/forecast`
- **Probes:** `21` causal walk-forward windows across `BTC/USD, ETH/USD, SOL/USD`
- **Integrity:** SHA-256 `forecast_hash` `21/21` · Quantile monotonicity `21/21` · Drawdown threshold monotonicity `21/21`
- **HTTP Wall-Clock Latency:** p50 `5188.7 ms` · p90 `5388.3 ms`
- **Pooled CRPS:** Thamara **0.004118** vs Causal EWMA **0.003994** (`-3.09%` improvement · pair win rate `56.0%`)

## Horizon Breakdown (Strictly Out-of-Sample Public Bars)

| Horizon | Probes | Thamara CRPS ↓ | EWMA CRPS ↓ | CRPS Diff | Thamara MACE ↓ | EWMA MACE ↓ | Cov90 (Ideal `90%`) | `≥2%` DD Brier (Th / EW) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `h1` | 21 | **0.004614** | 0.004253 | `-8.49%` | **0.0847** | 0.0847 | 76.2% / 81.0% | 0.00057 / 0.00751 |
| `h4` | 21 | **0.007591** | 0.007152 | `-6.14%` | **0.1020** | 0.0756 | 57.1% / 71.4% | 0.25152 / 0.21503 |
| `h16` | 21 | **0.002556** | 0.002484 | `-2.93%` | **0.0689** | 0.0647 | 95.2% / 100.0% | 0.17041 / 0.18965 |
| `h64` | 21 | **0.001710** | 0.002089 | `+18.16%` | **0.0620** | 0.0673 | 100.0% / 95.2% | 0.04709 / 0.09387 |

## Reproduce Independently (Zero Weights / Zero Private Code)

```bash
git clone https://github.com/sriharideveloper/thamara-mcp.git && cd thamara-mcp
python scripts/verify_live_benchmarks.py
```

Each probe passes only the strictly causal trailing bar slice `[t-511 : t+1]` to `https://thamara.onrender.com/v1/risk/forecast`, verifies deterministic `forecast_hash`, and evaluates against realized `[t+1 ... t+64]` market bars fetched live from Alpaca's public data feed.
