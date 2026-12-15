---
name: sui-networks-gas
description: >
  Explains Sui network environments (Mainnet, Testnet, Devnet, Localnet) and
  Sui gas economics: the gas cost formula (computation cost + storage cost -
  storage rebate), storage rebates, gas budgets (--gas-budget), gas prices,
  and epochs (length, what happens at the epoch boundary, ctx.epoch()). Use
  when the user asks how Sui gas is calculated, what a storage rebate is, how
  to set a gas budget, what a Sui epoch is or how long it lasts, or how Sui
  networks differ. Covers concepts, not CLI setup; see sui-client and
  sui-install for those.
---

# Sui Networks and Gas

If available, use the Sui docs MCP server (`https://sui.mcp.kapa.ai`) to verify details. Facts come only from docs.sui.io. For CLI setup, faucets, and explorers, see `sui-client`. For installation, see `sui-install`.

## Networks
- **Mainnet:** production; SUI has real value.
- **Testnet:** mirrors Mainnet; free SUI from faucets; staging.
- **Devnet:** free SUI; early experimentation.
- **Localnet:** runs locally; offline development and tests.

## Gas cost

**gas cost = computation cost + storage cost - storage rebate**

- **Computation cost:** proportional to the computational effort of executing the transaction.
- **Storage cost:** paid for the bytes that new or expanded objects occupy onchain.
- **Storage rebate:** returned when a transaction deletes objects or reduces their size. It refunds the freed storage and so encourages cleaning up unused state.

  > **Key point:** deleting or shrinking objects refunds 99.99% of the storage fee originally paid for the freed bytes (the other 0.01% goes to the storage fund). A transaction that frees more storage than it uses can have negative net gas cost, which refunds SUI to the gas payer.

`--gas-budget` is the maximum the user is willing to pay. If execution exceeds it, the transaction fails and part of the budget is still charged. Gas prices can vary per epoch; query the current gas price via RPC.

Do not quote current gas prices or the cost of a specific transaction; query the reference gas price. Documented protocol constants (1 SUI = 10^9 MIST, min/max budget) are fine.

## Epochs

An epoch is a period during which the validator set and the gas price stay constant. On Mainnet an epoch is approximately 24 hours. At the epoch boundary the network:
1. processes staking rewards,
2. rotates validators,
3. updates the gas price.

In Move, `ctx.epoch()` returns the current epoch number and `ctx.epoch_timestamp_ms()` returns the epoch start time. These are Sui epochs, not Walrus storage epochs or epochs on other chains.

## Rules and common mistakes
- `--gas-budget` (in MIST) caps what you pay; if you omit it, the CLI dry-runs the transaction to estimate a budget.
- Change networks with `sui client switch --env <ENV>`, not by editing `client.yaml`. Check with `sui client active-env` before publishing so you don't hit Mainnet by mistake.
- Out of gas on Testnet/Devnet: get free tokens from the faucet (see `sui-client`).
