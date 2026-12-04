# Events and Coins

## Events

Events let Move code emit data that offchain systems can subscribe to. Events are not objects and are not part of onchain object state. They are recorded with the transaction that emitted them (the effects carry only their digest) and are read through gRPC, GraphQL, the TypeScript SDK (`listEvents`, `streamEvents`) or an indexer.

```move
use sui::event;

public struct ItemCreated has copy, drop {
    item_id: ID,
    creator: address,
}

public fun create_item(ctx: &mut TxContext) {
    let item = Item { id: object::new(ctx) };
    event::emit(ItemCreated {
        item_id: object::id(&item),
        creator: ctx.sender(),
    });
    transfer::transfer(item, ctx.sender());
}
```

Event structs must have `copy` and `drop` abilities.

> **IMPORTANT:** The function is `event::emit(...)`. There is NO `emit_event` function anywhere in the Sui framework. Never write `emit_event(...)`, `event::emit_event(...)`, or any variant — the only correct call is `event::emit(MyEventStruct { ... })`.

Subscribe to events offchain with gRPC (`SubscribeEvents` for live streaming), or page through them with gRPC `ListEvents` or the GraphQL API (the public GraphQL endpoints also serve event subscriptions, from their staging schema; production status unconfirmed), filtering by event type. JSON-RPC is disabled on Mainnet.

## Coin operations

The `sui::coin` module provides the standard fungible token implementation. Key operations:

- `coin_registry::new_currency_with_otw(otw, decimals, symbol, name, description, icon_url, ctx)`: Creates a new currency using a One-Time Witness (metadata arguments are `String`). Returns a `CurrencyInitializer<T>` and the `TreasuryCap<T>` (for minting/burning). Call `finalize(initializer, ctx)` to get the `MetadataCap<T>`; after publishing, `coin_registry::finalize_registration` makes the `Currency<T>` a shared object whose address is derived from the registry (`0xc`). `coin::create_currency` is deprecated. **Warning:** Never freeze or share the `TreasuryCap` — doing so might allow malicious actors to call functions as the currency owner. Always transfer it to a controlled address, or give it up for a fixed or burn-only supply: in `init`, `initializer.make_supply_fixed(cap)` / `initializer.make_supply_burn_only(cap)` (mint first; a zero supply aborts); after publishing, `coin_registry::make_supply_fixed(&mut currency, cap)` / `make_supply_burn_only`.
- `coin::mint(treasury_cap, amount, ctx)`: Mint new coins.
- `coin::burn(treasury_cap, coin)`: Burn coins.
- `coin::split(coin, amount, ctx)`: Split a coin, returning a new coin with the specified amount.
- `coin::join(coin1, coin2)`: Merge two coins of the same type into one (called `merge` at the PTB level).
- `coin::value(coin)`: Read the balance of a coin.

The native gas token SUI is itself a `Coin` type — specifically `Coin<SUI>`, where `SUI` is the type defined at `0x2::sui::SUI`. It follows all the same `coin::` operations listed above (split, join, etc.). Coins are objects with `key` and `store`, so they can be freely transferred and stored.
