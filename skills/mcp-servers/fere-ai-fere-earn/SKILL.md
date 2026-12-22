---
name: fere-earn
description: Use when the user wants to earn yield on idle USDC, check the current APY, deposit into or withdraw from Fere Earn, or see their Earn positions and yield.
---

# Fere Earn

Fere Earn puts USDC in a yield vault on Base. Deposits and withdrawals follow `fere-trade-safely`.

## Tools

| Tool | Use |
|---|---|
| `fere_earn_info` | Current APY and vault details. Read it fresh, never quote a remembered rate. |
| `fere_earn_positions` | `positions` (`id`, `status`, `amount_deposited_usdc`, `current_value_usdc`, `unrealized_yield_usdc`, `current_apy`) and `history` |
| `fere_earn_enable` | The **first** position, with `amount_usdc` |
| `fere_earn_deposit` | Add to an existing position, with `amount_usdc` |
| `fere_earn_withdraw` | `position_id` (from `fere_earn_positions`) and `amount_usdc` |

`amount_usdc` is a plain number of USDC, such as `150`, not smallest units.

## Rules

- `*_percent` and APY fields are fractions: `0.0624` is 6.24%. Multiply by 100 before showing them.
- The minimum is $100 to deposit and $100 to withdraw. A wallet with under $100 of USDC can't use Earn, and a $100 position can only be withdrawn whole.
- Deposits come from USDC on Base or Arbitrum in the user's Fere wallet. Check `fere_holdings` first.
- Withdrawals land in the user's Fere wallet, not an outside address.
- `unrealized_yield_usdc` is an estimate. For "how much have I made", compare `current_value_usdc` with `amount_deposited_usdc`, and say the figure moves with the vault.
- A position Fere closed on its own shows a `reconciled` history row without a transaction hash. Treat it as something to look into, not a withdrawal the user made.
