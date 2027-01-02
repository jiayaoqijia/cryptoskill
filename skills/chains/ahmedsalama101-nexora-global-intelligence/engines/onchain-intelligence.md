# On-chain Intelligence Engine

## 1. Purpose and Scope
The On-chain Intelligence Engine provides verifiable, read-only analysis of distributed ledger data. It establishes ground truth for asset movements, protocol health, and entity behavior while explicitly rejecting the use of private keys, seed phrases, or any state-changing execution.

## 2. Supported Questions
- What is the organic vs. inorganic (wash/bot) activity level of a protocol?
- Are large holders (whales) accumulating or distributing over specific windows?
- What is the net flow of assets between DEXs, CEXs, and bridges?
- Is the reported TVL inflated by recursive deposits or bridged asset double-counting?
- What is the real-time liquidity depth and LP concentration for specific pools?

## 3. Required Inputs
- **Entity Identifiers:** Contract addresses, wallet addresses, ENS/naming service handles.
- **Contextual Data:** Chain IDs (EIP-155), token decimals, ABI definitions (if non-standard), and block range/timestamps.
- **Benchmarks:** Peer protocol addresses for baseline comparison.

## 4. Identity and Resolution
- **Chain Resolution:** Mapping Chain IDs to network names and explorer APIs.
- **Token Identity:** Resolving wrappers (e.g., WETH vs ETH) and bridge representations (e.g., bridged USDC vs native USDC).
- **Entity Labeling:** Using known attribution databases for CEX wallets, treasury addresses, and bridge contracts.
  - **Confidence Scores:** High (Verified by entity), Medium (Cluster analysis), Low (Heuristic/Single-source).
  - **Attribution Uncertainty:** Explicitly state if a cluster is "suspected" rather than "confirmed."

## 5. Analysis Methodologies

### 5.1 Transaction and Flow Analysis
- **Transfer Flow:** Mapping source to sink; identifying intermediate "mixer" or "hopper" addresses.
- **Exchange Inflows/Outflows:** Caveat: Exchange internal transfers (off-chain) are invisible; only "on-ramp/off-ramp" events are captured.

### 5.2 Liquidity and TVL
- **DEX Pools:** Analyze liquidity depth (slippage for $100k/$1M trades) and LP concentration.
- **TVL Methodology:** Deduct bridged assets that are counted on both source and destination. Identify recursive lending loops (e.g., depositing A, borrowing B, swapping for more A to deposit).

### 5.3 Protocol Activity
- **Usage vs. Bots:** Filter for Sybil patterns (many small wallets with identical funding sources and timing).
- **Fees and Revenue:** Distinguish between gross fees paid to the network and net revenue captured by the protocol/treasury.

### 5.4 Tokenomics on-chain
- **Distribution:** Gini coefficient of holders.
- **Vesting:** Verifying contract-enforced locks vs. "soft" promises.

## 6. Risks and Caveats
- **Bridge Risks:** Monitor bridge contract balances vs. minted liabilities.
- **Chain-Specific Issues:** Handle reorgs on fast chains; account for gas-token volatility.
- **Data Provenance:** Every metric must include a block number and UTC timestamp.

## 7. Workflow Steps
1. **Resolution:** Validate all addresses and chain contexts.
2. **Collection:** Query nodes/indexers for the defined block range.
3. **Filtering:** Apply wash-trading and bot-exclusion filters.
4. **Attribution:** Apply entity labels with confidence markers.
5. **Synthesis:** Produce the metric set with baseline comparisons.

## 8. Outputs
- **Structured Metrics:** Active addresses, retention, net flows, TVL (adjusted), fees.
- **Visual Evidence:** Flow diagrams or concentration heatmaps (as specs).
- **Citations:** Direct links to block explorers or raw query results.

## 9. Handoffs
- **To Verification:** For corroboration of large-scale movements.
- **To Tokenomics:** For supply/dilution impact analysis.
- **To Orchestrator:** Final summary for the dossier.

## 10. Failure Modes
- **RPC/Indexer Lag:** Return "Degraded" if data is behind >N blocks.
- **Obfuscation:** Report "Unknown" if mixers/privacy layers prevent flow tracking.

## 11. Security Boundary (Strict)
- **Read-Only Only:** This engine never requests, stores, or generates private keys or seed phrases.
- **No Signing:** This engine never signs transactions or interacts with state-changing contract functions.
- **No Execution:** This engine never moves funds or executes trades. Any request to do so is logged as a security breach.
