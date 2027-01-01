<div align="center">

# CryptoSkill

**El momento App Store de los agentes de IA cripto**

Antes de la App Store, los desarrolladores de iPhone distribuían sus aplicaciones por canales improvisados. Antes de npm, los desarrolladores de JavaScript se enviaban archivos zip por correo electrónico. Todo ecosistema de plataforma atraviesa la misma transición de fase: distribución fragmentada, después un registro y, por último, una explosión de construcción. Los agentes de IA cripto están en el momento del registro.

[![Skills](https://img.shields.io/badge/skills-4863-6366f1)]() [![MCP Servers](https://img.shields.io/badge/MCP%20servers-1013-f59e0b)]() [![Official](https://img.shields.io/badge/official-1507-22c55e)]() [![Categories](https://img.shields.io/badge/categories-14-22d3ee)]() [![License](https://img.shields.io/badge/license-AGPL--3.0-green)]()

[Sitio web](https://cryptoskill.org) · [Explorar skills](#panorama-de-skills) · [Servidores MCP](#servidores-mcp) · [Puntuaciones de calidad](#puntuaciones-de-calidad) · [Contribuir](CONTRIBUTING.md)

</div>

> [!CAUTION]
> **Este proyecto está en desarrollo activo.** Ninguna de las skills ni de los servidores MCP enumerados aquí ha sido auditada. Se trata de un directorio compilado por la comunidad a partir de proyectos compartidos en redes sociales, publicados en centros de skills y encontrados en repositorios públicos. No ofrecemos ninguna garantía sobre su seguridad, integridad o intenciones. Extreme la precaución con todo lo que toque billeteras, claves privadas, frases semilla o la firma de transacciones: una skill maliciosa puede comprometer a su agente y drenar sus fondos. Revise siempre el código fuente, verifique a los autores y haga su propia investigación (DYOR) antes de instalar o conceder permisos a cualquier skill o servidor MCP.

---

## Por qué existe CryptoSkill

Hoy, un desarrollador que construye un agente de IA cripto tiene que rebuscar en el repositorio de Binance, el de Kraken, el de Uniswap y en otros 50 solo para reunir un conjunto de skills funcional. Formatos distintos. Sin revisión de seguridad. Sin forma de distinguir lo oficial de lo no oficial.

CryptoSkill es la respuesta nativa del mundo cripto:

- **4863 skills** que cubren toda la pila cripto: exchanges, DeFi, billeteras, analítica, trading, identidad y pagos
- **1013 servidores MCP** para la integración directa de protocolos con Claude, Cursor, Codex y otras herramientas de IA
- **1507 skills oficiales** según la clasificación de fuentes registrada (Kraken, Binance, OKX, Uniswap, Coinbase, MoonPay, Nethermind y más)
- **Con puntuación de calidad**: cada skill se califica de 0 a 100 en documentación, seguridad y profundidad
- **Con escaneo de seguridad**: detección de credenciales (más de 160 patrones), seguridad del código y análisis de permisos
- **Actualización automática**: un flujo de trabajo programado refresca las fuentes registradas cada 6 horas, vuelve a puntuar las skills e informa de las actualizaciones fallidas o bloqueadas

## Panorama de skills

| Categoría | Skills |
|---|---:|
| Pagos | 1137 |
| Servidores MCP | 1013 |
| Exchanges | 660 |
| Herramientas de desarrollo | 453 |
| IA x Cripto | 326 |
| DeFi | 313 |
| Trading | 278 |
| Cadenas | 236 |
| Billeteras | 166 |
| Analítica | 151 |
| Mercados de predicción | 75 |
| Identidad | 37 |
| Social | 16 |
| Dex | 2 |

## Puntuaciones de calidad

Cada skill se puntúa de 0 a 100 en tres capas, con actualización cada 6 horas. Las puntuaciones son visibles en las tarjetas de cada skill en [cryptoskill.org](https://cryptoskill.org).

```
Quality Score (0-100) = Static (40) + Security (20) + Depth (40)
```

| Capa | Puntos | Qué mide |
|-------|--------|------------------|
| **Static** | 0-40 | Calidad de la documentación, integridad, actualidad, procedencia y estructura |
| **Security** | 0-20 | Seguridad de las credenciales, seguridad del código, alcance de los permisos y cadena de suministro |
| **Depth** | 0-40 | Accionabilidad, especificidad, ejemplos y manejo de errores (+ evaluación con LLM para las skills de trading) |

| Grado | Puntuación | Skills | Significado |
|-------|-------|--------|---------|
| **A** | 80-100 | 16 | Listas para producción, bien documentadas y seguras |
| **B** | 60-79 | 1069 | Buena calidad, con lagunas menores |
| **C** | 40-59 | 3642 | Utilizables, pero con lagunas importantes |
| **D** | 20-39 | 136 | Calidad mínima; úselas con precaución |

**Risk Gate**: 99% de aprobación (4836/4863). Los scripts opcionales de evaluación con LLM siguen la metodología de [crypto-skill-benchmark](https://github.com/Minara-AI/crypto-skill-benchmark); son independientes de la ejecución programada de puntuación heurística. Consulte [EVALUATION.md](docs/EVALUATION.md) para conocer el marco completo.

## Servidores MCP

**1013 servidores MCP** para cripto: la mayor colección curada centrada en el ecosistema cripto.

### Servidores MCP oficiales

| Servidor MCP | Proyecto | Instalación |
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

### Servidores MCP de la comunidad

CCXT (más de 100 exchanges), GOAT Onchain (más de 200 acciones), Helius, Jupiter, Lightning, Chainlink Feeds, deBridge, DEXScreener, Dune Analytics, StarkNet, Tatum (más de 130 redes), Whale Tracker, Chainflip y [más de 50 más](skills/mcp-servers/).

## Inicio rápido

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

## Skills oficiales

**1230 skills** clasificadas como oficiales en los metadatos de origen:

| Proyecto | Fuente |
|---|---|
| [Robinhood](https://robinhood.com/) | [Official Trading MCP documentation](https://robinhood.com/us/en/support/articles/agentic-trading-overview/) |
| [pump.fun](https://pump.fun/) | [pump-fun/pump-fun-skills](https://github.com/pump-fun/pump-fun-skills) |
| [Kraken](https://www.kraken.com/) | [krakenfx/kraken-cli](https://github.com/krakenfx/kraken-cli) |
| [MoonPay](https://www.moonpay.com/) | [moonpay/skills](https://github.com/moonpay/skills) |
| [Binance](https://www.binance.com/) | [binance/binance-skills-hub](https://github.com/binance/binance-skills-hub) |
| [Bankr](https://bankr.bot/) | [BankrBot/skills](https://github.com/BankrBot/skills) |
| [Ottie](https://github.com/jiayaoqijia/ottie) | DeFi cripto, billeteras y datos de mercado |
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

Además: Alchemy, Virtual Protocol, Privy, OpenSea, Minara, Heurist, Towns, Elsa, Venus, Lightning Labs, SushiSwap, Tenderly, Reown, Bitget Wallet, ChainGPT, SpoonOS, AIBTC, el ecosistema AElf (TomorrowDAO, AelfScan, Portkey, Awaken), ICP/dfinity, Hedera, Injective, Flow, XMTP, OpenOcean y [1013 servidores MCP](#servidores-mcp).

## Enviar una skill

La forma más sencilla: **[abrir un issue en GitHub](https://github.com/jiayaoqijia/cryptoskill/issues/new?template=skill_submission.md&title=%5BSubmit%5D+)**

O escriba a maintainers+cryptoskills@altresear.ch con el nombre de la skill, su URL de GitHub y su categoría.

## Bot de actualización automática

Un flujo de trabajo de GitHub Actions se ejecuta cada seis horas:

1. Refresca las fuentes registradas de GitHub y ClawHub, incluidas las bibliotecas y referencias incluidas
2. Encuentra skills reales en los repositorios configurados y busca en GitHub nuevos candidatos
3. Comprueba los paquetes modificados con la puerta de seguridad del registro y conserva las ediciones locales
4. Registra las revisiones de origen, los hashes de los archivos y los fallos por fuente
5. Reconstruye el catálogo, las puntuaciones, los manifiestos de confianza, las páginas y las estadísticas
6. Ejecuta las pruebas de regresión y de navegador antes de confirmar conjuntamente las skills y los artefactos generados

Ejecute `bash scripts/run-bot.sh` para una actualización local, o añada `--dry-run` para obtener una vista previa.
Consulte [Maintenance](docs/MAINTENANCE.md) para la configuración y los modos de actualización, y
[el último informe de fuentes](docs/sync-report.json) para la cobertura y las fuentes sin resolver.

## Aspectos legales

- [Términos del servicio](https://cryptoskill.org/terms.html) · [Política de privacidad](https://cryptoskill.org/privacy.html)

## Licencia

**AGPL-3.0**: consulte [LICENSE](LICENSE). Las skills individuales conservan sus licencias originales (en su mayoría MIT-0).

## La pila del agente de IA cripto

| Capa | Proyecto | Función |
|---|---|---|
| **Agentes** | [Ottie](https://github.com/jiayaoqijia/ottie), Claude Code, OpenClaw, Codex | Ejecutan tareas usando skills |
| **Skills** | **CryptoSkill** | Descubrir, instalar y verificar skills específicas de cripto |
| **Identidad** | [ERC-8004](https://github.com/jiayaoqijia/8004), 8004scan | Identidad y reputación de agentes en cadena |
| **Pagos** | [x402](https://github.com/coinbase/x402), USDC | Micropagos de agente a agente |

## Agradecimientos

### Fuentes de skills

| Fuente | Skills | Descripción |
|---|---|---|
| [ClawHub](https://clawhub.ai) | 200+ | Registro comunitario de skills para agentes OpenClaw |
| [Awesome Ethereum AI Skills](https://github.com/rickkdev/awesome-ethereum-ai-skills) | 24 | Directorio curado de skills de IA para Ethereum |
| [Trail of Bits](https://github.com/trailofbits/skills) | Seguridad | Pruebas de seguridad de contratos inteligentes |
| [OpenZeppelin](https://mcp.openzeppelin.com) | MCP | Buenas prácticas de seguridad en Solidity |
| [Nethermind](https://github.com/NethermindEth/defi-skills) | DeFi | Constructor de transacciones DeFi (13 protocolos, 53 acciones) |
| [Tenderly](https://docs.tenderly.co/mcp-server) | MCP | Simulación y depuración de contratos inteligentes |
| [CoinPaprika](https://github.com/coinpaprika/coinpaprika-mcp) | MCP | Datos de mercado cripto (más de 12 000 monedas, más de 350 exchanges) |

### Marcos y estándares

- [OpenClaw](https://github.com/nicholasgriffintn/openclaw): marco de agentes que impulsa el formato SKILL.md
- [ERC-8004](https://github.com/jiayaoqijia/8004): estándar de identidad de agentes en cadena
- [x402](https://github.com/coinbase/x402): protocolo de pago para agentes HTTP 402
- [crypto-skill-benchmark](https://github.com/Minara-AI/crypto-skill-benchmark): marco de evaluación de skills

Cada skill incluye un archivo `SOURCE.md` que acredita a su autor original y a su repositorio de origen.
