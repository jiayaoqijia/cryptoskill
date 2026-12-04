# Sui Rust SDK

Source: https://github.com/MystenLabs/sui-rust-sdk · https://docs.rs/sui-transaction-builder · https://mystenlabs.github.io/sui-rust-sdk/sui_transaction_builder/

## Which Rust SDK

There are two. They serve different projects:

- **Recommended: `sui-rust-sdk` family of crates** (this page). Modular, published on `crates.io` as independent crates. Pay only for what you use, wasm-compatible where possible.
- **Legacy: the `sui-sdk` crate in the `MystenLabs/sui` monorepo.** Its JSON-RPC client (`SuiClientBuilder`) was removed; it is now the wallet and client-configuration layer the Sui CLI uses (`WalletContext`, `SuiClientConfig`). Not a general-purpose SDK. Docs: https://docs.sui.io/references/rust-sdk.

New code → use the modular crates. Code that used the legacy `SuiClientBuilder` JSON-RPC client must migrate: that client was removed and JSON-RPC is disabled on Mainnet.

## Crates

From https://github.com/MystenLabs/sui-rust-sdk:

| Crate | Purpose |
|---|---|
| `sui-sdk-types` | Core types: `Address`, `Transaction`, `ObjectId`, `Digest`, `Identifier`, etc. Required by all other crates. |
| `sui-crypto` | Keypair types, signing, signature verification. Ed25519, Secp256k1, Secp256r1. |
| `sui-transaction-builder` | `TransactionBuilder` — the PTB builder. Mirrors the TS SDK's `Transaction` class. |
| `sui-rpc` | gRPC client for interacting with a fullnode. |
| `sui-graphql` | GraphQL client. |
| `sui-graphql-macros` | Macros supporting `sui-graphql`. |
| `proto-build` | Internal build helpers for protobuf compilation. |

Design goals (from the repo README):
- **Modular** — only pay for what you use.
- **Light** — minimal dependency footprint.
- **wasm-friendly** where possible.

## Minimum viable `Cargo.toml`

For a CLI that builds, signs, and submits a PTB via gRPC:

```toml
[dependencies]
sui-sdk-types = "..."
sui-transaction-builder = "..."
sui-crypto = "..."
sui-rpc = "..."
```

Pin versions from `crates.io` — the crates version independently. Check [docs.rs](https://docs.rs/sui-transaction-builder) for the latest.

## `TransactionBuilder` — core PTB API

The canonical minimal example, from the `sui-transaction-builder` crate docs:

```rust
use sui_sdk_types::Address;
use sui_sdk_types::Digest;
use sui_transaction_builder::ObjectInput;
use sui_transaction_builder::TransactionBuilder;

let mut tx = TransactionBuilder::new();

// Split 1 SUI from the gas coin
let amount = tx.pure(&1_000_000_000u64);
let gas = tx.gas();
let coins = tx.split_coins(gas, vec![amount]);

// Transfer to recipient
let recipient = tx.pure(&Address::ZERO);
tx.transfer_objects(coins, recipient);

// Metadata
tx.set_sender(Address::ZERO);
tx.set_gas_budget(500_000_000);
tx.set_gas_price(1000);
tx.add_gas_objects([ObjectInput::owned(Address::ZERO, 1, Digest::ZERO)]);

let transaction = tx.try_build().expect("build should succeed");
```

### Method mapping (TypeScript ↔ Rust)

| TypeScript | Rust |
|---|---|
| `new Transaction()` | `TransactionBuilder::new()` |
| `tx.pure.u64(n)` / `tx.pure('u64', n)` | `tx.pure(&n)` (generic over `BCS`-serializable) |
| `tx.object('0x...')` | `tx.object(ObjectInput::owned(...))` / `ObjectInput::shared(...)` / `ObjectInput::receiving(...)` |
| `tx.gas` | `tx.gas()` |
| `tx.splitCoins(coin, amounts)` | `tx.split_coins(coin, vec![amounts])` |
| `tx.mergeCoins(dest, srcs)` | `tx.merge_coins(dest, srcs)` |
| `tx.transferObjects(objs, addr)` | `tx.transfer_objects(objs, addr)` |
| `tx.moveCall({ target, arguments, typeArguments })` | `tx.move_call(Function::new(pkg, module, name).with_type_args(type_args), args)` |
| `tx.makeMoveVec({ type, elements })` | `tx.make_move_vec(Some(type), elements)` |
| `tx.publish({ modules, dependencies })` | `tx.publish(modules, dependencies)` |
| `tx.upgrade({ modules, dependencies, package: packageId, ticket })` | `tx.upgrade(modules, deps, pkg_id, ticket)` |
| `tx.setSender(addr)` | `tx.set_sender(addr)` |
| `tx.setGasBudget(n)` | `tx.set_gas_budget(n)` |
| `tx.setGasPrice(n)` | `tx.set_gas_price(n)` |
| `tx.setGasPayment([refs])` | `tx.add_gas_objects(refs)` |

### Build methods

- `tx.try_build()` — offline build; fails if intents or missing metadata remain.
- `tx.build(client).await` — async build that resolves intents and auto-fills gas via an RPC client. Requires the `intents` feature flag (**enabled by default**).

## Intents (`intents` feature)

Analogous to the TS SDK's `coinWithBalance`:

```rust
use sui_transaction_builder::intent::{Coin, Balance};
```

Two high-level intents:
- `Coin` — produces a coin with a specified balance, handling selection/merge/split automatically.
- `Balance` — abstract balance manipulation.

Resolved by `tx.build(client).await`.

Disable via `default-features = false` if you don't want the runtime / client dependency:

```toml
sui-transaction-builder = { version = "...", default-features = false }
```

## Signing (`sui-crypto`)

```rust
use sui_crypto::ed25519::Ed25519PrivateKey;
use sui_crypto::SuiSigner;

let private_key = Ed25519PrivateKey::generate(&mut rng);
let address = private_key.public_key().derive_address();
let signature = private_key.sign_transaction(&transaction)?;
```

(For mixed key types, `sui_crypto::simple::SimpleKeypair` wraps them. Consult `docs.rs/sui-crypto` for the current surface.)

## Execution (`sui-rpc`)

The `sui-rpc` crate is the gRPC client. Pattern:

```rust
use sui_rpc::Client;
use sui_rpc::proto::sui::rpc::v2::ExecuteTransactionRequest;

let mut client = Client::new(Client::MAINNET_FULLNODE)?;
let response = client
    .execute_transaction_and_wait_for_checkpoint(
        ExecuteTransactionRequest::new(transaction.into())
            .with_signatures(vec![signature.into()]),
        std::time::Duration::from_secs(10),
    )
    .await?;
```

Service clients on `Client`:
- `execution_client()` — execute and simulate transactions
- `ledger_client()` — object, transaction and checkpoint reads
- `state_client()` — owned objects, balances, dynamic fields
- `package_client()` — package / function introspection

## Querying with GraphQL

Use `sui-graphql` when gRPC doesn't cover a relational query (e.g., "all NFTs of type X owned by address Y with field Z > N"):

```rust
use sui_graphql::client::Client;

let gql = Client::new("https://graphql.mainnet.sui.io/graphql")?;
```

Typed queries are built with `sui-graphql-macros`.

## Legacy `sui-sdk` crate

Lives in `MystenLabs/sui/crates/sui-sdk`. Its JSON-RPC client (`SuiClientBuilder`, `read_api()`, ...) was removed together with the full node JSON-RPC service. What remains is the wallet and configuration layer shared by the Sui CLI: `WalletContext` (signs and executes over gRPC) and `SuiClientConfig` (`client.yaml`). It re-exports `sui-rpc` and `sui-sdk-types`.

For a general-purpose Rust SDK, use the `sui-rust-sdk` crates above.

Legacy docs: https://docs.sui.io/references/rust-sdk

## Common mistakes

- **Using both `sui-sdk` (legacy) and `sui-rust-sdk` crates in the same project.** Type conflicts. Pick one.
- **Skipping `set_sender` / `set_gas_budget` / `set_gas_price` on offline builds.** `try_build` will fail. For online builds with the `intents` feature, `build(client).await` auto-fills gas.
- **Using `tx.pure(&value)` for an object argument.** Object inputs go through `tx.object(ObjectInput::...)`. Pure is only for BCS-encodable value types.
- **Assuming the Rust SDK tracks the TS SDK's API shape exactly.** Method names are similar (`split_coins` vs `splitCoins`) but the argument types and async-ness differ. Check `docs.rs` for the exact signature.
- **Forgetting `.await` on `tx.build(client)`.** Offline `try_build()` is sync and returns `Result<Transaction>`; `build(client)` is async.
