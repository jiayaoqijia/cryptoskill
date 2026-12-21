---
name: axivault-x402
description: >-
  Run local zero-dependency Cancun/Pectra EVM & EIP-7702 bytecode disassembly, local MCP tool-poisoning & JSONL Base64 token-bloat scans, keyless OSV.dev + FIRST.org EPSS supply-chain vulnerability gates, SSRF-safe x402 HTTP 402 preflight verification, and 22 live x402 v2 & ES256/EdDSA-signed A2A v1.0 DeFi, BTCfi & Web3 intelligence feeds (ERC-7683 cross-chain intent settler, UniswapX reactor, Permit2 witness & ERC-7821 batch-executor drain auditor, ERC-7579 modular smart account & ERC-7715 session-key module drain auditor, ERC-4626 tokenized vault share-inflation & redemption-haircut auditor, ERC-8183 agentic job-escrow & EIP-1967 proxy upgrade-rug auditor, Liquity V2 BOLD & Resupply reUSD/crvUSD/sUSDS/Gearbox CDP stability-pool & peg-redemption arbitrage, dual-oracle USD crypto prices & Lombard LBTC/cbBTC/SolvBTC/WBTC BTCfi peg arbitrage, ERC-8004 on-chain agent identity & reputation auditor, Balancer/Curve/Uniswap/Aerodrome/Raydium/Meteora DEX CLMM organic swap-fee vs impermanent-loss scanner, SparkLend/Kamino/Fluid/Euler/Morpho/Aave/Venus lending utilization-kink & borrow-supply carry arbitrage, Solana Sanctum/Jito/Marinade LST peg & epoch-unstake arbitrage, GMX V2 Arbitrum/Avalanche perp funding & basis carry, EIP-7702 smart-account delegation gate, RWA US T-Bill & stablecoin carry/peg risk, Ethereum EIP-4844/Celestia/EigenDA Rollup DA quotes, CoW Swap MEV & ERC-4337 Paymaster gas, LayerZero/Across bridge risk, Pendle V2 PT/YT yield, EigenLayer/Symbiotic LRT restaking risk, Polymarket CLOB arbitrage, and RDAP/USPTO brand availability).
---

# AxiVault Web3, EVM & MCP Security + x402 / A2A DeFi Intelligence Skill (`v3.0.0`)

Use this skill in **Cursor (`.cursor/skills/axivault-x402/SKILL.md`)**, **OpenAI Codex**, **Claude Code**, or **Google Antigravity** when the user asks to:

1. **Audit EVM bytecode, EIP-7702 delegations & MCP tool schemas locally (`$0`, zero API keys)**:
   - `audit_evm_bytecode_local`: disassemble `0x` runtime bytecode, detect 23-byte `0xef0100` EIP-7702 EOA delegations, extract EIP-1967 proxy slots & 4-byte selectors, and flag `SELFDESTRUCT`, `DELEGATECALL`, `CALLCODE`, and `ORIGIN` sinks.
   - `audit_mcp_tool_poisoning_local`: scan MCP `tools/list` JSON or `.jsonl` transcripts offline for hidden zero-width/bidi Unicode, `<IMPORTANT>` prompt-injection overrides, `~/.ssh` / `.env` exfiltration paths, and Base64 token bloat.
   - `audit_supply_chain_osv_epss_local`: query OSV.dev + FIRST.org EPSS 30-day exploitability for `npm`, `PyPI`, `Cargo`, `Go`, and `Maven` packages.
   - `preflight_x402_endpoint_local`: verify any HTTPS x402 endpoint's `PAYMENT-REQUIRED` v1/v2 quote, `payTo` wallet, price, and CAIP-2 chain before authorizing payment.
2. **Evaluate DEX CLMM LP organic fees vs impermanent loss & lending kink risks** (`dex_clmm_lp_il_yield`, `defi_lending_kink_arb`): compare Balancer V2/V3, Curve, Uniswap V3/V4, Aerodrome Slipstream, Raydium CLMM & Meteora DLMM net LP carry after IL, or check SparkLend/Kamino/Morpho/Aave `>=88%` kink / `100%` freeze pools.
3. **Scan Solana LST NAV spreads, GMX V2 perp funding & EIP-7702 live RPC delegations** (`solana_lst_peg_arb`, `gmx_perp_funding_gm_yield`, `eip7702_delegation_audit`).
4. **Audit ERC-7683 cross-chain intent settlers, ERC-7579 smart-account modules, ERC-4626 tokenized vaults, ERC-8183 agentic job escrows, CDP stability pools, RWA US T-Bills, Rollup DA costs, MEV quotes & DeFi yields** (`erc7683_crosschain_intent_audit`, `erc7579_smart_account_module_audit`, `erc4626_vault_inflation_audit`, `erc8183_escrow_counterparty_audit`, `cdp_stability_pool_yield`, `btcfi_crypto_price_peg`, `erc8004_agent_trust_audit`, `rwa_stablecoin_yield_peg`, `rollup_da_blob_cost`, `mev_intent_quote`, `crosschain_bridge_risk`, `pendle_pt_yield`, `restaking_lrt_risk`, `polymarket_yield`, `brand_check`).

## Workflow

1. **Run local auditors or free live previews first (`$0`)**: Run `uvx --from git+https://github.com/95xp4qk8y5-code/axivault-mcp-toolkit axivault-mcp-toolkit` (`stdio`) or call `preview_x402_sample` on `https://x402.0xyyf.com/mcp` (`GET https://x402.0xyyf.com/v1/<slug>/sample`).
2. **Full custom queries (`$0.05 Base USDC` flat via x402 v2)**: Send `POST https://x402.0xyyf.com/v1/<slug>` with an EIP-3009 Base USDC `PAYMENT-SIGNATURE` header (input validation and engine execution run before settlement, so HTTP `400`/`5xx` never charges the caller).
