<div align="center">

# CryptoSkill

**暗号資産 AI エージェントの App Store の瞬間**

App Store の前、iPhone 開発者は ad hoc のチャネルでアプリを配った。npm の前、JavaScript 開発者は zip をメールで送った。すべてのプラットフォーム生態系は同じ相転移を通る：断片化した配布、次にレジストリ、次に構築の爆発。暗号資産 AI エージェントはレジストリの瞬間にいる。

[![Skills](https://img.shields.io/badge/skills-4862-6366f1)]() [![MCP Servers](https://img.shields.io/badge/MCP%20servers-1013-f59e0b)]() [![Official](https://img.shields.io/badge/official-1506-22c55e)]() [![Categories](https://img.shields.io/badge/categories-14-22d3ee)]() [![License](https://img.shields.io/badge/license-AGPL--3.0-green)]()

[ウェブサイト](https://cryptoskill.org) · [Skills を見回る](#skills-overview) · [MCP サーバー](#mcp-servers) · [品質スコア](#quality-scores) · [貢献](CONTRIBUTING.md)

</div>

> [!CAUTION]
> **このプロジェクトは活発な開発中。** ここに列挙されるスキルも MCP サーバーも監査されていない。これはソーシャルメディアで共有され、スキルハブに列挙され、公開リポジトリで見つかったプロジェクトのコミュニティ編集ディレクトリである。安全性、整合性、意図について保証しない。ウォレット、秘密鍵、シード句、取引署名に触れるものは極度に注意せよ — 悪意あるスキルはエージェントを侵害し資金を空にできる。常にソースコードを確認し、著者を確認し、インストールや権限付与前に自分で調べよ（DYOR）。

---

## CryptoSkill が存在する理由

今日暗号資産 AI エージェントを作る開発者は、動くスキルセットを組み合わせるために Binance のリポジトリ、Kraken のリポジトリ、Uniswap のリポジトリと他 50 を探索しなければならない。形式も違う。セキュリティレビューもない。公式と非公式の区別もできない。

CryptoSkill は暗号資産ネイティブの答え：

- **4862 スキル** が暗号資産フルスタックをカバー — 取引所、DeFi、ウォレット、アナリティクス、トレーディング、アイデンティティ、支払い
- **1013 MCP サーバー** が Claude、Cursor、Codex や他の AI ツールとの直接プロトコル統合
- **1506 公式スキル** が記録されたソース分類（Kraken、Binance、OKX、Uniswap、Coinbase、MoonPay、Nethermind など）による
- **品質スコア付き** — 全スキルをドキュメント、セキュリティ、深さで 0-100 評価
- **セキュリティスキャン** — 資格情報検出（160+ パターン）、コード安全、権限分析
- **自動更新** — スケジュールされたワークフローが 6 時間ごとに記録ソースを更新し、スキルを再スコアし、失敗やブロックされた更新を報告

## Skills 概要

| カテゴリ | スキル |
|---|---:|
| 支払い | 1137 |
| MCP サーバー | 1013 |
| 取引所 | 660 |
| 開発ツール | 453 |
| AI x 暗号資産 | 326 |
| DeFi | 313 |
| トレーディング | 277 |
| チェーン | 236 |
| ウォレット | 166 |
| アナリティクス | 151 |
| 予測市場 | 75 |
| アイデンティティ | 37 |
| ソーシャル | 16 |
| Dex | 2 |

## 品質スコア

全スキルは三層で 0-100 スコアされ、6 時間ごとに更新。スコアは [cryptoskill.org](https://cryptoskill.org) のスキルカードで見える。

```
品質スコア (0-100) = Static (40) + Security (20) + Depth (40)
```

| 層 | 点 | 何を選ぶ |
|-------|--------|-----------------|
| **Static** | 0-40 | ドキュメント品質、完全性、新しさ、出典、構造 |
| **Security** | 0-20 | 資格情報の安全、コード安全、権限範囲、サプライチェーン |
| **Depth** | 0-40 | 実行可能性、具体性、例、エラー処理（+ トレーディングスキルは LLM 評価） |

| 等級 | スコア | スキル | 意味 |
|-------|-------|--------|---------|
| **A** | 80-100 | 16 | 本番可用、よく文書化、安全 |
| **B** | 60-79 | 1070 | 良好、軽微な欠点 |
| **C** | 40-59 | 3640 | 使えるが大きな欠点 |
| **D** | 20-39 | 136 | 最小品質、注意して使え |

**リスクゲート**: 99% 合格（4835/4862）。オプションの LLM 評価スクリプトは [crypto-skill-benchmark](https://github.com/Minara-AI/crypto-skill-benchmark) 手法に従う；スケジュールされたヒューリスティックスコアリングランとは別。完全な枠組みは [EVALUATION.md](docs/EVALUATION.md)。

## MCP サーバー

**1013 MCP サーバー** が暗号資産向け — 暗号資産生態系に焦点を当てた最大のキュレーション集。

### 公式 MCP サーバー

| MCP サーバー | プロジェクト | インストール |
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

### コミュニティ MCP サーバー

CCXT（100+ 取引所）、GOAT Onchain（200+ アクション）、Helius、Jupiter、Lightning、Chainlink Feeds、deBridge、DEXScreener、Dune Analytics、StarkNet、Tatum（130+ ネットワーク）、Whale Tracker、Chainflip、と [50+ もっと](skills/mcp-servers/)。

## クイックスタート

```bash
# レジストリをクローン
git clone https://github.com/jiayaoqijia/cryptoskill.git /tmp/cs

# スキルをインストール（Claude Code）
cp -r /tmp/cs/skills/exchanges/binance-spot-api .claude/skills/

# MCP サーバーをインストール
claude mcp add blockscout https://mcp.blockscout.com/mcp

# または ClawHub CLI 経由
npm i -g clawhub && clawhub install binance-spot-api
```

## 公式スキル

ソースメタデータで公式と分類された **1230 スキル**：

| プロジェクト | ソース |
|---|---|
| [Robinhood](https://robinhood.com/) | [公式トレーディング MCP ドキュメント](https://robinhood.com/us/en/support/articles/agentic-trading-overview/) |
| [pump.fun](https://pump.fun/) | [pump-fun/pump-fun-skills](https://github.com/pump-fun/pump-fun-skills) |
| [Kraken](https://www.kraken.com/) | [krakenfx/kraken-cli](https://github.com/krakenfx/kraken-cli) |
| [MoonPay](https://www.moonpay.com/) | [moonpay/skills](https://github.com/moonpay/skills) |
| [Binance](https://www.binance.com/) | [binance/binance-skills-hub](https://github.com/binance/binance-skills-hub) |
| [Bankr](https://bankr.bot/) | [BankrBot/skills](https://github.com/BankrBot/skills) |
| [Ottie](https://github.com/jiayaoqijia/ottie) | 暗号資産 DeFi、ウォレット、市場データ |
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

他に：Alchemy、Virtual Protocol、Privy、OpenSea、Minara、Heurist、Towns、Elsa、Venus、Lightning Labs、SushiSwap、Tenderly、Reown、Bitget Wallet、ChainGPT、SpoonOS、AIBTC、AElf 生態系（TomorrowDAO、AelfScan、Portkey、Awaken）、ICP/dfinity、Hedera、Injective、Flow、XMTP、OpenOcean、と [1013 MCP サーバー](#mcp-servers)。

## スキルを提出する

一番易しい： **[GitHub Issue を開く](https://github.com/jiayaoqijia/cryptoskill/issues/new?template=skill_submission.md&title=%5BSubmit%5D+)**

またはスキル名、GitHub URL、カテゴリを添えて maintainers+cryptoskills@altresear.ch へメール。

## 自動更新ボット

GitHub Actions ワークフローが六時間ごとに動く：

1. バンドルされたライブラリと参照を含め記録された GitHub と ClawHub ソースを更新
2. 設定されたリポジトリで実スキルを見つけ、GitHub を新候補で検索
3. 変更されたバンドルをレジストリのセキュリティゲートで確認し、ローカル編集を保持
4. アップストリーム改訂、ファイルハッシュ、ソース別失敗を記録
5. カタログ、スコア、トラストマニフェスト、ページ、統計を再構築
6. スキルと生成アーティファクトを一緒にコミット前に回帰とブラウザテスト

ローカル更新は `bash scripts/run-bot.sh`、プレビューは `--dry-run` を追加。セットアップと更新モードは [Maintenance](docs/MAINTENANCE.md)、カバレッジと未解決ソースは [最新ソースレポート](docs/sync-report.json)。

## 法務

- [利用規約](https://cryptoskill.org/terms.html) · [プライバシーポリシー](https://cryptoskill.org/privacy.html)

## ライセンス

**AGPL-3.0** — [LICENSE](LICENSE) を見よ。個々のスキルは元のライセンス（主に MIT-0）を保つ。

## 暗号資産 AI エージェントスタック

| 層 | プロジェクト | 役割 |
|---|---|---|
| **エージェント** | [Ottie](https://github.com/jiayaoqijia/ottie)、Claude Code、OpenClaw、Codex | スキルを使ってタスク実行 |
| **スキル** | **CryptoSkill** | 暗号資産固有スキルを発見、インストール、検証 |
| **アイデンティティ** | [ERC-8004](https://github.com/jiayaoqijia/8004)、8004scan | オンチェーンのエージェントアイデンティティと評判 |
| **支払い** | [x402](https://github.com/coinbase/x402)、USDC | エージェント間マイクロペイメント |