---
name: swaprail-encode-call
description: Deterministically encode EVM ABI calldata in <50ms for DeFi operations (erc20_approve, erc20_revoke, erc20_transfer, weth_wrap, weth_unwrap, permit2_approve, erc721_setApprovalForAll, or custom Solidity signature + args) via SwapRail /v1/encode-call ($0.001 USDC or 1 credit).
---

# SwapRail EVM Calldata Encoder

Encode ready-to-sign EVM transaction calldata deterministically in <50ms with built-in safety hints.

## Endpoint
- `POST https://swaprail.txguard.app/v1/encode-call` ($0.001 USDC on Base or 1 Credit Pass credit)

## Quick Run
```bash
SWAPRAIL_API_KEY=srk_... node scripts/encode-call.mjs --chain base --op erc20_revoke --token 0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913 --spender 0x6131B5fae19EA4f9D964eAc0408E4408b66337b5
```
