<p align="center">
  <img src="docs/banner.svg" alt="Crypto Kline Analyzer banner" width="100%" />
</p>

<h1 align="center">Crypto Kline Analyzer</h1>

<p align="center">
  An agent skill that turns "how does BTC look here?" into a structured Binance technical readout.<br/>
  <sub>Runs on your machine · Python 3 · no API key · no account · no server · nothing uploaded</sub>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-4ade80?style=flat-square" alt="MIT license" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.8%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.8+" /></a>
  <img src="https://img.shields.io/badge/dependencies-none-111827?style=flat-square" alt="No required dependencies" />
  <img src="https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex%20%7C%20Qwen%20Code-7c3aed?style=flat-square" alt="Agent skill for Claude Code, Codex, Qwen Code" />
  <a href="https://github.com/Qiu-LingYan/crypto-kline-analyzer/stargazers"><img src="https://img.shields.io/github/stars/Qiu-LingYan/crypto-kline-analyzer?style=flat-square&logo=github&label=stars" alt="GitHub stars" /></a>
</p>

<p align="center"><b>English</b> · <a href="README.zh-CN.md">简体中文</a></p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#what-you-get">What you get</a> ·
  <a href="#prompts-that-work">Prompts</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#backtest">Backtest</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#limitations">Limitations</a> ·
  <a href="#contributing">Contributing</a>
</p>

Give an AI coding agent this skill folder and it can pull Binance candles itself, compute
MA / MACD / RSI / Bollinger Bands, detect textbook candlestick patterns, read volume, score
the setup from −5 to +5, compare 1d / 4h / 1h at once, check perpetual funding and open
interest, draw a candlestick chart, and backtest the score on recent history.

It is one folder of Python scripts and one `SKILL.md`. There is no hosted service, no
database, no API key, and no required third-party package.

## Quickstart

```bash
git clone https://github.com/Qiu-LingYan/crypto-kline-analyzer.git
cd crypto-kline-analyzer
./install.sh
```

`install.sh` copies `SKILL.md` and `scripts/` into the skill folders of agents it finds
under your home directory (`~/.claude/skills`, `~/.codex/skills`, `~/.qwen/skills`,
`~/.gemini/skills`). For any other folder:

```bash
./install.sh --dir /path/to/your/skills
```

Then ask your agent normally:

> Analyze BTCUSDT across 1d, 4h and 1h. Do the timeframes agree?

> Give me the 4h setup for ETHUSDT with RSI, MACD, volume and a chart.

> Check SOLUSDT perpetual funding and open interest alongside the 1h chart.

> Backtest the technical score on BTCUSDT 4h over the last 1000 candles with 10 bps fees.

Or run the scripts directly — no agent needed:

```bash
python3 scripts/kline_analyzer.py --symbol BTCUSDT --interval 4h --limit 90 --realtime
python3 scripts/multi_timeframe.py --symbol BTCUSDT --timeframes 1d,4h,1h
python3 scripts/backtest.py --symbol BTCUSDT --interval 4h --limit 1000 --fee-bps 10
```

## What you get

**Indicators** — MA5/10/20/60, MACD (12, 26, 9), Wilder RSI(14), Bollinger Bands (20, 2);
plus a one-time snapshot of the 24h ticker with `--realtime` (latest price, 24h change,
high/low and quote volume — fetched once, not a live stream).

**Candlestick patterns** — Doji, Hammer, Inverted hammer, Hanging man / shooting star,
Bullish engulfing, Bearish engulfing (textbook body/wick definitions, applied to the latest
bar and the two bars before it).

**Volume** — last-bar volume vs the prior 5-bar and 20-bar averages, with a volume-price
read (for example, "heavy volume — falling (selling pressure)").

**Score and bias** — each signal votes +1, −1 or 0; votes are summed and clamped to −5..+5:
`bullish` at ≥ +1, `bearish` at ≤ −1, otherwise `neutral`. The "next-candle" probabilities
are a display mapping (50 ± 8 × score, capped so the three numbers sum to 100), **not** a
statistical forecast.

**Multi-timeframe view** — one command compares timeframes, prints a compact table, and
warns when they disagree. The timeframe matching your holding period should carry the most
weight.

**Perpetual context** (optional) — funding rate, mark price and 24h open-interest change
from Binance USDⓈ-M endpoints (`--futures`). These endpoints are geo-restricted on some
networks; the feature degrades gracefully and the rest of the report still works.

**Chart** (optional) — candlesticks + MA5/10/20 + volume, saved as PNG. Requires
`matplotlib`; if it is missing, the text report is unaffected.

**JSON output** — add `--json` to any script for automation.

<details>
<summary>Example report (BTCUSDT 4h, 2026-12-28 — excerpt)</summary>

```text
BTCUSDT 4h — Technical Analysis
========================================================
[24h Ticker]
  Last price: 48,418.79  Change: -1.68%
[Latest candle] 2026-12-28 04:00 UTC (unfinished — indicators are provisional)

[Trend — moving averages]
  MA5: 49,287.24  price below
  MA20: 49,475.72  price below
  MA60: 47,542.71  price above

[Momentum]
  RSI(14): 45.6 (neutral)
  MACD: DIF=338.2  DEA=560  hist=-443.6 (bearish cross)

[Signals]
  bearish  Price vs MA20: close below MA20 — medium-term bearish
  bearish  MACD: DIF(338.2) < DEA(560) — bearish momentum
  neutral  RSI: RSI(14)=45.6 neutral zone
  bullish  Bollinger Bands: close below lower band — short-term oversold

[Verdict]
  Technical score: -2 / 5 (bearish)
  Next-candle heuristic: up 32% / down 63% / flat 5%
```

The full output is in [examples/report.txt](examples/report.txt).
</details>

## Demo

<p align="center">
  <img src="docs/demo.png" alt="Crypto Kline Analyzer chart for BTCUSDT 4h with MA5, MA10, MA20 and volume" width="900" />
</p>

## Prompts that work

| Ask your agent | What runs |
|---|---|
| "What's the trend on BTCUSDT? Should I be long, short or flat?" | multi-timeframe table, then a detailed report on the matching timeframe |
| "Show me ETH 1h with a chart and explain the MACD." | `kline_analyzer.py --interval 1h --realtime --output ...` |
| "Is SOL perpetual crowded? Check funding and OI." | `kline_analyzer.py --futures` |
| "Compare BTC, ETH and SOL on the daily." | `batch_analyze.py BTCUSDT ETHUSDT SOLUSDT --interval 1d` |
| "Does this technical score actually work on ETH 4h?" | `backtest.py --symbol ETHUSDT --interval 4h --limit 1000` |
| "用中文给我一份 ENA 日线分析。" | `kline_analyzer.py --symbol ENAUSDT --interval 1d --lang zh` |

## Commands

### `scripts/kline_analyzer.py` — single-timeframe report

| Flag | Default | Meaning |
|---|---|---|
| `--symbol` | `BTCUSDT` | Binance trading pair |
| `--interval` | `1d` | `1m 3m 5m 15m 30m 1h 2h 4h 6h 8h 12h 1d 3d 1w` |
| `--limit` | `60` | candles, 1–1000 |
| `--realtime` | off | include a one-time 24h ticker snapshot |
| `--futures` | off | include funding rate / mark price / open interest |
| `--plot` / `--no-plot` | on | draw chart if matplotlib is installed |
| `--output` | `./charts/{SYMBOL}_{interval}.png` | chart path |
| `--json` | off | machine-readable output |
| `--lang` | `en` | `en` or `zh` report text |

### `scripts/multi_timeframe.py` — compare timeframes

```bash
python3 scripts/multi_timeframe.py --symbol BTCUSDT --timeframes 1d,4h,1h --limit 120
```

Prints close, RSI, position vs MA20, score and bias per timeframe, plus the average score
and a disagreement warning. Supports `--json`, `--futures`, `--lang`.

### `scripts/batch_analyze.py` — several pairs

```bash
python3 scripts/batch_analyze.py BTCUSDT ETHUSDT SOLUSDT --interval 1d --realtime
```

### `scripts/backtest.py` — test the score

```bash
python3 scripts/backtest.py --symbol BTCUSDT --interval 4h --limit 1000 \
  --fee-bps 10 --enter 2 --exit -1
```

## Backtest

The backtest is deliberately simple and reproducible: a signal computed from bar *i*'s close is
filled at that same close and earns bar *i+1*'s close-to-close return (no look-ahead; there is
no next-open fill), still-forming candles are excluded, the position is long (1) or flat (0),
and a fee is charged on every position change (`--fee-bps`, default 10 bps per side; it must be
a finite number in `[0, 10000)` and is rejected otherwise).
By default it goes long at score ≥ +2 and flat at score ≤ −1; `--enter` must be greater than
`--exit` so the two thresholds cannot conflict.

Run on the latest 1000 BTCUSDT 4h candles fetched (the still-forming candle is excluded, 999 completed; 2026-12-28, 10 bps per side):

| Metric | Value |
|---|---|
| Strategy return | −13.16% |
| Buy & hold | −25.15% |
| Max drawdown | −33.52% |
| Trades | 48 |
| Win rate | 14.6% |
| Average trade | −0.21% |
| Exposure | 43.6% |

That is a negative result, and it is published on purpose: this is a diagnostic tool for
checking whether a technical score carries any information once fees are included, not a
profit promise. No slippage, funding or latency is modelled.

## How it works

```mermaid
flowchart LR
    U["Your prompt"] --> A["Agent reads SKILL.md"]
    A --> S1["scripts/kline_analyzer.py"]
    A --> S2["scripts/multi_timeframe.py"]
    A --> S3["scripts/backtest.py"]
    A --> S4["scripts/batch_analyze.py"]
    S1 --> B["Binance public REST endpoints"]
    S2 --> B
    S3 --> B
    S4 --> B
    S1 --> O["Text report / JSON / PNG chart"]
```

| File | Responsibility |
|---|---|
| `SKILL.md` | Frontmatter + instructions that tell the agent when and how to call the scripts |
| `scripts/kline_analyzer.py` | Indicators, patterns, volume, score, report rendering, chart |
| `scripts/multi_timeframe.py` | Multi-timeframe table and combined score |
| `scripts/batch_analyze.py` | Loop over several symbols |
| `scripts/backtest.py` | Close-to-close score backtest (signal and fill at bar close) with fees and drawdown |
| `tests/` | 34 offline unit tests (synthetic candles, no network) |
| `install.sh` | Copies the skill into agent skill folders |

The core scripts import only the Python standard library. `matplotlib` is imported lazily
and only when a chart is requested.

## Configuration

| Variable | Purpose |
|---|---|
| `BINANCE_BASE_URL` | Comma-separated base URLs to try instead of the default spot hosts |
| `BINANCE_FUTURES_BASE_URL` | Same, for USDⓈ-M futures (funding / open interest) |

Binance public endpoints are blocked in some regions (HTTP 451). If every host fails, the
script exits with the exact error; point the variables above at a reachable mirror or
proxy. No credentials are ever needed or accepted.

## Limitations

- **Not investment advice.** Everything here is a heuristic technical readout for research
  and education. Crypto markets are volatile; you can lose money.
- **Probabilities are a display mapping**, not a fitted model. The score is an unweighted sum
  of seven rule-based votes clamped to −5..+5.
- **Indicator definitions vary by platform.** RSI here is Wilder-smoothed; MACD is
  EMA(12) − EMA(26) with an EMA(9) signal and a ×2 histogram; Bollinger Bands use the
  population standard deviation over 20 bars.
- **Pattern detection is textbook-simple** (body/wick ratios on the last three bars). It does
  not detect chart patterns or multi-bar structures beyond two-candle engulfing.
- **Backtest is simplified**: close-to-close fills (signal computed at bar *i*'s close and
  filled at that close, no next-open fill), no slippage, no funding, no borrow costs, single
  position, static thresholds.
- **Futures data may be unavailable** depending on network region; the script reports what
  it can fetch and never invents numbers.
- **Binance spot pair availability varies.** Symbols are passed through as-is; delisted or
  invalid symbols return an API error.

## Contributing

Issues and pull requests are welcome. Useful contributions:

- exchange adapters (Bybit, OKX) behind a small provider interface;
- additional indicators or pattern definitions with tests;
- backtest realism (slippage model, funding, walk-forward evaluation);
- translations of `README` / `SKILL.md`;
- tests — the whole suite runs offline in under a second:

```bash
python3 -m unittest discover -s tests -v
```

Please keep the core scripts dependency-free (standard library only) and add a test for new
logic.

## License

MIT © 2026 Qiu-LingYan. See [LICENSE](LICENSE).
