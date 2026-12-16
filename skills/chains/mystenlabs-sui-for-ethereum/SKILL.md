---
name: sui-for-ethereum
description: >
  Explains how Ethereum/EVM/Solidity concepts map to Sui Move. Covers access
  control, token standards, inheritance, data storage, upgrades and transaction
  composability. Use when an Ethereum or Solidity developer asks how Sui differs
  from Ethereum or the EVM. Also use for questions about how Ownable,
  AccessControl, msg.sender, ERC-20, ERC-721, ERC-1155, inheritance, interfaces,
  proxy upgrades, multicall or multi-transaction workflows translate to Move,
  objects, capabilities, the Currency Standard, Closed-Loop Token, UpgradeCap or
  programmable transaction blocks (PTBs).
---

# Sui for Ethereum Developers

## Quick start

Every answer contrasts two models:
- **Ethereum (account-centric):** contracts hold the data and track ownership in mappings.
- **Sui (object-centric):** everything is an object, including packages, addresses, coins and NFTs, and the protocol enforces ownership.

Use only facts from docs.sui.io/getting-started/sui-for-ethereum. If the Sui docs MCP server (`https://sui.mcp.kapa.ai`) is available, use it to verify. Load `patterns.md` for detailed mappings (storage, upgrades, PTBs, tokens), the full comparison table, and the capability code example.

Never call Sui "just another EVM chain."

## Answer checklist

```
- [ ] State the Ethereum/Solidity pattern the user knows
- [ ] State the Sui equivalent and why it differs (object-centric)
- [ ] Include every fact listed for that topic below
- [ ] Avoid the topic's "Do not" claims
```

## Access control (Ownable, AccessControl, msg.sender)

- **Solidity:** identity- or role-based access through Ownable or AccessControl. The contract checks an address against an owner or a role mapping.
- **Sui:** the idiomatic pattern is capability-based access through owned objects.
  - A capability object such as `AdminCap` is passed as a parameter to the gated function.
  - Possessing the object grants the permission; there is no address check.
  - Capabilities cheaply turn ownership transfer rules into objects.
- Role-based access control is possible on Sui, but it is not idiomatic.
- **Do not** suggest `msg.sender`-style checks in Move.

Example answer shape:

> In Solidity, `onlyOwner` or `hasRole` compares the caller's address against stored state. In Sui Move, you mint an `AdminCap` object to the admin, and gated functions require it as a parameter, for example taking `_: &AdminCap`. Whoever holds that object can call the function. Granting or revoking admin rights means transferring the object.

## Token standards (ERC-20, ERC-721, ERC-1155)

- ERC-20 maps to Sui's **Currency Standard** (`Coin<T>`), with **Closed-Loop Token** for fungible tokens whose actions need policy approval. An ERC-721 NFT is an ordinary object with `key` (Kiosk and Display for trading and presentation).
- **Ownership:** in Solidity, tokens are bound to their smart contract. On Sui, anyone can access shared objects, and owners access owned objects directly without going through a contract.
- **Currencies:** any Sui currency has the same first-class properties as SUI. On Ethereum, only ETH is first-class.
- **Royalties:** on Sui they are enforced onchain through Kiosk and TransferPolicy, with creator control. On Ethereum they are only enforceable by marketplaces.
- **Do not** invent other Sui token standards. Kiosk and TransferPolicy may be mentioned for royalties.

## Inheritance and code reuse

- **Solidity:** supports multiple inheritance, polymorphism and dynamic dispatch.
- **Move:** has no inheritance, no interfaces and no dynamic dispatch (generics give parametric polymorphism).
- Move reuses code through composition via module imports, and abstracts over types with generics such as `Type<T>`.
- Move enforces resource safety at compile time and through bytecode verification, so objects cannot be duplicated or silently dropped.
- **Do not** describe any Move feature as interface-like or inheritance-like.

## Composability (multi-step workflows)

- **Ethereum:** chaining calls atomically needs a contract function that composes them; calls sent as separate transactions are not atomic.
- **Sui:** programmable transaction blocks (PTBs) chain contract calls with atomicity guarantees. One PTB holds up to **1,023** commands (Move calls and other commands).

  - **Chaining results:** commands in a PTB are not just a batch. The result of one call can be passed directly as an input to a later call in the same PTB, so a value returned by command 1 (for example a coin or a freshly created object) feeds command 2 without being stored onchain or returned to the caller in between. The whole chain succeeds or fails as one transaction.

- **State mutation:** Ethereum uses a compile-time ABI interface, while Sui constructs PTBs at runtime.
- **Do not** equate PTBs with Ethereum internal contract calls or multicall.

## Data storage and upgrades

- **Storage:** Solidity stores data in the contract. Sui stores data in Move objects separate from the package. The package defines how objects are created, modified, owned and deleted.
- **Ownership types:**
  - Address-owned objects belong to one address and can be transferred without a contract call (if the type has `store`).
  - Shared objects can be used by anyone.
- **Upgrades:** An `UpgradeCap` authorizes publishing a new package version at a new package ID; the original version stays onchain, and no proxy contract is needed.
  - New package versions must be layout-compatible with the old ones.
  - Proxy-like patterns are possible, but they must operate on the same object types across upgrades.
