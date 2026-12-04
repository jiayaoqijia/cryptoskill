---
name: sui-move
description: >
  Writes, reviews, and debugs Sui Move smart contracts. Use when writing,
  reviewing, or debugging any Sui Move code, or when the user asks about struct
  abilities (key, store, copy, drop), UID, TxContext, ctx.epoch(), epoch
  timestamps or the Clock object, init functions, One-Time Witness (OTW),
  publishing or upgrading a package and the UpgradeCap, destroying objects
  without drop, emitting or subscribing to events, or creating a fungible token
  / currency and coin operations (mint, burn, split, join/merge). For object
  ownership use `object-model`, for PTBs use `ptbs`, for frontends use
  `frontend-apps`, and for Move.toml/project setup use `sui-move-project`.
---

# Sui Move

## Quick start

```move
module example::item;

use sui::event;

public struct Item has key, store { id: UID, value: u64 }
public struct ItemCreated has copy, drop { id: ID }

fun init(_ctx: &mut TxContext) { /* runs once at publish: create caps/registries */ }

public fun create(value: u64, ctx: &mut TxContext): Item {
    let item = Item { id: object::new(ctx), value };
    event::emit(ItemCreated { id: object::id(&item) });
    item
}

public fun destroy(item: Item) {
    let Item { id, value: _ } = item;
    id.delete();
}
```

Rules that always apply:
- Create UIDs with `object::new(ctx)`, or with `derived_object::claim(&mut parent_uid, key)` when the object's ID should be derived from a parent and a key.
- Use `public_transfer` for `store` objects when the call comes from outside the defining module.
- Cast integers with `as` (`(x as u8)`); a down-cast that does not fit aborts. For a non-aborting down-cast use `std::u64::try_as_u8` and similar, which return `Option`. Move has no `from`/`into`/`try_from`/`try_into`.

## Task: explain abilities

All four abilities are enforced at compile time.
- `key`: makes the struct a Sui object. Its first field must be `id: UID`.
- `store`: lets the struct be stored inside other objects. On a `key` struct it also enables `public_transfer` from any module.
- `copy`: lets the value be duplicated.
- `drop`: lets the value be silently discarded with no explicit destruction.

Answer "when to use each" with a table like this:

| Combination | Use for |
|---|---|
| `key, store` | Freely composable or tradable objects. This is the default. |
| `key` only | Objects whose transfer is restricted to the defining module (soulbound, controlled movement) |
| `store` | Data kept only inside other objects |
| `copy, drop` | Plain values and event structs |
| none | Hot potatoes that must be consumed explicitly |

## Task: destroy an object without `drop`

Objects without `drop` cannot be discarded silently, and Move's resource safety enforces this at compile time. Unpack (destructure) the struct to extract all fields, then delete the UID with `id.delete()` or `object::delete(id)`. This is the `destroy` function in the quick start. A shared object can also be destroyed if the function takes it by value and deletes it. Forgetting to delete the UID is a compile error.

## Task: init and One-Time Witness

- `init` runs exactly once, when its module is published (with the package, or with the upgrade that adds the module), and is never callable again. Typical uses are admin capabilities, registries, and treasury caps.
- OTW: a struct named after the module in ALL CAPS, with only `drop` and no fields. The runtime creates the instance and passes it to `init`.
- `coin_registry::new_currency_with_otw` takes the OTW to prove module authority, so the currency can only be created once. `coin::create_currency` is deprecated.

## Task: epoch and time

- The runtime passes `TxContext` to any function that declares a `&TxContext` or `&mut TxContext` parameter; callers never pass it. It may be any parameter; only `init` must take it last.
- `ctx.epoch()` returns the current epoch number.
- `ctx.epoch_timestamp_ms()` returns the epoch start timestamp in milliseconds, not the current time.
- The Clock object at `0x6` gives a more precise current network timestamp. Pass it as an additional object parameter (`&Clock`).

## Task: publish and upgrade a package

Checklist:
- [ ] Publish. The publisher receives the `UpgradeCap` as an address-owned object.
- [ ] Optionally restrict the policy in the same PTB as the publish command: compatible (the default), additive, or dependency-only.
- [ ] Remember that restrictions can only be tightened and cannot be widened once applied.
- [ ] Upgrade with the UpgradeCap. The original package version is always preserved onchain, and the upgrade creates a new version.
- [ ] For governance, transfer the UpgradeCap to a multisig. To make the package permanently immutable, destroy the cap.

## Task: events

- Emit events with `sui::event::emit(...)`. Event structs must have `copy` and `drop`.
- Events are not stored onchain as objects. They exist in transaction effects.
- To subscribe offchain, use the TypeScript SDK or the GraphQL API, filtering by event type such as `<package>::item::ItemCreated`.

## Task: create a fungible token

Checklist:
- [ ] Define the OTW struct for the module.
- [ ] In `init`, call `coin_registry::new_currency_with_otw` (preferred) or the deprecated `coin::create_currency` with the OTW, decimals, symbol, name, description, and icon URL.
  - `new_currency_with_otw` returns `(CurrencyInitializer<T>, TreasuryCap<T>)`; then call `initializer.finalize(ctx)`.
- [ ] Keep the returned `TreasuryCap` (for minting and burning). Handle the returned `CoinMetadata` (legacy) or `MetadataCap` from `finalize` (registry).
- [ ] Mint with `coin::mint` using the TreasuryCap. Burn with `coin::burn`.
- [ ] Split a coin in two with `coin::split`. Merge two coins of the same type with `coin::join`.

SUI itself is a coin: `Coin<SUI>` (`0x2::sui::SUI`).

## Reference and related skills

- `move.md`: `internal::Permit<T>`, `type_name` deprecations, Clock, `transfer::receive`, `#[error]` constants, field privacy, macro gotchas, `&` vs `&mut` on shared objects, admin rotation, deny lists and regulated coins, and a security review checklist.
- `events-coins.md`: event and coin API details.
- When available, verify details with the Sui docs MCP server (`https://sui.mcp.kapa.ai`).
- Writing or reviewing a complete contract: also load `naming-conventions`, `modern-move-syntax`, `composable-move-functions`.
- Separate skills: `object-model`, `ptbs`, `frontend-apps`, `sui-move-project`, `modern-move-syntax`, `composable-move-functions`, `move-unit-testing`, `naming-conventions`.
