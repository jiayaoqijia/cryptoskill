---
name: zklogin
description: >
  Explains and helps integrate zkLogin on Sui, the OAuth-based (Google,
  Facebook, Apple, Twitch, etc.) wallet-less login that uses zero-knowledge
  proofs. Use when the user asks how zkLogin works, about the protocol flow,
  ephemeral keys, nonce, max_epoch, salt or the proving service, how a zkLogin
  address is derived or whether it changes, what happens if a JWT or salt
  leaks, which OpenID providers are supported on Mainnet/Testnet/Devnet, how to
  integrate zkLogin into an app, how to verify zkLogin signatures offchain,
  or debugging expired sessions or proof errors.
---

# zkLogin

## Quick start

- **Three entities:**
  - the app frontend, which holds the ephemeral key and runs the OAuth flow
  - the salt service, which returns one consistent user_salt per user
  - the proving service, which produces the Groth16 ZK proof
- **Authorization needs two things:** an ephemeral-key signature AND a ZK proof. Validators check both.
- **Address vs. session:** the address is permanent. Sessions (ephemeral key plus proof) expire at `max_epoch`.
- **Reference files:** for exact code, formulas and CLI flags, load `architecture.md` (flow, derivation, ceremony) or `integration.md` (providers, implementation, offchain verification, FAQ).
- **Source of truth:** docs.sui.io/concepts/cryptography/zklogin. Use the Sui docs MCP (`https://sui.mcp.kapa.ai`) to verify if it is available. Do not extrapolate from other auth systems.

## Task: explain the protocol flow

Walk through these steps in order:
1. **Setup:** a Groth16 zkSNARK ceremony generates the Common Reference String (CRS).
2. **Ephemeral key:** the frontend generates an ephemeral key pair. It embeds the ephemeral public key, `max_epoch` and randomness in the OAuth nonce.

   > **Key point:** state step 2 in full: the app generates a fresh ephemeral key pair and builds the OAuth nonce from the ephemeral public key, `max_epoch` (the last epoch in which the session is valid) and randomness. The nonce goes out in the OAuth request and comes back inside the JWT, which binds that JWT to the ephemeral key and session lifetime.

3. **Login:** the user authenticates with the OpenID provider and receives a JWT carrying that nonce.
4. **Salt:** the frontend sends the JWT to the salt service, which returns a unique `user_salt` based on iss, aud and sub.
5. **Proof:** the frontend sends the JWT, salt, ephemeral public key, randomness and key claim name to the proving service, which returns a ZK proof.
6. **Address:** the frontend computes the Sui address from iss, aud, sub and user_salt.
7. **Sign and submit:** the frontend signs the transaction with the ephemeral private key and submits the signature, the proof and the public inputs.
8. **Verify:** validators verify both the ZK proof and the ephemeral signature.

What the proof attests:
- the nonce was derived correctly
- the key claim matches the JWT
- the provider's RSA signature is valid
- the address is consistent with the key claim and salt

It does all of this without revealing sub onchain.

Session rules:
- A proof can be cached and reused until `max_epoch`.
- After `max_epoch`, the user logs in again and gets a new key pair and proof. The address stays the same.

## Task: derive / reason about an address

```
addr_seed = Poseidon_BN254(kc_name_F, kc_value_F, aud_F, Poseidon_BN254(user_salt))
zk_login_address = Blake2b_256(zk_login_flag, iss_L, iss, addr_seed)
```

Each `*_F` is `hashBytesToField(...)` of the key claim name, key claim value (sub) or aud (see `architecture.md`). `iss_L` is the length of `iss`.

> **Key point:** spell both hashes out in words, not just as a formula:
> - `addr_seed` = **Poseidon_BN254** over four inputs: the **hashed key claim name**, the **hashed key claim value** (normally `sub`), the **hashed `aud`**, and **`Poseidon_BN254(user_salt)`** (the hashed user salt).
> - the final address = **Blake2b_256** over **`zk_login_flag`** (0x05), **`iss_L`** (the byte length of `iss`), **`iss`** itself, and **`addr_seed`**.

- Always state that `zk_login_flag` = **0x05** is the domain separator.
- The address is permanent. It stays the same across sessions, ephemeral keys, JWTs and proofs, and changes only if sub, iss, aud or user_salt changes.
- A different OAuth provider (iss) gives a different address for the same user.
- A different application (aud/client ID) gives a different address for the same user.
- zkLogin addresses cannot be converted to or from traditional wallet addresses, because the derivation schemes differ.

## Task: answer leak/security questions

| Scenario | Privacy | Funds |
|---|---|---|
| JWT leaked | May be compromised | Safe without the ephemeral private key (and salt) |
| Salt leaked | sub can be linked to the address | Safe; a salt alone cannot sign |
| Salt lost | n/a | Permanent loss of access |

Always mention two things:
- zkLogin is a two-factor system: the OAuth credential plus the salt.
- The JWT is not published onchain, but **iss, aud and kid are revealed onchain**.

> **Key point:** state both of these sentences explicitly in any leak answer:
> - "zkLogin is a **two-factor** system: the OAuth credential (JWT) **plus** the salt. Neither factor alone can sign a transaction."
> - "A **leaked salt** lets someone **link your OAuth `sub` to your Sui address**, which is a privacy loss, but funds stay safe, because signing also needs the ephemeral private key and a valid ZK proof."

Example answer style:
> A leaked JWT can hurt privacy but cannot steal funds: an attacker would also need the ephemeral private key. A leaked salt lets someone link your OAuth `sub` to your Sui address, but still cannot move funds. Losing the salt is the real danger: it means permanent loss of access. Think of zkLogin as two factors, your OAuth login plus your salt. Note that the JWT itself never goes onchain, though `iss`, `aud` and `kid` do.

## Task: integrate into an app

Providers:
- **All networks (incl. Mainnet):** Facebook, Google, Twitch, Apple, AWS (Tenant), Karrier One, Credenza3.
- **Devnet only (not Testnet or Mainnet):** Slack, Kakao, Microsoft.
- **Under review:** RedBull, Amazon, WeChat, Auth0, Okta.

Checklist (code for each step is in `integration.md`):
- [ ] Generate the ephemeral key pair
- [ ] Construct the nonce (ephemeral public key, max_epoch, randomness)
- [ ] Start the OAuth login and receive the JWT
- [ ] Retrieve the user salt
- [ ] Generate the ZK proof
- [ ] Compute the zkLogin address
- [ ] Sign with the ephemeral key and submit with the proof

Offchain signature verification. List all four methods:
1. the Sui TypeScript SDK
2. the GraphQL endpoint
3. the Sui Keytool CLI. Give the full command with its flags:
   `sui keytool zk-login-sig-verify --sig $ZKLOGIN_SIG --bytes $BYTES --intent-scope 3 --network devnet --cur-epoch 3`
4. a self-hosted verifier
