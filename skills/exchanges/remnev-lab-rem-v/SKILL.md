---
name: rem-v
description: Integrates the causal Remnev–Vernier Phase Sync (REM-V) regime filter into an existing Python or Pine Script trading strategy (trend/breakout or mean-reversion mode) with strict zero-look-ahead rules and a Before/After backtest check.
---

# Integrating REM-V (Remnev–Vernier Phase Sync)

Use this skill when the user asks to add **REM-V** as a market-regime filter to their trading bot, backtest, or TradingView indicator/strategy.

## Step 1: Identify Strategy Type & Timeframe
Inspect the user's strategy and classify it:
- **Trend / Breakout / Momentum** (e.g., Donchian, EMA cross, Supertrend, rotation): use **Sync Mode** (`rem_v > sync_thr`).
- **Mean Reversion** (e.g., Bollinger Bands, RSI, z-score fade): use **Inverse / Chop Mode** (`rem_v <= sync_thr`).

Never use `REM-V` as a standalone directional entry signal. Always pair it with the user's existing entry trigger.

## Step 2: Pick an Initial Untuned Preset
Do NOT optimize parameters per asset upfront. Start with the matching preset from `rem_v.PRESETS`:
- `trend_slow`: `t0=26.0, v_step=2, sync_thr=0.40` — 4H trend-following
- `rotation_mtf`: `t0=20.0, v_step=1, sync_thr=0.30` — 4H multi-asset momentum rotation
- `macro_8h`: `t0=14.0, v_step=3, sync_thr=0.20` — higher-timeframe macro gate (8H)
- `breakout_1h`: `t0=20.0, v_step=3, sync_thr=-0.70` — 1H local anti-chop gate
- `fast_intraday`: `t0=12.0, v_step=1, sync_thr=-0.20` — 30m intraday breakout filter

Match the filter timeframe to the strategy's holding horizon (e.g., multi-day holds -> `4H` or `8H` closed bars).

## Step 3: Wire It In Strictly Causally
- **Python (backtest):**
  ```python
  from rem_v import PRESETS, compute_rem_v_series

  p = PRESETS["trend_slow"]
  rem_v = compute_rem_v_series(opens, highs, lows, closes, t0=p.t0, v_step=p.v_step)
  # Use bar t-1 value for entry executed at bar t open
  ```
- **Python (live bot):**
  ```python
  from rem_v import compute_latest_rem_v

  val = compute_latest_rem_v(ohlcv_closed, t0=p.t0, v_step=p.v_step, min_bars=110)
  # Fail-open when val is None (insufficient warmup)
  allow = True if val is None else (val > p.sync_thr)  # or val <= p.sync_thr for MR
  ```
- **Higher timeframe resampling:** always use `resample_ohlcv_complete(..., expected_bars=...)` so partial/unclosed HTF bars never leak into live decisions.
- **Pine Script v6:** import logic from `pinescript/rem_v.pine`. Keep `barstate.isconfirmed` if alerting on closed bars only.

## Step 4: Preserve Existing Risk & Exit Logic
- Only gate **new entries** (or rotation selection weights when the user explicitly requests it).
- Do not break stop-losses, take-profits, or position sizing.
- Add a clean feature flag (e.g., `enable_rem_v = True`) so the user can toggle it on/off easily.

## Step 5: Verify Before / After Honestly
Run the user's backtest **without** and **with** `REM-V` using realistic fees and report:
- `Sharpe Ratio`
- `Max Drawdown %`
- `Profit Factor`
- `Trade count` (warn the user if filtering drops trades below ~50–100)
- Separate **In-Sample / Out-of-Sample** metrics when history allows.

If `REM-V` hurts performance on the user's strategy, report it honestly instead of curve-fitting thresholds.
