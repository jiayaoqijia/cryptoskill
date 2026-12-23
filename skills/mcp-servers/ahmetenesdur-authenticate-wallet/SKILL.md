---
name: authenticate-wallet
description: Set up, check, switch or deploy the user's Starknet wallet for StarkFi. Use when the user wants to create or import a wallet, log in or out, or see their address, and when another StarkFi command says that no wallet is connected or that it is locked.
license: MIT
compatibility: Requires Node.js 22.12 or later and internet access.
metadata:
    author: ahmetenesdur
    version: "0.9.0"
allowed-tools: >-
    Bash(npx starkfi@latest status *)
    Bash(npx starkfi@latest address *)
    Bash(npx starkfi@latest balance *)
    Bash(npx starkfi@latest auth use)
    Bash(npx starkfi@latest auth use --json)
---

# Wallet setup

StarkFi signs with a wallet that is set up once. You check its state and guide the user. The user does every step that involves a key, a password or a login code, in their own terminal window.

**Never** ask for a private key, a recovery phrase, a password or a login code, and do not accept one in the chat. If the user pastes a key anyway, tell them that it is exposed and that they should move the funds to a new wallet. Do not print environment variables, and do not open files in StarkFi's data folder.

Reading needs no wallet: `balance`, `portfolio` and most status commands take `--address <0x...>`.

## Steps

1. **Check.** Run `npx starkfi@latest status --json`.
    - `authenticated: true`: a wallet is connected. Tell the user its `address` and `network`. If `canSign` is `true` too, there is nothing to set up. If not, `message` says why: the wallet is locked for you (see "Let the agent sign" below), or its auth server does not answer.
    - `authenticated: false`: read `message`. Run `npx starkfi@latest auth use --json` to see whether this machine already has a wallet that is only inactive.
2. **Let the user set it up.** Give them one of the commands below to run in a separate terminal window. They cannot run it through you, because it asks for a password without showing it.
3. **Check again** with `status --json`, and show the user the address.
4. **Remind them of the backup.** Nobody can restore a lost keystore file or its password. `auth create` shows where the file is.
5. **Fund it.** The user sends some STRK to the address, on Starknet. Check with `npx starkfi@latest balance --json`.
6. **Deployment.** The first transaction deploys a new account, and simulations before it work and include that fee. If a command answers `WALLET_NOT_DEPLOYED`, `error` says what the user has to do first.
7. **Suggest limits** before you send anything for the user: see the `config` skill.

## Commands for the user's own terminal

```bash
npx starkfi@latest auth create        # new wallet; the key stays on this machine, encrypted
npx starkfi@latest auth import        # existing key; asks for it without showing it
npx starkfi@latest auth import --address 0x04a3... --keystore ~/.starkli/key.json
```

With an auth server instead of a local key:

```bash
npx starkfi@latest auth login you@example.com
npx starkfi@latest auth verify you@example.com 123456
```

Tell the user before they choose this:

- StarkFi operates no auth server. They need their own, with its address in `STARKFI_API_URL`: https://docs.starkfi.app/docs/authentication
- Whoever operates the server can sign for the wallet. They should only log in to a server they trust with their funds.

## Let the agent sign

A wallet on this machine is locked for you until StarkFi finds its password in the environment. The user decides whether to allow that. They set it in the terminal that starts you, before they start you:

```bash
read -rs STARKFI_KEYSTORE_PASSWORD && export STARKFI_KEYSTORE_PASSWORD
```

Tell them first: everything started from that terminal can then sign, so it should be a wallet that holds only what they can afford to lose, with limits set. Without the password you can still read and simulate, and the user sends each transaction themselves.

## Commands you run

```bash
npx starkfi@latest status --json
npx starkfi@latest address --json
npx starkfi@latest auth use --json            # lists the wallets on this machine
```

Ask before you run these, because they change which wallet is used:

```bash
npx starkfi@latest auth use 0x04a3... --json  # makes another wallet active
npx starkfi@latest auth logout --json
```

After `auth logout` a local keystore stays on the machine. With an auth server, the sessions on all devices end; if `status` is `not-revoked`, tell the user that the session stays valid on the server until it expires.

Never run `auth export`. It shows the private key. A user who needs it runs it in their own terminal and keeps the output out of this chat.

## Errors

| `code` | Exit | What to do |
| --- | --- | --- |
| `AUTH_REQUIRED` | 3 | No wallet is connected. Follow the steps above. |
| `SESSION_EXPIRED`, `AUTH_FAILED` | 3 | With an auth server, the user logs in again in their terminal, with a new code. During `auth import`, the key does not control the account; `error` says more. |
| `KEYSTORE_LOCKED` | 3 | The password is not in your environment, or it is wrong. See "Let the agent sign". |
| `AUTH_SERVER_UNAVAILABLE` | 4 | The server does not answer. Do not retry. The user starts their server, or creates a local wallet. |
| `WALLET_NOT_FOUND` | 1 | There is no keystore for that address here. The user imports the key. |
| `WALLET_NOT_DEPLOYED` | 5 | Not sent. The account has to be deployed first; `error` says how, or that it is under way. |
| `INSUFFICIENT_BALANCE` | 5 | Too little of the token that pays the fee. Add some, or choose another one with the `config` skill. |
| `APPROVAL_REQUIRED` | 6 | This needs the user at a terminal. Do not look for another way. |

If `deploy` is cut off or its result is unclear, run it again: it checks the chain first.

## Related skills

- `config`: spending limits, network and fees
- `balance`: what the wallet holds
