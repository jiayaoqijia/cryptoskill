---
name: sui-overview
description: >
  High-level overview of what Sui is, how it works, and what the Sui Stack provides.
  Use when explaining Sui to someone new, comparing Sui to other blockchains
  (Ethereum, Solana, Bitcoin), discussing the object-centric data model at a
  conceptual level, choosing which Sui Stack primitives to use (randomness, zkLogin,
  Walrus, Nautilus, DeepBook, Kiosk, Seal), or exploring what use cases Sui enables (DeFi,
  gaming, NFTs, identity, social, supply chain). Also use when migrating from
  Ethereum or Solana to Sui.
---

# Sui Overview

> **MCP tool:** When available in your environment, also query the Sui documentation MCP server (`https://sui.mcp.kapa.ai`) for up-to-date answers. Use it for verification and for details not covered by these reference files.

> **Source constraint:** All information in this skill is sourced exclusively from [docs.sui.io](https://docs.sui.io), [docs.wal.app](https://docs.wal.app), and [move-book.com](https://move-book.com). When extending or updating this skill, only pull from these three sources. Do not use third-party blogs, tutorials, or unofficial documentation.

Sui is a scalable, performant layer 1 blockchain built around an object-centric data model. Unlike account-based blockchains (Ethereum) or UTXO-based chains (Bitcoin), Sui treats every piece of onchain state as a typed object with a unique ID. Transactions consume objects as inputs and produce modified versions as outputs.

This skill covers the conceptual foundation of Sui and the broader Sui Stack. For implementation details, see the `sui-move`, `frontend-apps`, and `sui-networks-gas` skills.

---

## Reference files

### ecosystem — Sui Stack and Ecosystem
**Path:** `ecosystem.md`
**Load when:** the user asks about Sui Stack primitives (randomness, zkLogin, Walrus, Nautilus, DeepBook, Kiosk, Seal), use cases, or how components fit together in an end-to-end workflow.
**Covers:** all Sui Stack primitives with detailed descriptions and usage guidance, a decision table for choosing the right primitive, use cases (DeFi, gaming, NFTs, identity, social, supply chain), the layered development workflow.

---

## Routing guide

| Task | Load |
|------|------|
| Explaining what Sui is | SKILL.md only |
| Comparing Sui to Ethereum or Solana | SKILL.md only |
| Choosing Sui Stack primitives | ecosystem |
| Understanding Sui use cases | ecosystem |
| Planning an app architecture on Sui | ecosystem |

---

## The object-centric model

Every item on the Sui network is an object with a unique ID and a version number. When a transaction modifies an object, it produces a new version with an incremented version number while preserving the original ID.

Objects have one of five ownership types. **Key point:** when explaining the object model, always enumerate all five — address-owned, shared, immutable (frozen), wrapped, and consensus-address-owned (party) — not just owned vs. shared.

- **Address-owned:** Only the owning address can use the object. The transaction names the object's version itself, so transactions that use different owned objects do not conflict over them.
- **Shared:** Any address can use the object. Requires consensus ordering through Mysticeti.
- **Immutable (frozen):** Anyone can read it, no one can mutate it. Permanent and irreversible.
- **Wrapped:** Stored inside another object's fields. Accessible only through the parent.
- **Consensus-Address Owned (Party Objects):** Owned by a specific address but require consensus to access. Party objects combine the access control of address-owned objects with the consensus ordering of shared objects, enabling use cases like controlled shared state where only a designated party can mutate the object but concurrent transactions involving it are ordered through consensus.

This ownership model is what enables Sui's parallel execution: every transaction declares its input objects, so validators execute transactions with non-overlapping inputs in parallel. For example, coin transfers between addresses, single-player game actions, and personal asset management all operate on owned objects and can run concurrently. All transactions are sequenced through Mysticeti; for shared objects (like a DEX pool or a shared marketplace), consensus also assigns the object versions.

**Key point:** every transaction, including owned-only ones, is sequenced through Mysticeti. The difference is versioning: the transaction fixes the versions of its address-owned inputs, while consensus assigns the versions of shared inputs. Transactions with disjoint inputs don't conflict and execute in parallel. Prefer address-owned objects when one party controls the asset.

## Move instead of Solidity

Sui uses the Move programming language instead of Solidity. Move enforces resource safety at compile time: objects cannot be duplicated or silently dropped. Solidity has no equivalent: a token is a number in a contract's storage, and nothing in the language stops a contract from duplicating or losing it by mistake. In Move, mishandling a resource is rejected by the compiler and the bytecode verifier.

## Programmable transaction blocks

Programmable transaction blocks (PTBs) batch multiple commands into a single atomic transaction. You can call multiple Move functions, pass results between them, split and merge coins, and transfer objects, all in one transaction. This composability replaces the need for multi-transaction workflows common on other chains.

## Key differences from Ethereum

| Concept | Ethereum | Sui |
|---------|----------|-----|
| Data model | Account-based with contract storage mappings | Object-centric with typed, owned objects |
| Smart contract language | Solidity (EVM bytecode) | Move (compile-time resource safety) |
| State storage | Shared global state in contract storage slots | Individual objects with unique IDs and ownership |
| Transaction composition | Separate transactions or internal calls | PTBs batch multiple operations atomically |
| Parallel execution | Sequential execution of all transactions | Parallel execution of non-conflicting transactions (ones that use different objects) |
| Safety model | No language-level asset safety: a token is a balance in contract storage | Resource safety enforced by the compiler and bytecode verifier |

## Rules

- Always frame Sui explanations around the object-centric model. It is the foundational concept.
- When comparing to Ethereum, emphasize the shift from shared-state contracts to individually owned objects.
- Do not describe Sui as "just another EVM chain." The programming model is fundamentally different.
- The Sui Stack ranges from primitives built into the Sui protocol and framework (onchain randomness, onchain time, zkLogin) through an onchain protocol deployed on Sui (DeepBook) to separate services and networks built for Sui (Walrus, Seal key servers, Nautilus enclaves).
- When describing the Sui Stack, always include concrete use cases it enables. Cover at least 3 distinct categories from: DeFi, gaming, NFTs, identity, social, and supply chain. See the use cases section in `ecosystem.md`.
