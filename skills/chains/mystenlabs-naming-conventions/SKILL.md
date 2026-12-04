---
name: naming-conventions
description: Applies Sui Move naming conventions to error constants, regular constants, events, capability structs, getter functions, hot potatoes and dynamic field keys. Use when the user asks to write, scaffold, or review a Move module or Sui smart contract. Examples include an AMM, liquidity pool, swap, LP token, NFT, game or player profile, XP and leveling, inventory, admin, access control, roles or registry. Also use when the user mentions Move structs, events, error codes, capabilities, getters, or dynamic (object) fields.
---

# Move on Sui: Naming Conventions

Apply these names in every module you write. The first two rules are the ones most often broken.

## Quick start

```move
module my_pkg::game;

use std::string::String;

const MAX_LEVEL: u64 = 100;                       // regular const: ALL_CAPS

#[error]
const ENotAuthorized: vector<u8> = b"Caller is not authorized";   // error: E + PascalCase
#[error]
const EMaxLevelReached: vector<u8> = b"Player is already at max level";

public struct AdminCap has key, store { id: UID }                 // capability: Cap suffix

public struct Player has key, store { id: UID, username: String, xp: u64, level: u64 }

public struct InventoryKey(String) has copy, drop, store;         // dynamic field key

public struct XpEarned has copy, drop { player: ID, amount: u64 } // event: past tense
public struct LeveledUp has copy, drop { player: ID, new_level: u64 }

public fun username(p: &Player): String { p.username }            // getter: no get_
public fun xp(p: &Player): u64 { p.xp }
public fun level(p: &Player): u64 { p.level }
public fun xp_mut(p: &mut Player): &mut u64 { &mut p.xp }
```

## Rules

- **Error constants: `E` + PascalCase, never UPPER_SNAKE.** `NOT_AUTHORIZED` → `ENotAuthorized`, `INSUFFICIENT_LIQUIDITY` → `EInsufficientLiquidity`, `ROLE_MISSING` → `ERoleMissing`. Default to `#[error] const EName: vector<u8> = b"message";`. If you don't want messages, use `const EName: u64 = 0;`; the name stays the same.
- **Getters: the field name, never a `get_` prefix.** `get_xp()` → `xp()`, `get_level()` → `level()`, `get_balance()` → `balance()`, `get_role_admin()` → `role_admin()`. A mutable getter appends `_mut`, as in `xp_mut()`.
- **Regular constants: ALL_CAPS.** `feeNumerator` → `FEE_NUMERATOR`, and the same pattern gives `FEE_DENOMINATOR`.
- **Capabilities: `Cap` suffix.** `Admin` → `AdminCap`, `GameAdmin` → `GameAdminCap`, `MintAuthority` → `MintCap`. Objects that are not capabilities stay plain nouns: `Pool`, `RoleRegistry`, `AccessControl`.
- **Events: past tense.** `CreatePool` → `PoolCreated`, `AddLiquidity` → `LiquidityAdded`, `RemoveLiquidity` → `LiquidityRemoved`, `Swap` → `Swapped`, `EarnXp` → `XpEarned`, `LevelUp` → `LeveledUp`, `GrantRole` → `RoleGranted`, `RevokeRole` → `RoleRevoked`.
- **Hot potatoes: no `Potato` in the name.** `FlashLoanPotato` → `FlashLoanReceipt`, `PromisePotato` → `Promise`.
- **Dynamic field keys: a positional struct with a `Key` suffix and `copy, drop, store`.** Write `public struct ItemKey(String) has copy, drop, store;` or `public struct ConfigKey() has copy, drop, store;`. Do not write `struct ItemSlot { name: String }`.

## Rename pass before returning code

- [ ] Every `const E...` is PascalCase.
- [ ] Every other `const` is UPPER_SNAKE.
- [ ] Every authorization struct ends in `Cap`.
- [ ] Every event name is past tense.
- [ ] No public function starts with `get_`, and every mutable accessor ends in `_mut`.
- [ ] No type name contains `Potato`.
- [ ] Every dynamic field key is a positional `...Key` struct with `copy, drop, store`.

Full list: https://move-book.com/guides/code-quality-checklist
