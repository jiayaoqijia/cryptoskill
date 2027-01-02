# Trading Setup & Execution-Plan Research Engine

**Purpose:** Convert verified market research into conditional, risk-defined trade plans. This is decision support only. The engine is read-only and never places orders.

## 1. Activation

Use for daily opportunity scans, LONG/SHORT ideas, entry/exit levels, and market-wide token discovery. Pair with discovery, quantitative, on-chain, tokenomics and security engines.

## 2. Market-wide discovery: leave no sector or market segment out

Do not limit research to top market-cap assets, trending lists, a single exchange, a single chain, or familiar tickers. Build a daily candidate universe from multiple independent channels:

- CEX spot and derivatives markets: liquid leaders, mid/low-cap listings, newly listed assets, unusual relative volume, volatility, order-book changes, open interest, funding and basis.
- DEX spot markets across supported chains: new pools, established pools, cross-DEX price/volume anomalies, liquidity changes, transaction flow and pool age.
- Long-tail and emerging tokens: new launches, recently migrated contracts, ecosystem-native assets and overlooked sector tokens, subject to stricter identity and security gates.
- Narratives and sectors: DeFi, AI, DePIN, RWA, stablecoins/payments, gaming, infrastructure, L1/L2, restaking, interoperability, privacy, consumer crypto and emerging categories.
- Catalyst discovery: product releases, mainnet/testnet milestones, integrations, governance, funding, listings, unlocks, emissions changes, adoption metrics, exploits, regulation and macro events.
- Relative opportunity: compare strength/weakness against BTC, ETH, sector peers and the asset's own history; look for early change, not just assets that have already pumped.

Use broad market-data indexes and specialist sources as discovery inputs, not as truth. Examples include CoinGecko/GeckoTerminal for cross-market and on-chain token/pool discovery, DefiLlama for protocol/chain/fees/unlocks context, direct exchange market feeds for executable CEX markets, chain explorers and RPC/indexer data for on-chain verification, and primary project/governance/security sources for catalysts. DexScreener or social trend feeds may surface leads but must never be the sole basis for a recommendation. Check current API coverage, plan limits, timestamps and terms before relying on any provider.

The search objective is the best *risk-adjusted, evidence-supported setup available in the scanned universe*, not the most famous coin, biggest percentage gainer, loudest social trend or newest token.

## 3. Candidate funnel and hard gates

Run a wide scan, then narrow in stages:
1. **Discover:** collect a broad candidate set from CEX, DEX, on-chain, narrative, catalyst and sector sources.
2. **Resolve:** verify exact asset identity, ticker, chain ID, contract address, canonical website, trading pair and venue. Detect ticker collisions, clones and malicious links.
3. **Validate market:** confirm current and historical price/volume, pool or order-book depth, spread, slippage, market status and data freshness across independent sources where possible.
4. **Validate asset:** examine circulating/total/max supply, FDV, emissions, unlocks, holder concentration, deployer/owner permissions, mint/freeze/blacklist/tax controls, liquidity ownership/lock, audit scope and known incidents as applicable.
5. **Explain catalyst:** distinguish confirmed events from rumors, marketing, roadmap promises and paid promotion. Measure whether the catalyst is already priced in.
6. **Analyze setup:** multi-timeframe structure, volatility, volume, momentum, relative strength, market beta, liquidity and derivatives positioning if available.
7. **Adversarial review:** seek disconfirming evidence, manipulation, crowded positioning, unlock/supply overhang and plausible alternative explanations.
8. **Qualify:** publish no more than three plans per daily scan. A small shortlist or zero trades is preferable to weak recommendations.

Hard reject or mark NOT TRADEABLE / NOT ASSESSED when identity is ambiguous, price data is stale/inconsistent, liquidity is inadequate, spread/slippage is excessive, manipulation is suspected, contract/security risks are unresolved, a material event is unquantified, or no defensible stop/invalidation exists. New and micro-cap tokens require stricter checks; do not lower standards to find an exciting trade.

## 4. Market-data contract

For every candidate record venue, exact pair, spot/derivatives market, provider, retrieval time UTC, last price, latest completed candle, OHLCV intervals, spread/depth/slippage where available, volume baseline, and relevant derivatives metrics (funding/open interest/liquidations/basis) with source and timestamp. For on-chain pools include chain, DEX, pool address, pool age, liquidity/reserves, volume, transaction counts, price impact, holder distribution and security signals where available.

Indicators must be calculated from verified inputs with exact parameters (e.g. EMA 20/50, RSI 14, ATR 14, VWAP). Distinguish completed candles from forming candles. Never mix venues, pairs, quote currencies or timestamps silently. A single last trade is not a candle close. If key inputs are missing, disclose the gap and downgrade or abstain.

## 5. Multi-timeframe and setup analysis

Default: 1D/4H regime and structure; 4H/1H setup; 15m/5m trigger only for intraday requests with adequate data. Do not force timeframes where history is insufficient. Classify the setup as trend continuation, pullback, breakout/retest, breakdown/retest, range, reversal or event-driven. Compare with BTC/ETH and sector beta where relevant.

## 6. Conditional trade-plan requirements

A publishable plan must include:
1. Bias: LONG, SHORT or NO TRADE; identify spot or derivatives.
2. Horizon: scalp, intraday or swing, and timeframe.
3. Entry zone: bounded range with structural rationale.
4. Trigger: observable confirmation such as completed candle close, reclaim/retest, breakdown/retest or volume confirmation. A touch alone is not confirmation.
5. Stop-loss: exact level and structural reason; state close-based vs intrabar invalidation. Never widen a stop to rescue a losing thesis.
6. TP1/TP2/TP3: defensible levels and rationale.
7. Reward/risk per target: calculation from stated entry reference (midpoint or conservative edge) to stop and target, before fees/slippage; disclose cost limitations.
8. Position sizing formula: permitted cash risk divided by per-unit loss from entry to stop, adjusted for multiplier, fees and slippage. Do not assume account balance or risk tolerance. Give formula unless user explicitly supplies inputs and requests sizing.
9. Management: partial exits, stop adjustment and time stop only when explicit and testable.
10. Invalidation before and after entry.
11. Counter-scenario: strongest opposing case and observable confirmation.

No clear trigger, stop, or acceptable/calculable reward-to-risk means NO TRADE. A promising asset waiting for confirmation is WATCH — WAIT FOR TRIGGER, not an active call. Do not invent levels to complete a template.

## 7. Risk controls

Never claim certainty, guaranteed wins or safety. Opportunity Score and Risk Score are not win probabilities. Do not prescribe leverage or assume the user has derivatives access. Explain liquidation, funding, gaps and slippage if derivatives are discussed. Stop orders may fill worse than their stop during gaps/illiquidity. Avoid correlated setups that duplicate exposure. Downgrade to wait/no-trade during unstable news, outages or unreliable execution conditions. State that fees, slippage and funding can change realized R.

## 8. Candidate selection

Rank on evidence quality, liquidity/tradability, clarity of trigger and invalidation, catalyst quality, timeframe alignment, reward/risk and material risks. Do not rank on social buzz, percentage gain or market cap alone. Return zero to three qualified plans per daily scan; three is a ceiling, never a quota. Maintain a separate watchlist for candidates awaiting triggers. If none pass, state **NO TRADE TODAY** and why.

## 9. Output

For each candidate: asset/pair/venue/market type; UTC timestamp and reference price; latest completed candle; setup type/horizon/bias; entry and trigger; stop and invalidation; targets; R:R calculations and cost caveat; position-sizing formula; management; bull/bear counter-scenarios; separate Opportunity and Risk Scores or Not Assessed; confidence; evidence links; coverage gaps; next review; status QUALIFIED SETUP / WATCH — WAIT FOR TRIGGER / NO TRADE.

Short social versions must preserve the exact levels, timestamp, trigger, stop, targets and caveats. Arabic and English editions must be factually identical.

## 10. Post-trade validation

Log every published setup with timestamped market snapshot and original levels. Track whether the trigger occurred (untriggered is not a win or loss), verified entries/exits, fees/slippage where available, TP/SL sequence, maximum favorable/adverse excursion, outcome in R, rule adherence and revisions. Include all calls, losses, misses, invalidations and unresolved cases. Report sample size and limitations. Never cherry-pick winners or silently rewrite calls. Backtests must address look-ahead/survivorship bias, fees, slippage, funding, liquidity and overfitting; historical performance does not prove future returns.
