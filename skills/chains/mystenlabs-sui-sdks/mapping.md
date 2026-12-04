# Cross-SDK Mapping

Side-by-side mapping of common Sui operations across the two officially-supported SDKs (TypeScript and Rust) and the most-used community SDK (Python). Use this when porting code or answering "how do I do X in SDK Y".

All examples assume a signer is available.

## Install

| SDK | Install |
|---|---|
| TypeScript (official) | `npm install @mysten/sui` |
| Rust (official, new) | `cargo add sui-sdk-types sui-transaction-builder sui-crypto sui-rpc` |
| Rust (legacy) | Depend on `sui-sdk` from `MystenLabs/sui` monorepo |
| Python (community, pysui) | `pip install pysui` |

## Client initialization

| Op | TypeScript | Rust (new) |
|---|---|---|
| gRPC client | `new SuiGrpcClient({ network, baseUrl })` | `sui_rpc::client::Client::new(url)` |
| JSON-RPC client | None: `SuiJsonRpcClient` throws in `@mysten/sui` 3.x | None: the legacy `sui-sdk` crate's JSON-RPC client was removed |
| GraphQL client | `new SuiGraphQLClient({ network, url })` | `sui_graphql::client::Client::new(url)` |

## Build a PTB

### TypeScript

```ts
import { Transaction } from '@mysten/sui/transactions';
const tx = new Transaction();
```

### Rust

```rust
use sui_transaction_builder::TransactionBuilder;
let mut tx = TransactionBuilder::new();
```

### Python (pysui)

```python
import pysui.sui.sui_common.sui_commands as cmd  # SuiCommand classes used below
txn = await client.transaction()  # AsyncSuiTransaction
```

## Core operations

### Split from gas

| TS | `const [coin] = tx.splitCoins(tx.gas, [1_000_000]);` |
|---|---|
| Rust | `let coin = tx.split_coins(tx.gas(), vec![tx.pure(&1_000_000u64)]);` |
| Python | `coin = await txn.split_coin(coin=txn.gas, amounts=[1_000_000])` |

### Move call

| TS | `tx.moveCall({ target: 'pkg::m::f', arguments: [a, b], typeArguments: ['0x2::sui::SUI'] });` |
|---|---|
| Rust | `tx.move_call(Function::new(pkg, "m".parse()?, "f".parse()?).with_type_args(vec![type_arg]), vec![a, b]);` |
| Python | `await txn.move_call(target='pkg::m::f', arguments=[a, b], type_arguments=['0x2::sui::SUI'])` |

### Transfer objects

| TS | `tx.transferObjects([obj], tx.pure.address(to));` |
|---|---|
| Rust | `tx.transfer_objects(vec![obj], tx.pure(&to));` |
| Python | `await txn.transfer_objects(transfers=[obj], recipient=to)` |

### Pure inputs

| TS | `tx.pure.u64(100n)` / `tx.pure.address('0x..')` / `tx.pure.string('s')` |
|---|---|
| Rust | `tx.pure(&100u64)` / `tx.pure(&address)` / `tx.pure(&"s".to_string())` |
| Python | Plain values (`100`, `'0x..'`, `'s'`) passed as arguments; `move_call` encodes them from the function signature |

### Object input

| TS | `tx.object('0x...')` (SDK resolves) |
|---|---|
| Rust | `tx.object(ObjectInput::owned(id, version, digest))` (you supply the ref for an offline build) |
| Python | The object ID string `'0x...'` passed as an argument |

### Sign & execute

| TS | `const result = await keypair.signAndExecuteTransaction({ transaction: tx, client });` |
|---|---|
| Rust | build → sign with `sui-crypto` → `client.execution_client().execute_transaction(ExecuteTransactionRequest::new(tx.into()).with_signatures(vec![sig.into()])).await` |
| Python | `result = await client.execute(command=cmd.ExecuteTransaction(**await txn.build_and_sign()))` |

### Wait for indexing

| TS | `await client.waitForTransaction({ digest });` |
|---|---|
| Rust | `client.execute_transaction_and_wait_for_checkpoint(request, timeout)`, or poll `ledger_client().get_transaction(GetTransactionRequest::new(&digest))` |
| Python | `await client.wait_for_transaction(digest=...)` (GraphQL client) |

### Dry run / simulate

| TS | `tx.setSender(sender); await client.simulateTransaction({ transaction: tx });` |
|---|---|
| Rust | `client.execution_client().simulate_transaction(...).await` |
| Python | `await client.execute(command=cmd.SimulateTransaction(tx_bytestr=(await txn.transaction_data()).serialize()))` |

## Data access

### Get one object

| TS | `await client.getObject({ objectId, include: { content: true } });` |
|---|---|
| Rust | `client.ledger_client().get_object(GetObjectRequest::new(&object_id)).await` |
| Python | `await client.execute(command=cmd.GetObject(object_id='0x...'))` |

### List owned objects (paginated)

| TS | `await client.listOwnedObjects({ owner, type: '0xpkg::nft::NFT', limit: 50 });` |
|---|---|
| Rust | `client.state_client().list_owned_objects(ListOwnedObjectsRequest::default().with_owner(owner).with_object_type(object_type)).await` |
| Python | `await client.execute(command=cmd.GetObjectsOwnedByAddress(owner='0x...'))` |

### List balances

| TS | `await client.listBalances({ owner });` |
|---|---|
| Rust | `client.state_client().list_balances(ListBalancesRequest::default().with_owner(owner)).await` |
| Python | `await client.execute(command=cmd.GetAddressCoinBalances(owner='0x...'))` |

### Get transaction

| TS | `await client.getTransaction({ digest, include: { effects: true } });` |
|---|---|
| Rust | `client.ledger_client().get_transaction(GetTransactionRequest::new(&digest)).await` |
| Python | `await client.execute(command=cmd.GetTransaction(digest=...))` |

## Error / status shape

| TS | `if (result.$kind === 'FailedTransaction') { ... }` |
|---|---|
| Rust | Check `response.effects.status` — `TransactionStatus::Success` vs `::Failure(err)` |
| Python | Check `result.is_ok()` and inspect `result.result_data` |

## Feature matrix

| Feature | TS (official) | Rust (new) | Python (pysui) |
|---|---|---|---|
| PTB construction | ✅ | ✅ | ✅ |
| gRPC | ✅ (`SuiGrpcClient`) | ✅ (`sui-rpc`) | ✅ |
| JSON-RPC (disabled on Mainnet) | ❌ (`SuiJsonRpcClient` throws in 3.x) | ❌ (removed from legacy `sui-sdk`) | ❌ (removed in pysui 1.0.0) |
| GraphQL | ✅ (`SuiGraphQLClient`) | ✅ (`sui-graphql`) | ✅ |
| Coin intents | ✅ (`tx.balance()` / `tx.coin()`) | ✅ (`Coin`, `Balance` intents) | partial |
| MVR name resolution | ✅ (automatic v2) | depends on crate | ❌ |
| Sponsored transactions | ✅ | ✅ | ✅ |
| Multi-sig | ✅ | ✅ | ✅ |
| zkLogin | ✅ | ✅ | partial |
| Ecosystem extensions (suins, deepbook, etc.) | ✅ (`$extend`) | manual / none | manual |
| wasm build | ✅ | ✅ (designed for it) | N/A |

## Porting gotchas

- **Object input**: TS resolves versions automatically (`tx.object('0x..')`); Rust requires you to supply the `ObjectInput` ref. When porting TS → Rust, insert a preparatory `client.ledger_client().get_object(...)` to fetch the ref first.
- **Pure typing**: TS uses typed helpers (`tx.pure.u64`); Rust uses generic BCS serialization (`tx.pure(&value)`). The Python SDK passes typed wrapper classes (`SuiU64`).
- **Async model**: Rust is explicitly async (`.await` everywhere); TS is async but the builder is sync until `.build` or `.sign`; pysui's clients are async (1.0.0 removed the synchronous ones).
- **Gas config defaults**: TS auto-resolves gas via dry-run; Rust's offline `try_build` does not — you must set budget/price or use the `intents` feature with `build(client).await`.
- **Response shape**: TS uses `$kind` discriminant; Rust returns typed enum variants; pysui wraps in a result object. Don't assume shape parity.
