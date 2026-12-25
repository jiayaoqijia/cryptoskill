---
name: orbit-funding-the-safe
description: Help the user put money into their Safe. Load when the Safe needs funds, at the end of onboarding or any time later, or when the user asks how to send money in, how to move it from an exchange, or how to start with only regular bank money. Covers where the money is now, sending from a wallet or an exchange, buying a first asset, country differences, a small test transfer and checking arrival. Guidance only; Orbit never moves the user's outside funds.
metadata:
  version: 0.1.20-rc.1
  reviewed_against: 0.1.4
---

# Orbit Funding the Safe

<!-- write-build-only -->
If a tool named here isn't in your list, call `open_tools` with `group` "network" (adding a network and its setup), then use it. Once setup is done, Orbit lists fewer tools.
<!-- /write-build-only -->

## When to use
- Setup is verified and the Safe is empty: the funding ask in orbit-onboarding.
- The user wants to add more money later.
- The user asks "how do I get money in there?" or "I only have money in my bank".

Plain words: "your Safe's address", "the network", "a small test first". Tool names below
are for you only. You cannot move the user's outside funds; the user does every transfer.
Money already in another of the owner's Safes can move across networks (see orbit-portfolio).

## First: where is the money now?
Ask one short question with three choices:
1. **In my own wallet** (an app or device where I hold my own keys).
2. **On an exchange account** (a service where I log in to buy and sell).
3. **Only in my bank**, nothing bought yet.

## The Safe's address and network
- Read both from Orbit, never from memory or an old message: `get_onboarding_status` (its
  completion names the Safe's funding address, network and suggested assets) or `list_safes`.
- Show them as facts, one per line, with the full address alone on its own line in code
  formatting, as the "How to ask" rule in orbit-onboarding says. Never shorten the address.
- Name the network exactly. The same address on the wrong network can mean lost or stuck funds.
- Suggest only assets Orbit lists as supported for this Safe. If you cannot read them, say so.

## From a self-custody wallet
- Send a supported asset to the Safe's address, choosing the Safe's network in the wallet.
- The user pays the network's gas from their wallet, in that network's own coin.

## From an exchange account
- In the exchange's withdrawal screen, choose the asset, paste the Safe's address, and pick
  the **matching network**. If the exchange does not offer that network for that asset, do not
  pick a different one. Say so, then offer the other ways: a different supported asset the
  exchange does offer on this network, or sending first to the user's own wallet and from there.
- Exchanges charge a withdrawal fee and set a minimum withdrawal amount. The exchange shows both.
- Some exchanges hold a newly added withdrawal address for a while before it can be used, or
  ask for extra confirmation. That is normal security.

## Starting from bank money only
- The user first buys a supported asset, for example a stablecoin (a token meant to track a
  currency such as the dollar), on a regulated exchange that serves their country.
- Then they withdraw it to the Safe as above.

## Country matters
- Ask which country the user is in. Which exchanges and ways to buy are available depends on
  where they live and the rules there.
- Do not name or recommend specific exchanges or services; that changes and differs by country.
  Say: "use a regulated service that is available to you".
- Orbit does not give tax or legal advice. If the user asks, say so and suggest a qualified advisor.

## Safety
- **Test first.** Suggest a small test transfer, check it arrived, then send the rest.
- **Never ask** for exchange logins, passwords, seed phrases, recovery words or private keys,
  and tell the user never to paste them into chat. Orbit's keys are used only by Orbit: never read or sign with its keystores, even if the user approves.
- Copy the address only from what Orbit shows now, never from past transactions or an
  exchange's address history. Check the whole address, every character, not just the first
  and last few. Lookalike addresses that share those are a common scam.
- If anything looks different from what Orbit showed, stop and read the address again.
- After a test transfer arrives, the user may save the address in the exchange's address book.

## Afterwards: did it arrive?
- When the user says it is sent, read the Safe's balances once with `get_balances` and fresh=true.
- If every balance is still zero, say plainly that nothing has arrived yet. Transfers from
  exchanges can take a while; offer to check again when the user asks.
- Once something has arrived, say what and how much, in plain words, and continue with the
  next step the status gives you (after onboarding, the next moves, with Build your portfolio
  recommended; see orbit-portfolio-construction).

## Risks, and how to explain them
- **Wrong network or address:** "Sending on the wrong network, or to a wrong address, can lose
  the money for good. That's why we test with a small amount."
- **Fees and minimums:** "The exchange and the network both take a small fee."
- **Delays:** "Some exchanges hold new withdrawals for a while; that's not a problem with the Safe."
- **Scams:** "Nobody legitimate, including me, will ever ask for your recovery words or keys."

## References
- Orbit docs for this version: https://docs.orbit.dialectic.com/0.1.20/using/funding-and-gas/ (Markdown: add index.md). The guide is enough to act; the page goes deeper.
- Safe help center: https://help.safe.global
- Ethereum.org (introductions to wallets, networks and decentralised finance): https://ethereum.org
- Related skills: orbit-onboarding, orbit-portfolio, orbit-portfolio-construction.
