<p align="center">
  <img src="docs/banner.svg" alt="Crypto Kline Analyzer 横幅" width="100%" />
</p>

<h1 align="center">Crypto Kline Analyzer</h1>

<p align="center">
  一个把「BTC 现在技术面怎么样？」变成结构化 Binance 技术读数的 Agent Skill。<br/>
  <sub>在自己电脑上运行 · Python 3 · 不需要 API Key · 不需要账号 · 不需要服务器 · 不上传数据</sub>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-4ade80?style=flat-square" alt="MIT license" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.8%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.8+" /></a>
  <img src="https://img.shields.io/badge/dependencies-none-111827?style=flat-square" alt="无必需依赖" />
  <img src="https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex%20%7C%20Qwen%20Code-7c3aed?style=flat-square" alt="Agent skill" />
</p>

<p align="center"><a href="README.md">English</a> · <b>简体中文</b></p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#能拿到什么">能拿到什么</a> ·
  <a href="#命令">命令</a> ·
  <a href="#回测">回测</a> ·
  <a href="#工作原理">工作原理</a> ·
  <a href="#局限">局限</a> ·
  <a href="#参与贡献">参与贡献</a>
</p>

把这一个 skill 文件夹交给 AI 编程 agent，它就能自行拉取 Binance K 线，计算
MA / MACD / RSI / 布林带、识别基础 K 线形态、判读量能、给出 −5 到 +5 的技术评分、
对比 1d / 4h / 1h 多周期、读取永续资金费率与持仓量、画出 K 线图，并在最近历史上回测评分。

整个项目只是若干 Python 脚本加一个 `SKILL.md`：没有托管服务、没有数据库、不需要 API Key，
核心脚本只用 Python 标准库。

## 快速开始

```bash
git clone https://github.com/Qiu-LingYan/crypto-kline-analyzer.git
cd crypto-kline-analyzer
./install.sh
```

`install.sh` 会把 `SKILL.md` 和 `scripts/` 复制到本机已安装 agent 的 skill 目录
（`~/.claude/skills`、`~/.codex/skills`、`~/.qwen/skills`、`~/.gemini/skills`）。
其他目录用：

```bash
./install.sh --dir /path/to/your/skills
```

然后直接问 agent：

> 分析一下 BTCUSDT 的 1d、4h、1h 三个周期，方向一致吗？

> 给我 ETHUSDT 4h 的技术面，带 RSI、MACD、量能和一张图。

> SOL 永续的资金费率和持仓量怎么样？

> 用 10 bps 手续费回测 BTCUSDT 4h 最近 1000 根 K 线的技术评分。

也可以不使用 agent 直接运行：

```bash
python3 scripts/kline_analyzer.py --symbol BTCUSDT --interval 4h --limit 90 --realtime
python3 scripts/multi_timeframe.py --symbol BTCUSDT --timeframes 1d,4h,1h
python3 scripts/backtest.py --symbol BTCUSDT --interval 4h --limit 1000 --fee-bps 10
```

## 能拿到什么

- **技术指标**：MA5/10/20/60、MACD(12,26,9)、Wilder RSI(14)、BOLL(20,2)；`--realtime` 附带 24h 行情的一次性快照（最新价、24h 涨跌幅/高低/成交额，运行期间只拉取一次，不是实时推送流）。
- **K 线形态**：十字星、锤子线、倒锤子线、上吊线/流星线、看涨吞没、看跌吞没（教科书实体/影线定义，看最近三根）。
- **量能**：最新一根相对前 5 根 / 前 20 根的均量比，并给量价判读。
- **评分与倾向**：每个信号投 +1 / −1 / 0，求和后截断到 −5..+5；≥ +1 为偏多，≤ −1 为偏空，否则震荡。
  「下一周期概率」只是展示映射（50 ± 8 × 评分，三项合计 100），**不是**统计预测。
- **多周期对比**：一条命令列出各周期收盘、RSI、相对 MA20 位置、评分、倾向，并提示周期冲突。
- **永续合约数据**（可选）：资金费率、标记价格、24h 持仓量变化（`--futures`）；部分地区被封锁时自动跳过，不影响其余报告。
- **K 线图**（可选）：需要 `matplotlib`；没装也能正常输出文字报告。
- **JSON 输出**：任意脚本加 `--json`。

<p align="center">
  <img src="docs/demo.png" alt="BTCUSDT 4h 示例 K 线图" width="900" />
</p>

## 命令

| 脚本 | 用途 |
|---|---|
| `scripts/kline_analyzer.py` | 单周期完整报告；`--symbol --interval --limit --realtime --futures --plot/--no-plot --output --json --lang en/zh` |
| `scripts/multi_timeframe.py` | 多周期对比表：`--symbol BTCUSDT --timeframes 1d,4h,1h` |
| `scripts/batch_analyze.py` | 批量交易对：`batch_analyze.py BTCUSDT ETHUSDT SOLUSDT` |
| `scripts/backtest.py` | 评分回测：`--symbol --interval --limit --fee-bps --enter --exit` |

## 回测

回测规则固定透明：第 *i* 根收盘算出的信号按该根收盘价成交，并计入第 *i+1* 根收盘到收盘收益（无未来函数，也不是下一根开盘价成交），
多头或空仓，仓位变化按 `--fee-bps`（默认单边 10 bps）扣费，该参数必须是 `[0, 10000)` 内的有限数值，否则报错；默认评分 ≥ +2 做多、≤ −1 空仓；`--enter` 必须大于 `--exit`，避免两条阈值冲突。

2026-12-28 对 BTCUSDT 4h 最近 1000 根 K 线（剔除未收盘 K 线，实际 999 根）、单边 10 bps 的实测结果：
策略 −13.16%，买入持有 −25.15%，最大回撤 −33.52%，48 笔交易，胜率 14.6%，平均每笔 −0.21%，持仓占比 43.6%。

负结果照实列出：它是检验技术评分在扣费后是否还有信息量的诊断工具，不是盈利承诺；
未计滑点、资金费率和延迟。

## 工作原理

```mermaid
flowchart LR
    U["用户提问"] --> A["Agent 读取 SKILL.md"]
    A --> S1["scripts/kline_analyzer.py"]
    A --> S2["scripts/multi_timeframe.py"]
    A --> S3["scripts/backtest.py"]
    A --> S4["scripts/batch_analyze.py"]
    S1 --> B["Binance 公共 REST 接口"]
    S2 --> B
    S3 --> B
    S4 --> B
    S1 --> O["文字报告 / JSON / PNG 图表"]
```

核心脚本仅用标准库；只有请求画图时才惰性导入 `matplotlib`。`tests/` 有 34 个离线单测（合成 K 线，不联网）：

```bash
python3 -m unittest discover -s tests -v
```

## 配置

| 环境变量 | 用途 |
|---|---|
| `BINANCE_BASE_URL` | 逗号分隔的现货 Base URL，覆盖默认节点 |
| `BINANCE_FUTURES_BASE_URL` | 同上，用于合约接口（资金费率 / 持仓量） |

部分地区访问 Binance 公共接口会返回 HTTP 451；全部节点失败时脚本会报出原始错误，
可用上面两个变量指向可达镜像。本项目永远不需要账号或密钥。

## 局限

- **不构成投资建议**；加密货币波动极大。
- 评分与概率均为规则化启发式，不是拟合模型。
- 指标口径各平台略有差异（RSI 用 Wilder 平滑；MACD 柱为 ×2；布林带用 20 根收盘价的总体标准差）。
- 形态识别只覆盖教科书级日线/多根形态，不识别图表形态。
- 回测为收盘到收盘简化模型，无滑点、无资金费率、单仓位、固定阈值。
- 合约接口可能受网络区域限制；脚本只报告实际拿到的数据，不编造数字。

## 参与贡献

欢迎 issue 和 PR：交易所适配器（Bybit、OKX，经小型 provider 接口）、新增指标/形态与测试、
更贴近实盘的回测（滑点、资金费率、滚动评估）、README / SKILL 翻译。
请保持核心脚本零第三方依赖，并为新逻辑补离线测试。

## License

MIT © 2026 Qiu-LingYan，见 [LICENSE](LICENSE)。
