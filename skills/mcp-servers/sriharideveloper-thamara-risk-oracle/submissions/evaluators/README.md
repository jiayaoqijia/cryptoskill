# Independent Evaluator Submission Kit (API-Only, Zero Weights Exposed)

<img src="../../assets/thamara-world-leaderboard.png" alt="13-Model Frozen World Benchmark leaderboard showing Thamara v18b R1 Brier 0.02128 (+5.30% skill) vs GBDTs, GARCH, Chronos-2, EWMA, and Drex LLMs" width="100%" />

Thamara (`thamara-v18-s30m`) is a proprietary distributional risk model served over HTTPS/MCP at `https://thamara.onrender.com`. Because model weights are closed, **only evaluators that accept API-backed predictions** (zero weights uploaded) are targeted here.

## Included Wrappers
- [`gift_eval_adapter.py`](gift_eval_adapter.py) + [`gift_eval_config.json`](gift_eval_config.json) — GluonTS-compatible API wrapper for [SalesforceAIResearch/gift-eval](https://github.com/SalesforceAIResearch/gift-eval).
  - Uses `"model_type": "zero-shot"`, `"proprietary_api_only": true`, and `"code_link"` pointing to this public folder so evaluators can audit every API query without seeing model weights.
  - Note: Thamara is specialized for strictly positive financial price series (`>= 30` closes). Disclose financial-domain scope clearly when submitting a partial/domain subset.
- [`fev_bench_adapter.py`](fev_bench_adapter.py) — API wrapper for [autogluon/fev](https://github.com/autogluon/fev) (`fev-bench` leaderboard on Hugging Face).

## Independent Platforms Accepting Proprietary / API-Only Models
| Evaluator | Accepts API-Only (No Weights)? | Metric | Action Required to Submit |
|---|---|---|---|
| **GIFT-Eval** (`SalesforceAIResearch/gift-eval`) | **Yes** (`config.json` + wrapper `code_link`) | CRPS / MASE | Run wrapper on financial subset, export `results/thamara-v18-s30m/all_results.csv`, open PR with `gift_eval_config.json`. |
| **fev-bench** (`autogluon/fev`) | **Yes** (flagged closed/API on HF Space) | Skill / CRPS / Win Rate | Add wrapper PR under `models/` and disclose closed-API status. |
| **Bittensor Subnet 50 (Synth)** (`synthdata.co`) | **Yes** (live miner API, zero weights shared) | Rolling 1h/24h CRPS | Expose simulated return paths sampled from Thamara's calibrated 9 quantiles (requires subnet registration). |
| **Numerai Signals / CrunchDAO** | **Yes** (daily API submissions) | Live OOS Corr / Sharpe | Note: Thamara forecasts tail risk/volatility, not directional alpha — best suited for risk-adjusted sizing overlays. |
| **ForecastBench** (`forecastingresearch/forecastbench`) | **Yes** (Tournament track, bi-weekly) | Brier Score | Text-heavy real-world events; requires LLM scaffolding for non-numeric questions (use Thamara only for numeric asset/FRED drawdown odds). |
| **Live Public Crypto-Anchored Audit (Already Active)** | **Yes** | Ex-ante Brier / CRPS / Sharpe | Already running autonomously in this repo: [`oracle/`](../../oracle/), [`benchmarks/`](../../benchmarks/), [`broker/`](../../broker/). |

## Important Honesty Note
Some academic leaderboards toggle closed-API entries off by default on their public UI because training data / weights cannot be inspected for leakage. Pairing API submissions with our **Bitcoin OpenTimestamps ex-ante ledger** (`oracle/`) solves the leakage objection cryptographically without exposing weights.
