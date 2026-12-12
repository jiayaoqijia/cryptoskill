---
name: solana-btc-eth-l1-telemetry-desk
description: Monitor live Layer-1 blockchain telemetry across Solana (real-time TPS & epoch progress), Bitcoin (Mempool.space sat/vB fees, difficulty & blocks), and Ethereum (Blockscout gas gwei & dominance) via zero-key Remote MCP.
---

# Solana + Bitcoin + Ethereum Layer-1 Live Network Telemetry Desk

Give trading bots, RPC operators, DeFi monitoring agents, and crypto researchers a single zero-key Layer-1 infrastructure dashboard spanning **Solana Mainnet TPS/Epoch**, **Bitcoin Mempool Fees/Blocks**, and **Ethereum Gas/Dominance**.

## Zero-Key Remote MCP Setup
```json
{
  "mcpServers": {
    "b2b-x402-gateway": {
      "command": "npx",
      "args": ["-y", "github:buibuibui9527/b2b-x402-mcp-gateway"]
    }
  }
}
```
Or Streamable HTTP endpoint: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`

## Core Tools
- `solana_rpc_network_health`: Real-time Solana total & non-vote TPS, slot height, epoch number, epoch % complete & remaining slots.
- `bitcoin_mempool_network`: Live BTC recommended sat/vB fee tiers, difficulty retarget estimate & mined blocks (+ Blockstream fallback).
- `crypto_global_dominance`: Live Ethereum Mainnet gas gwei + global BTC/ETH/SOL/USDT dominance & altseason regime.
- `solana_token_audit` & `smart_contract_verification`: Instant Solana RugCheck + EVM Sourcify/GoPlus contract audits.

## Live Sandboxes & Direct Shop
- **Live 80-API Hub**: https://b2b-x402-gateway.lushha21.workers.dev/
- **6 Turnkey Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
