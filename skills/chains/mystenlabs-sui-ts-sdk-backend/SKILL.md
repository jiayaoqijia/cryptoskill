---
name: sui-ts-sdk-backend
description: >
  Builds Sui backend services and autonomous agents with the TypeScript SDK
  (@mysten/sui v2 or later; current is 3.x) without the Sui CLI. Covers keypair creation, testnet faucet
  funding, SuiGrpcClient setup, transaction building, signing and execution,
  publishing and upgrading Move packages from code, sponsored transactions and
  gas stations, high-throughput executors, AWS/GCP KMS signing, and multisig.
  Use when the user is building a Sui backend, agent, bot, server or signer
  service, can't or won't use the CLI, or asks how to:
  - create a keypair or get testnet SUI programmatically
  - send SUI from a server
  - sponsor gas for users
  - run hundreds of transactions from one address (airdrops, batch jobs)
  - avoid storing raw private keys
  - set up a multisig (e.g. 2-of-3)
  Not for wallet-connected frontends (frontend-apps), SDK choice (sui-sdks),
  PTB command semantics (ptbs), or Move contract code (sui-move).
---

# Sui TypeScript SDK — Backend & Agent Patterns

Always use `@mysten/sui` (v2 or later; current is 3.x), never the deprecated `@mysten/sui.js`. Do not route these tasks to the Sui CLI. The exception is publishing: it needs bytecode from `sui move build` (run locally, in CI, or by a build service). See `publishing.md`.

For exact signatures, open the reference file named in each section; do not guess an API. When the Sui docs MCP server (`https://sui.mcp.kapa.ai`) is available, use it to verify answers.

## Quick start: keypair, testnet SUI, client

```ts
import { Ed25519Keypair } from '@mysten/sui/keypairs/ed25519';
import { SuiGrpcClient } from '@mysten/sui/grpc';

const keypair = new Ed25519Keypair();            // or Ed25519Keypair.fromSecretKey(storedKey)
const address = keypair.toSuiAddress();

// Fund on testnet: call requestSuiFromFaucetV3 (the faucet requires proof of work) with getFaucetHost('testnet') and `address`
// (exact call in bootstrap.md)

const client = new SuiGrpcClient({ network: 'testnet', baseUrl: 'https://fullnode.testnet.sui.io:443' });
```

`SuiGrpcClient` is the default client. Use `SuiGraphQLClient` only for relational queries. `bootstrap.md` covers the other key types (Secp256k1, Secp256r1) and `suiprivkey` import/export.

## Send SUI from a backend and check the result

- Access funds with `tx.coin()` or `tx.balance()`. They resolve from both address balances and coin objects. Pass `type` for non-SUI tokens.
- Deliver the funds with `tx.transferObjects([tx.coin({ balance })], recipient)`, the SDK's standard pattern. To deposit into the recipient's address balance instead of creating a coin object, use `balance::send_funds` with `tx.balance()`.

```ts
const result = await keypair.signAndExecuteTransaction({ transaction: tx, client });

if (result.$kind === 'FailedTransaction') {
  // Executed on-chain, Move call aborted, gas still consumed — report as failure
}

await client.waitForTransaction({ result }); // before any read that depends on this tx
```

Do not treat any returned result as success. Always branch on `result.$kind`. Details are in `transactions.md`.

## Sponsor transactions (gas station)

Use `@mysten-incubation/sponsor`, with `createSponsor` on the backend. Details are in `sponsorship.md`.

Checklist:
- [ ] Use client-builds, the recommended flow. The client builds the full transaction bytes, then sends them to the backend.
- [ ] The backend validates and co-signs. Add application-specific checks beyond `defaults()`: authentication, allowlists and rate limits. `defaults()` alone permits arbitrary Move calls that can drain the sponsor (see `sponsorship.md`).
- [ ] For address-balance sponsorship, set an empty gas payment and set the gas owner to the sponsor.
- [ ] If the sender transfers their own tokens, set `useGasCoin: false` on `tx.coin()`/`tx.balance()`. Never use `splitCoins(tx.gas, ...)`, because `tx.gas` belongs to the sponsor.
- [ ] Handle three result kinds: `Rejected` (the sponsor refused), `FailedTransaction` (executed but aborted, gas consumed), and `Transaction` (success).

## Hundreds of transactions from one address (airdrops)

- Use `ParallelTransactionExecutor`. It maintains a gas coin pool automatically and uses conflict detection to order transactions that touch the same objects. Do not write manual gas-management loops.
- For strictly ordered work, use `SerialTransactionExecutor` instead. It handles queuing, gas merging and object caching.
- Run one executor per address. Multiple instances on the same address cause gas coin conflicts.
- Reference objects by unresolved ID strings (`tx.object('0x...')`), not fully-specified refs, so the executor's object cache works.

Configuration options are in `executors.md`.

## Production signing without raw keys, and multisig

- Use `@mysten/aws-kms-signer` or `@mysten/gcp-kms-signer`. Raw keys in environment variables are for development only.
- KMS signers implement the same Signer interface as keypairs, so signing code is unchanged.

2-of-3 multisig checklist:
- [ ] Collect three public keys. These can be keypairs, KMS keys, zkLogin or passkeys.
- [ ] Call `MultiSigPublicKey.fromPublicKeys` with `threshold: 2` and each key at weight 1.
- [ ] Note that a multisig supports at most 10 accounts.
- [ ] Sign by combining the members' partial signatures, or use `MultiSigSigner`.

  ```ts
  import { MultiSigPublicKey } from '@mysten/sui/multisig';

  const multiSigPublicKey = MultiSigPublicKey.fromPublicKeys({
    threshold: 2,
    publicKeys: [
      { publicKey: pk1, weight: 1 },
      { publicKey: pk2, weight: 1 },
      { publicKey: pk3, weight: 1 },
    ],
  });
  const multisigAddress = multiSigPublicKey.toSuiAddress();
  ```

Details are in `signing.md`.

## Other references

- `publishing.md`: publish or upgrade a Move package from TypeScript, and extract the package ID and UpgradeCap.
- `bootstrap.md`, `transactions.md`, `sponsorship.md`, `executors.md`, `signing.md`: full API detail for the sections above.
