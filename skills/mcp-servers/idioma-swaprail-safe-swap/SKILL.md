---
name: swaprail-safe-swap
description: Quote and build TxGuard-verified non-custodial EVM token swaps across 10 chains (Base, Arbitrum, Ethereum, Optimism, Polygon, BSC, Avalanche, Linea, Scroll, zkSync) using SwapRail's free quote/build or x402 / Credit Pass safe-build endpoints.
---

# SwapRail Safe Swap

Use SwapRail to quote and build ready-to-sign, non-custodial EVM token swaps with live TxGuard pre-sign safety.

## Endpoints
- Free quote: `GET/POST https://swaprail.txguard.app/v1/quote`
- Paid pro quote ($0.002 USDC or 2 credits): `POST https://swaprail.txguard.app/v1/pro-quote`
- Paid safe build ($0.005 USDC or 5 credits): `POST https://swaprail.txguard.app/v1/safe-build` (omits `unsignedTx` if TxGuard returns `BLOCK`)
- Prepaid Credit Pass ($1.00 USDC = 600 credits, 90-day TTL): `POST https://swaprail.txguard.app/v1/credit-pass`

## Quick Run
```bash
# Free quote (no API key needed)
node scripts/safe-swap.mjs quote --chain base --tokenIn native --tokenOut 0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913 --amountIn 10000000000000000

# Safe build with Credit Pass (X-SwapRail-Key)
SWAPRAIL_API_KEY=srk_... node scripts/safe-swap.mjs safe-build --chain base --tokenIn native --tokenOut 0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913 --amountIn 10000000000000000 --sender 0xYourWallet
```
