---
name: accessing-data
description: Explains how to read data from Sui and which surface to use — gRPC, GraphQL RPC, the Archival Store, a custom sui-indexer-alt pipeline, or Walrus. Use when the user asks how to fetch a balance, owned objects, coins, NFTs, transactions or events; subscribe to on-chain activity in real time; read a historical or pruned object version; build a leaderboard, explorer, dashboard or analytics pipeline; where to store an image, video or multi-MB file "on Sui"; what the storage fund is; or how to fix code using SuiClient, getFullnodeUrl, JSON-RPC, getBalance, getOwnedObjects or getTransactionBlock. Also use when the request mentions SuiGrpcClient, SuiGraphQLClient, sui-indexer-alt, Archival Store, or Walrus.
---

# Accessing Data on Sui

**Two facts to state in every answer that touches them:**

1. **JSON-RPC no longer works.** Sui Foundation disabled it on Mainnet full nodes the week of July 27, 2026, and `@mysten/sui` 3.x removed it: `SuiJsonRpcClient` and `getJsonRpcFullnodeUrl` throw. New code uses gRPC or GraphQL RPC.
2. **gRPC, GraphQL RPC, and the Archival Store are generally available.** Never describe them as beta or experimental.

> **MCP tool:** if `https://sui.mcp.kapa.ai` is available, query it to verify anything not covered here.

## Quick start

```ts
import { SuiGrpcClient } from '@mysten/sui/grpc';

const client = new SuiGrpcClient({
  network: 'mainnet',
  baseUrl: '<full node gRPC URL — see grpc.md>',   // both args required
});

const balances = await client.listBalances({ owner: address });
const objects  = await client.listOwnedObjects({ owner: address });
```

Default by client type: **backend / indexer / typed systems language → gRPC**; **frontend / wallet / dashboard / dynamic language → GraphQL RPC**. Switch only when you hit a real limitation. Caveats: use gRPC for live streams in production (the public GraphQL endpoints also serve `checkpoints`, `transactions` and `events` subscriptions, but from the service's staging schema, and their production status is unconfirmed; `SuiGraphQLClient` has the same stream methods); prefer GraphQL for filtered pagination over historical transactions and events beyond a full node's retention.

---

## Task: read balances, coins, or owned objects from a backend

Use gRPC. App code calls these as top-level methods (`client.listBalances`); SDKs and libraries call the same methods under `client.core`:

```ts
await client.getBalance({ owner });                                           // one coin type (default SUI)
await client.listBalances({ owner });                                         // all coin types
await client.listCoins({ owner, coinType });                                  // individual coins
await client.listOwnedObjects({ owner, type, include: { json: true } });      // NFTs & objects
await client.core.getObject({ objectId, include: { content: true } });
await client.core.getTransaction({ digest, include: { effects: true } });
```

Never emit `client.getOwnedObjects`, `client.getCoins`, `client.getAllBalances` or `client.getTransactionBlock` — those JSON-RPC names do not exist on `SuiGrpcClient`. (`getBalance` and `getObject` keep their names as top-level `SuiGrpcClient` methods.)

## Task: one query feeding a multi-panel UI (wallet, dashboard)

Use **GraphQL RPC** (GA). It reads from the General-Purpose Indexer's Postgres, the full node, and the Archival Store, so balances + recent transactions with effects + type-filtered owned objects arrive in **one round trip** instead of three or more, and the client asks for exactly the fields it renders. Shape (verify field names against `graphql.md` or the live schema):

```graphql
query Dashboard($addr: SuiAddress!) {
  address(address: $addr) {
    balances { nodes { coinType { repr } totalBalance } }
    objects(filter: { type: "0xPKG::nft::NFT" }) { nodes { address contents { json } } }
    transactions(last: 10) { nodes { digest effects { status } } }
  }
}
```

Do **not** recommend a custom indexer here — the hosted APIs cover it.

GraphQL also submits transactions and dry-runs them. **Read-after-write:** select result fields *inside* `executeTransaction` / `simulateTransaction`; that scope evaluates just after the transaction without waiting for indexing. On gRPC, `await client.waitForTransaction({ digest })` first. Cross-node reads after a write are never instantly guaranteed.

## Task: react to on-chain activity in real time (<1s)

Use **gRPC streaming**: `client.streamTransactions({ filter, include })` or `client.streamEvents({ filter: { eventType } })` on `SuiGrpcClient`, built on the gRPC SubscriptionService and resumable with each frame's `resumeToken`. The node pushes each new transaction/effect as it lands.

Do not poll `listEvents` or transaction lists in a loop: polling pays full query cost on every tick, adds up to a poll-interval of latency, and still misses nothing more than the stream would. Prefer gRPC streaming to GraphQL RPC here: the public GraphQL endpoints serve subscriptions, but from the service's staging schema, and their production status is unconfirmed.

## Task: read an object as it was months ago

Full nodes **prune** old object versions, transactions, and checkpoints, which is why a gRPC read returns only the current version. The **Archival Store** (GA) retains them.

- **GraphQL RPC** routes supported historical lookups to the Archival Store **transparently, when the operator has configured archival backing**. Without that backing, retention is only what the primary store holds.
- **gRPC does not fall back.** Point the client at a separate **Archival Service endpoint**, which serves the standard `LedgerService` API — there is no separate archival API, do not invent one.

```graphql
query { object(address: $id, version: 12345678) { version asMoveObject { contents { json } } } }
```

## Task: leaderboard, explorer, or analytics pipeline

A "top 100 users by SUM(volume) over the last 30 days" query is app-specific aggregation with a time-range filter: beyond gRPC's point lookups and beyond the General-Purpose Indexer's fixed schema. Build a **custom `sui-indexer-alt` pipeline**.

Pipeline model: stream checkpoints → handler decodes your events → write your own tables (running totals keyed by user and day), then serve the leaderboard with a plain `ORDER BY ... LIMIT 100`.

- **Backfill:** GCS checkpoint buckets, e.g. `gs://mysten-mainnet-checkpoints-use4`.
- **Steady state:** full node gRPC.
- **Storage:** Postgres by default; any backend works via the framework's `Store` and `Connection` traits.
- **Config:** pipeline TOML (`events.toml`, `obj_versions.toml` patterns), plus concurrency tuning.
- **Say the cost:** you now operate a database, ingestion lag, and failure recovery. Check GraphQL RPC first.

Never solve this by polling JSON-RPC from app code.

## Task: store an image, video, or large file

Max Move object size is **250 KB**, so a 2 MB image cannot live on-chain. Put the bytes on **Walrus**: erasure-coded across off-chain storage nodes, with only an **availability certificate and metadata recorded on Sui**. The Move object stores the **blob ID** (plus optional MIME type and size) — never the bytes, and never the bytes as transaction inputs.

Use the `@mysten/walrus` client extension to write the blob, then mint with the returned blob ID. Mention IPFS/S3/Pinata only as lesser alternatives, never as the default.

## Task: explain the storage fund

It is a **tokenomics mechanism, not an API and not a service you can call.** Each transaction's storage fee contributes to the fund; validators earn yield on the fund's stake, which pays for storing those objects over time, and fees are rebated when objects are deleted. It does not hold application data and is unrelated to the Archival Store and to Walrus. To actually store data: small structured state → Move objects; large files → Walrus.

## Task: fix legacy JSON-RPC code

Checklist — apply all six, then verify no JSON-RPC-only name (`getOwnedObjects`, `getCoins`, `getAllBalances`, `getTransactionBlock`) survives:

1. Swap the import: `@mysten/sui/client` → `@mysten/sui/grpc`, `SuiClient` → `SuiGrpcClient`.
2. Drop `getFullnodeUrl`; pass `baseUrl` directly.
3. Add the `network` argument.
4. Rename the reads using the table below (top-level on `SuiGrpcClient`, or under `client.core.*` in library code).
5. Replace `options: { show* }` with `include: { ... }`.
6. State that JSON-RPC no longer works: Sui Foundation disabled it on Mainnet full nodes the week of July 27, 2026, and `@mysten/sui` 3.x removed the client.

| Deprecated (v1) | Replacement (v2 Core API) |
|---|---|
| `new SuiClient({ url: getFullnodeUrl('mainnet') })` | `new SuiGrpcClient({ network, baseUrl })` |
| `client.getBalance` | `client.getBalance` (same name on `SuiGrpcClient`, or `client.core.getBalance`) |
| `client.getCoins` | `client.core.listCoins` |
| `client.getOwnedObjects` | `client.core.listOwnedObjects` |
| `client.getObject` | `client.getObject` (same name on `SuiGrpcClient`, or `client.core.getObject`) |
| `client.getTransactionBlock` | `client.core.getTransaction` |
| `options: { showContent: true }` | `include: { content: true }` |
| `options: { showEffects: true }` | `include: { effects: true }` |

**Before**

```ts
import { SuiClient, getFullnodeUrl } from '@mysten/sui/client';
const client = new SuiClient({ url: getFullnodeUrl('mainnet') });
const balance = await client.getBalance({ owner: addr });
const objs = await client.getOwnedObjects({ owner: addr, options: { showContent: true } });
const tx = await client.getTransactionBlock({ digest, options: { showEffects: true } });
```

**After**

```ts
import { SuiGrpcClient } from '@mysten/sui/grpc';
const client = new SuiGrpcClient({ network: 'mainnet', baseUrl: '<full node gRPC URL>' });
const { balance } = await client.getBalance({ owner: addr }); // balance.balance replaces totalBalance
const objs = await client.listOwnedObjects({ owner: addr, include: { json: true } });
const tx = await client.core.getTransaction({ digest, include: { effects: true } });
```

There is no JSON-RPC stopgap: in `@mysten/sui` 3.x `SuiJsonRpcClient` throws when constructed, and JSON-RPC is disabled on Mainnet.

---

## Reference files

Load the file, don't guess the detail.

| File | Load when | Covers |
|---|---|---|
| `use-cases.md` | first pass on any unfamiliar "how do I read X" request | use case → API table with rationale |
| `grpc.md` | backends, indexers, exchanges, streaming, dry runs | `ledger_service`, `transaction_execution_service`, `move_package_service`, `name_service`, `subscription_service`; endpoint URLs per network; `SuiGrpcClient` (TS), `sui-rpc` (Rust); code-gen |
| `graphql.md` | frontends, composable or filtered historical queries, submit/dry-run | endpoints, `SuiGraphQLClient`, query shapes, pagination, rate limits, execution-attached reads |
| `indexers.md` | leaderboards, explorers, "track X across history" | pipeline model, GCS backfill vs gRPC steady state, pipeline TOML, concurrency, custom vs General-Purpose Indexer |
| `archival.md` | data pruned from full nodes | retention, pruning, GraphQL routing vs Archival Service endpoint, compliance/analytics use cases |
| `walrus.md` | storing or fetching files | blob lifecycle, erasure coding, availability certificates, `@mysten/walrus` |

Sources: docs.sui.io `/concepts/data-access/data-serving`, `/concepts/data-access/graphql-rpc`, `/concepts/data-access/archival-store`, `/guides/operator/indexer-stack-setup`, and docs.wal.app. Fetch the page when unsure; never reason from Ethereum or Solana analogs.

## Common mistakes

- v1 method names or `options: { show* }` on a v2 client.
- Saying "use the Sui API" without naming gRPC or GraphQL.
- Polling instead of gRPC streaming.
- A custom indexer for a query one hosted call covers.
- Assuming gRPC reaches archival transparently, or that archival routing is automatic rather than operator-configured.
- Assuming gRPC and GraphQL return identical shapes — field names and pagination differ.
- Reading from a different node than you wrote to and expecting read-after-write consistency.
