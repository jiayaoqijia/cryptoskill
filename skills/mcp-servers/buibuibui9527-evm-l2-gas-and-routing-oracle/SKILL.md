---
name: evm-l2-gas-and-routing-oracle
description: Compare real-time EVM Layer-1 and Layer-2 gas prices (gwei), 21k transfer ETH costs, and block heights across Ethereum, Base, Arbitrum One, and Optimism plus Solana TPS and Bitcoin mempool fees via zero-key Remote MCP.
---

# Multi-Chain EVM L1/L2 Gas & Execution Routing Oracle

Equip autonomous DeFi routing agents, wallet schedulers, and cross-chain ops teams with live parallel gas-price telemetry across **Ethereum Mainnet, Base, Arbitrum One, and Optimism**—sorted cheapest-first with zero RPC API keys.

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
- `evm_l2_gas_oracle`: Live parallel gas (gwei), 21k transfer ETH cost, and block height across Ethereum, Base, Arbitrum One & Optimism.
- `solana_rpc_network_health`: Real-time Solana total & non-vote TPS, slot height & epoch progress.
- `bitcoin_mempool_network`: Live BTC recommended sat/vB fees, difficulty retarget & mined blocks.
- `hyperliquid_funding` & `token_security_audit`: Perp funding APR + 3-tier parallel rug-pull & honeypot screening.

## Live Sandboxes & Direct Shop
- **Live 84-API Hub**: https://b2b-x402-gateway.lushha21.workers.dev/
- **7 Turnkey Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
