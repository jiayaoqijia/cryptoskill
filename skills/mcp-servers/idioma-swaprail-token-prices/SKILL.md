---
name: swaprail-token-prices
description: Fetch live USD + DEX spot prices, 24h change, and liquidity depth for 1 to 20 ERC-20 tokens across 10 EVM chains using SwapRail /v1/token-price ($0.002 / 2 cr) or /v1/token-prices ($0.005 / 5 cr).
---

# SwapRail Token Prices

Retrieve real-time DEX spot prices (KyberSwap) and USD prices (DeFiLlama) with liquidity depth & 24h change across 10 EVM chains.

## Endpoints
- Single token ($0.002 USDC or 2 credits): `POST https://swaprail.txguard.app/v1/token-price`
- Batch up to 20 tokens ($0.005 USDC or 5 credits): `POST https://swaprail.txguard.app/v1/token-prices`

## Quick Run
```bash
SWAPRAIL_API_KEY=srk_... node scripts/token-prices.mjs --chain base --tokens native,0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913
```
