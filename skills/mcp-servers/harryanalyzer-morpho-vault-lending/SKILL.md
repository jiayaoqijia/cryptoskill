---
name: morpho-vault-lending
description: Discover verified Morpho V1/V1.1/V2 lending vaults ($0.01), read on-chain wallet share positions and immediately withdrawable liquidity ($0.01), and build unsigned ERC-4626 deposit or withdraw transactions with latest-block simulation ($0.02) across 7 EVM chains via Analyzer Finance. Zero custody, 0% share of yield. Paid per call via x402 v2 (9 mainnet chains) or X-Credit-Token.
license: MIT
---

# Morpho Vault Discovery & Unsigned ERC-4626 Lending Builders

Use this skill when an agent wants to compare Morpho lending vaults, inspect a wallet's withdrawable vault liquidity, or prepare unsigned `approve`, `deposit`, `withdraw`, or `redeem` transactions across 7 EVM chains (`ethereum`, `base`, `arbitrum`, `polygon`, `optimism`, `robinhood`, `arc`). Analyzer Finance holds no keys, takes **0% share of yield**, and never broadcasts transactions.

## Endpoints & MCP Tools

| Task | MCP Tool | HTTP Route | Price |
|---|---|---|---|
| List Morpho vaults by chain & asset (TVL, 7d/30d net APY, fees) | `buy_lend_vaults` | `GET /api/v1/agent-sales/x402/lend-vaults` | `$0.01` |
| Read wallet shares, value & immediately withdrawable liquidity | `buy_lend_position` | `GET /api/v1/agent-sales/x402/lend-position` | `$0.01` |
| Build unsigned `approve` + ERC-4626 `deposit` transactions | `buy_lend_deposit` | `GET /api/v1/agent-sales/x402/lend-deposit` | `$0.02` |
| Build unsigned ERC-4626 `withdraw` / `redeem` with simulation | `buy_lend_withdraw` | `GET /api/v1/agent-sales/x402/lend-withdraw` | `$0.02` |
| Free catalog & input validation | `list_offers`, `validate_input` | `GET /api/v1/agent-sales/catalog` | Free |

## Workflow

1. **Find verified vaults (`$0.01`):**
   ```text
   GET https://analyzer.finance/api/v1/agent-sales/x402/lend-vaults?chain=base&asset=USDC&sort=apy&limit=5
   ```
   Check `total_assets.usd`, 7d/30d historical net rates, and curator performance fees. Past rates are not promises.
2. **Check a wallet's position & withdrawable liquidity (`$0.01`):**
   ```text
   GET https://analyzer.finance/api/v1/agent-sales/x402/lend-position?chain=base&vault=0x...&wallet=0x...
   ```
   Pass the share-owner address as `wallet` and the Morpho vault contract as `vault`. Compare `position.value.tokens` with `withdrawable_now.tokens` in underlying asset units (a `null` withdrawable amount means unknown, not zero).
3. **Build unsigned deposit or withdraw transactions (`$0.02` each):**
   - Deposit (use atomic underlying asset units, e.g. `5000000` for 5 USDC at 6 decimals):
     ```text
     GET https://analyzer.finance/api/v1/agent-sales/x402/lend-deposit?chain=base&vault=0x...&wallet=0x...&amount=5000000
     ```
   - Withdraw (`amount=max` redeems all shares; partial exits use underlying atomic asset units):
     ```text
     GET https://analyzer.finance/api/v1/agent-sales/x402/lend-withdraw?chain=base&vault=0x...&wallet=0x...&amount=max
     ```
4. **Review warnings & simulation before signing locally:**
   - Check `warning_level`, `warnings`, `transactions[]`, and (on withdraw) `simulation.passed`. If `simulation.passed` is `false` or `null`, do not assume the exit will succeed.
   - The user's own wallet signs and broadcasts; funds move directly between the user's wallet and the Morpho vault.

## Solana: Kamino Earn Vaults (`chain=solana`)

The same four tools and routes work on Solana with `chain=solana`, a Kamino Earn vault address and a Solana wallet (Base58, case-sensitive):

```text
GET https://analyzer.finance/api/v1/agent-sales/x402/lend-vaults?chain=solana&asset=USDC&sort=apy&limit=5
GET https://analyzer.finance/api/v1/agent-sales/x402/lend-deposit?chain=solana&vault=<vault>&wallet=<wallet>&amount=5000000
GET https://analyzer.finance/api/v1/agent-sales/x402/lend-position?chain=solana&vault=<vault>&wallet=<wallet>
GET https://analyzer.finance/api/v1/agent-sales/x402/lend-withdraw?chain=solana&vault=<vault>&wallet=<wallet>&amount=max
```

- `amount` stays in atomic units of the vault token (`5000000` = 5 USDC, `1000000000` = 1 SOL). A SOL vault takes SOL from the wallet: the transaction wraps it.
- The deposit and the withdraw answer hold **one unsigned versioned transaction in base64** at `transactions[0].transaction`. The transaction service of Kamino builds it. Analyzer delivers it only after it checked every instruction: one signer (the wallet), the vault and the amount of the request, the token accounts of the wallet itself, and no other transfer. `transactions[0].instructions` lists the decoded steps.
- The transaction holds a recent blockhash: sign and send it within about one minute, or ask again. No approval step exists on Solana. The wallet pays the network fee in SOL.
- Rates, sizes, share price and the position come from the Kamino API. `withdrawable_now` is `null` on Solana; `simulation.passed` of the withdraw says if it works now.
- Anyone can create a Kamino vault. Check `total_assets.usd`, the fees and the warnings before a deposit.

## Wallet & Safety Rules

- Connect via MCP (`https://analyzer.finance/api/v1/agent-sales/mcp` or `npx -y analyzer-agent-mcp`), `X-Credit-Token`, or `x402 v2` across 9 mainnet chains.
- Always state the exact `$0.01`–`$0.02` call cost before paying unless within an approved budget.
- Keep private keys and `ANALYZER_CREDIT_TOKEN` in environment variables only; vaults carry smart-contract and liquidity risk.

## Links

- Agent API & Docs: https://analyzer.finance/agents/docs/
- Free Catalog: https://analyzer.finance/api/v1/agent-sales/catalog
- Platform for Human Traders: https://analyzer.finance
