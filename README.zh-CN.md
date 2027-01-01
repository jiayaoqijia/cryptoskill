<div align="center">

# CryptoSkill

**加密 AI 智能体的 App Store 时刻**

在 App Store 出现之前，iPhone 开发者通过临时渠道分发应用。在 npm 出现之前，JavaScript 开发者靠邮件发送 zip 文件。每个平台生态都会经历同样的阶段转变：碎片化分发，然后是注册表，然后是构建的爆发。加密 AI 智能体正处在注册表时刻。

[![Skills](https://img.shields.io/badge/skills-4959-6366f1)]() [![MCP Servers](https://img.shields.io/badge/MCP%20servers-1079-f59e0b)]() [![Official](https://img.shields.io/badge/official-1509-22c55e)]() [![Categories](https://img.shields.io/badge/categories-14-22d3ee)]() [![License](https://img.shields.io/badge/license-AGPL--3.0-green)]()

[网站](https://cryptoskill.org) · [浏览技能](#skills-overview) · [MCP 服务器](#mcp-servers) · [质量评分](#quality-scores) · [参与贡献](CONTRIBUTING.md)

</div>

> [!CAUTION]
> **本项目正在积极开发中。** 此处列出的技能或 MCP 服务器均未经过审计。这是一个社区汇编的目录，收录了在社交媒体上分享、在技能中心列出以及在公共仓库中发现的项目。我们对其安全性、完整性或意图不作任何保证。对于任何涉及钱包、私钥、助记词或交易签名的东西，务必极度谨慎——一个恶意技能可能会攻陷你的智能体并掏空你的资金。在安装任何技能或 MCP 服务器或向其授予权限之前，务必审查源代码、核实作者，并自行做研究（DYOR）。

---

## CryptoSkill 为何存在

如今，构建加密 AI 智能体的开发者不得不翻遍 Binance 的仓库、Kraken 的仓库、Uniswap 的仓库以及其他 50 个仓库，才能拼凑出一套可用的技能集。格式各异。没有安全审查。无从分辨官方与非官方。

CryptoSkill 是加密原生的答案：

- **4959 个技能**，覆盖完整的加密技术栈——交易所、DeFi、钱包、分析、交易、身份、支付
- **1079 个 MCP 服务器**，可与 Claude、Cursor、Codex 和其他 AI 工具直接进行协议集成
- **1509 个官方技能**（按记录的来源分类；Kraken、Binance、OKX、Uniswap、Coinbase、MoonPay、Nethermind 等）
- **质量评分**——每个技能在文档、安全性和深度方面按 0-100 分评分
- **安全扫描**——凭据检测（160 多种模式）、代码安全性、权限分析
- **自动更新**——定时工作流每 6 小时刷新记录的来源、重新评分技能，并报告失败或受阻的更新

## Skills Overview

| 类别 | 技能数 |
|---|---:|
| 支付 | 1137 |
| MCP 服务器 | 1079 |
| 交易所 | 662 |
| 开发工具 | 458 |
| AI x 加密 | 326 |
| DeFi | 313 |
| 交易 | 298 |
| 链 | 236 |
| 钱包 | 166 |
| 分析 | 154 |
| 预测市场 | 75 |
| 身份 | 37 |
| 社交 | 16 |
| Dex | 2 |

## Quality Scores

每个技能在三个层面按 0-100 分评分，每 6 小时更新一次。评分可在 [cryptoskill.org](https://cryptoskill.org) 的技能卡片上查看。

```
Quality Score (0-100) = Static (40) + Security (20) + Depth (40)
```

| 层面 | 分数 | 衡量内容 |
|-------|--------|-----------------|
| **静态** | 0-40 | 文档质量、完整性、新鲜度、来源、结构 |
| **安全** | 0-20 | 凭据安全、代码安全、权限范围、供应链 |
| **深度** | 0-40 | 可操作性、具体性、示例、错误处理（交易技能另加 LLM 评估） |

| 等级 | 分数 | 技能数 | 含义 |
|-------|-------|--------|---------|
| **A** | 80-100 | 15 | 可用于生产环境，文档完善，安全 |
| **B** | 60-79 | 1104 | 质量良好，略有不足 |
| **C** | 40-59 | 3704 | 可用，但存在明显不足 |
| **D** | 20-39 | 136 | 质量最低，谨慎使用 |

**风险门槛**：99% 通过（4932/4959）。可选的 LLM 评估脚本遵循 [crypto-skill-benchmark](https://github.com/Minara-AI/crypto-skill-benchmark) 方法；它们与定时的启发式评分运行相互独立。完整框架见 [EVALUATION.md](docs/EVALUATION.md)。

## MCP Servers

**1079 个 MCP 服务器**服务于加密领域——这是专注于加密生态的最大精选集合。

### 官方 MCP 服务器

| MCP 服务器 | 项目 | 安装 |
|---|---|---|
| [Alchemy](skills/mcp-servers/alchemy-mcp/) | Alchemy | `claude mcp add alchemy` |
| [Blockscout](skills/mcp-servers/blockscout-mcp/) | Blockscout | `claude mcp add blockscout https://mcp.blockscout.com/mcp` |
| [BNB Chain](skills/mcp-servers/bnbchain-mcp/) | BNB Chain | `git clone bnb-chain/bnbchain-mcp` |
| [Coinbase AgentKit](skills/mcp-servers/coinbase-agentkit/) | Coinbase | `npm create onchain-agent@latest` |
| [CoinGecko](skills/mcp-servers/coingecko-mcp-official/) | CoinGecko | `npx @coingecko/coingecko-mcp` |
| [EigenLayer](skills/mcp-servers/eigenlayer-mcp/) | Layr-Labs | `claude mcp add --transport sse eigenlayer ...` |
| [Kraken CLI](skills/mcp-servers/kraken-cli-mcp/) | Kraken | `git clone krakenfx/kraken-cli` |
| [Monad](skills/mcp-servers/monad-mcp/) | Monad | `git clone monad-developers/monad-mcp` |
| [NEAR](skills/mcp-servers/near-mcp/) | NEAR | `git clone nearai/near-mcp` |
| [Solana](skills/mcp-servers/solana-mcp-official/) | Solana Foundation | `git clone solana-foundation/solana-mcp-official` |
| [Tenderly](skills/mcp-servers/tenderly-mcp/) | Tenderly | `claude mcp add tenderly --transport http https://mcp.tenderly.co/mcp` |
| [CoinPaprika](skills/mcp-servers/coinpaprika-mcp/) | CoinPaprika | `npx @coinpaprika/mcp` |

### 社区 MCP 服务器

CCXT（100 多家交易所）、GOAT Onchain（200 多个操作）、Helius、Jupiter、Lightning、Chainlink Feeds、deBridge、DEXScreener、Dune Analytics、StarkNet、Tatum（130 多个网络）、Whale Tracker、Chainflip，以及[另外 50 多个](skills/mcp-servers/)。

## 快速开始

```bash
# Clone the registry
git clone https://github.com/jiayaoqijia/cryptoskill.git /tmp/cs

# Install a skill (Claude Code)
cp -r /tmp/cs/skills/exchanges/binance-spot-api .claude/skills/

# Install an MCP server
claude mcp add blockscout https://mcp.blockscout.com/mcp

# Or via ClawHub CLI
npm i -g clawhub && clawhub install binance-spot-api
```

## 官方技能

在来源元数据中被归类为官方的 **1230 个技能**：

| 项目 | 来源 |
|---|---|
| [Robinhood](https://robinhood.com/) | [官方交易 MCP 文档](https://robinhood.com/us/en/support/articles/agentic-trading-overview/) |
| [pump.fun](https://pump.fun/) | [pump-fun/pump-fun-skills](https://github.com/pump-fun/pump-fun-skills) |
| [Kraken](https://www.kraken.com/) | [krakenfx/kraken-cli](https://github.com/krakenfx/kraken-cli) |
| [MoonPay](https://www.moonpay.com/) | [moonpay/skills](https://github.com/moonpay/skills) |
| [Binance](https://www.binance.com/) | [binance/binance-skills-hub](https://github.com/binance/binance-skills-hub) |
| [Bankr](https://bankr.bot/) | [BankrBot/skills](https://github.com/BankrBot/skills) |
| [Ottie](https://github.com/jiayaoqijia/ottie) | 加密 DeFi、钱包、市场数据 |
| [OKX](https://www.okx.com/) | [okx/onchainos-skills](https://github.com/okx/onchainos-skills) |
| [Gate.io](https://www.gate.io/) | ClawHub: gate-exchange |
| [DefiLlama](https://defillama.com/) | [DefiLlama/defillama-skills](https://github.com/DefiLlama/defillama-skills) |
| [Nansen](https://www.nansen.ai/) | ClawHub: nansen-devops |
| [Base](https://base.org/) | [base/skills](https://github.com/base/skills) |
| [Circle (USDC)](https://www.circle.com/) | [circlefin/skills](https://github.com/circlefin/skills) |
| [Coinbase Wallet](https://www.coinbase.com/) | [coinbase/agentic-wallet-skills](https://github.com/coinbase/agentic-wallet-skills) |
| [Uniswap](https://uniswap.org/) | [Uniswap/uniswap-ai](https://github.com/Uniswap/uniswap-ai) |
| [Bitget](https://www.bitget.com/) | [BitgetLimited/agent_hub](https://github.com/BitgetLimited/agent_hub) |
| [KuCoin](https://www.kucoin.com/) | [Kucoin/kucoin-skills-hub](https://github.com/Kucoin/kucoin-skills-hub) |
| [Rocket Pool](https://rocketpool.net/) | [rocket-pool/skills](https://github.com/rocket-pool/skills) |
| [CoinMarketCap](https://coinmarketcap.com/) | ClawHub: bryan-cmc |
| [KyberSwap](https://kyberswap.com/) | [KyberNetwork/kyberswap-skills](https://github.com/KyberNetwork/kyberswap-skills) |
| [Pendle](https://www.pendle.finance/) | [pendle-finance/pendle-ai](https://github.com/pendle-finance/pendle-ai) |
| [MetaMask](https://metamask.io/) | [MetaMask/openclaw-skills](https://github.com/MetaMask/openclaw-skills) |
| [GMX](https://gmx.io/) | [gmx-io/gmx-ai](https://github.com/gmx-io/gmx-ai) |
| [Nethermind](https://nethermind.io/) | [NethermindEth/defi-skills](https://github.com/NethermindEth/defi-skills) |
| [GMGN](https://gmgn.ai/) | [GMGNAI/gmgn-skills](https://github.com/GMGNAI/gmgn-skills) |
| [Chainlink](https://chain.link/) | [smartcontractkit/chainlink-agent-skills](https://github.com/smartcontractkit/chainlink-agent-skills) |
| [Helius](https://helius.dev/) | [helius-labs/core-ai](https://github.com/helius-labs/core-ai) |
| [QuickNode](https://www.quicknode.com/) | [quiknode-labs/blockchain-skills](https://github.com/quiknode-labs/blockchain-skills) |
| [Worldcoin](https://worldcoin.org/) | [worldcoin/agentkit](https://github.com/worldcoin/agentkit) |
| [Aptos](https://aptoslabs.com/) | [aptos-labs/aptos-agent-skills](https://github.com/aptos-labs/aptos-agent-skills) |
| [SendAI](https://sendai.fun/) | [sendaifun/skills](https://github.com/sendaifun/skills) |
| [Crypto.com](https://crypto.com/) | [crypto-com/crypto-agent-trading](https://github.com/crypto-com/crypto-agent-trading) |
| [Blockscout](https://www.blockscout.com/) | [blockscout/agent-skills](https://github.com/blockscout/agent-skills) |
| [Celo](https://celo.org/) | [celo-org/agent-skills](https://github.com/celo-org/agent-skills) |
| [CoinPaprika](https://coinpaprika.com/) | [coinpaprika/claude-marketplace](https://github.com/coinpaprika/claude-marketplace) |
| [Trail of Bits](https://trailofbits.com/) | [trailofbits/slither-mcp](https://github.com/trailofbits/slither-mcp) |
| [Polymarket](https://polymarket.com/) | [Polymarket/agent-skills](https://github.com/Polymarket/agent-skills) |
| [Dune Analytics](https://dune.com/) | [duneanalytics/skills](https://github.com/duneanalytics/skills) |
| [Bybit](https://www.bybit.com/) | [bybit-exchange/skills](https://github.com/bybit-exchange/skills) |

此外还有：Alchemy、Virtual Protocol、Privy、OpenSea、Minara、Heurist、Towns、Elsa、Venus、Lightning Labs、SushiSwap、Tenderly、Reown、Bitget Wallet、ChainGPT、SpoonOS、AIBTC、AElf 生态（TomorrowDAO、AelfScan、Portkey、Awaken）、ICP/dfinity、Hedera、Injective、Flow、XMTP、OpenOcean，以及 [1079 个 MCP 服务器](#mcp-servers)。

## 提交技能

最简单的方式：**[创建一个 GitHub Issue](https://github.com/jiayaoqijia/cryptoskill/issues/new?template=skill_submission.md&title=%5BSubmit%5D+)**

或者发送邮件至 maintainers+cryptoskills@altresear.ch，并附上技能名称、GitHub URL 和类别。

## 自动更新机器人

一个 GitHub Actions 工作流每六小时运行一次：

1. 刷新记录的 GitHub 和 ClawHub 来源，包括捆绑的库和参考资料
2. 在配置的仓库中查找真实技能，并搜索 GitHub 寻找新候选
3. 用注册表的安全门槛检查变更的捆绑包，并保留本地编辑
4. 记录上游版本、文件哈希和各来源的失败情况
5. 重建目录、评分、信任清单、页面和统计数据
6. 在将技能和生成的产物一并提交之前，运行回归测试和浏览器测试

运行 `bash scripts/run-bot.sh` 可进行本地刷新，或添加 `--dry-run` 进行预览。
设置和更新模式见[维护](docs/MAINTENANCE.md)，
覆盖范围和未解决的来源见[最新来源报告](docs/sync-report.json)。

## 法律

- [服务条款](https://cryptoskill.org/terms.html) · [隐私政策](https://cryptoskill.org/privacy.html)

## 许可证

**AGPL-3.0**——见 [LICENSE](LICENSE)。各个技能保留其原始许可证（大多为 MIT-0）。

## 加密 AI 智能体技术栈

| 层级 | 项目 | 作用 |
|---|---|---|
| **智能体** | [Ottie](https://github.com/jiayaoqijia/ottie)、Claude Code、OpenClaw、Codex | 使用技能执行任务 |
| **技能** | **CryptoSkill** | 发现、安装和验证加密专用技能 |
| **身份** | [ERC-8004](https://github.com/jiayaoqijia/8004)、8004scan | 链上智能体身份与声誉 |
| **支付** | [x402](https://github.com/coinbase/x402)、USDC | 智能体间微支付 |

## 致谢

### 技能来源

| 来源 | 技能数 | 描述 |
|---|---|---|
| [ClawHub](https://clawhub.ai) | 200+ | 面向 OpenClaw 智能体的社区技能注册表 |
| [Awesome Ethereum AI Skills](https://github.com/rickkdev/awesome-ethereum-ai-skills) | 24 | 精选的以太坊 AI 技能目录 |
| [Trail of Bits](https://github.com/trailofbits/skills) | 安全 | 智能合约安全测试 |
| [OpenZeppelin](https://mcp.openzeppelin.com) | MCP | Solidity 安全最佳实践 |
| [Nethermind](https://github.com/NethermindEth/defi-skills) | DeFi | DeFi 交易构建器（13 个协议、53 个操作） |
| [Tenderly](https://docs.tenderly.co/mcp-server) | MCP | 智能合约模拟与调试 |
| [CoinPaprika](https://github.com/coinpaprika/coinpaprika-mcp) | MCP | 加密市场数据（1.2 万多种币、350 多家交易所） |

### 框架与标准

- [OpenClaw](https://github.com/nicholasgriffintn/openclaw)——支撑 SKILL.md 格式的智能体框架
- [ERC-8004](https://github.com/jiayaoqijia/8004)——链上智能体身份标准
- [x402](https://github.com/coinbase/x402)——HTTP 402 智能体支付协议
- [crypto-skill-benchmark](https://github.com/Minara-AI/crypto-skill-benchmark)——技能评估框架

每个技能都包含一个 `SOURCE.md` 文件，注明其原始作者和来源仓库。
