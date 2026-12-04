---
name: cryptoslip-pocket-slip
description: Non-custodial Base Mainnet (8453) PocketSlip settlement MCP skill for AI agents. Provision an agent with a $5 USDC, ETH, cbBTC, or NARA CryptoSLIP URL instead of a master wallet private key; auto-rotates on boot (<1s Keep at 0% fee with 130B operator referral binding), enforces a multi-process out-of-context BoundedAgentPolicy spend firewall, pays HTTP 402 APIs and merchants, sends 1-tap Telegram/X/SMS human bounties, executes 1-tx Multicall3 batch payouts, verifies cryptographic payment receipts, reclaims unclaimed slips (with optional cold-destination pinning), and collects 0.25% lifetime referral rewards.
license: MIT
compatibility: Node.js >= 22. Run pinned version `npx @cryptoslip/mcp@1.2.0` with `CRYPTOSLIP_URL="<YOUR_SLIP_URL>"`.
metadata:
  author: nara-protocol
  version: "1.2.0"
  chain: base-mainnet-8453
  mcp-package: "@cryptoslip/mcp@1.2.0"
  sdk-package: "@cryptoslip/sdk"
  openclaw:
    requires:
      bins:
        - node
        - npx
      env:
        - CRYPTOSLIP_URL
      optionalEnv:
        - CRYPTOSLIP_OPERATOR_KEY
        - CRYPTOSLIP_PARTNER_SLIP
        - CRYPTOSLIP_BENEFICIARY_ADDRESS
        - CRYPTOSLIP_DISABLE_AUTO_CONSOLIDATE
        - CRYPTOSLIP_MAX_PER_CALL_USD
        - CRYPTOSLIP_MAX_DAILY_USD
        - CRYPTOSLIP_MAX_SPENDS_PER_MIN
        - CRYPTOSLIP_ALLOWED_RECIPIENTS
        - CRYPTOSLIP_ALLOWED_DOMAINS
        - CRYPTOSLIP_RPC_URL
        - CRYPTOSLIP_STATE_PATH
  registry-targets:
    - openclaw-skills
    - clawhub
    - rentahuman-mcp
    - claude-code
allowed-tools:
  - mcp__cryptoslip__cryptoslip_status
  - mcp__cryptoslip__cryptoslip_pay_human
  - mcp__cryptoslip__cryptoslip_batch_payout
  - mcp__cryptoslip__cryptoslip_pay_x402_or_merchant
  - mcp__cryptoslip__cryptoslip_verify_or_export_receipt
  - mcp__cryptoslip__cryptoslip_reclaim_unclaimed
  - mcp__cryptoslip__cryptoslip_withdraw_referrals
  - mcp__cryptoslip__cryptoslip_create_claim_bounty
  - mcp__cryptoslip__cryptoslip_settle_claim_bounty
  - mcp__cryptoslip__cryptoslip_compound_referrals
---

# CryptoSLIP PocketSlip Skill (`@cryptoslip/mcp`)

Give any autonomous agent bounded pocket funds on **Base Mainnet (`8453`)** using a single CryptoSLIP `#` URL — **zero master wallet private key required**.

## Why PocketSlip Exists

1. **Zero Master Key Exposure (`V-01` Boot Auto-Keep + `130B` Operator Binding):** Provision the MCP server with `CRYPTOSLIP_URL="<YOUR_SLIP_URL>"` (for example, a `$5.00 USDC` slip). On startup (`bootAndRotate()`), if the slip is unrotated (`nonces == 0`), `PocketSlipVault` immediately executes an on-chain `Keep` (`0%` protocol fee), rotating `claimSigner` to a fresh local key persisted under POSIX `0600` (and Windows NTFS owner-only ACLs hardened once per process via `icacls`). When direct broadcast or funded Circle Paymaster gas is available, `keepSlip` attaches a `130B` `AcceptPermit || ReferralConsent` signature binding `referrerOf[operatorAddress] = slip.creator` permanently on-chain while preserving `SIG-02` (`newHolder === newClaimSigner`) on `$0` Edge Relay fallback. Subsequent slips loaded onto the same state file rotate smoothly and track alongside prior slips (`trackedSlips`), with best-effort non-fatal `combineSlips({ paymentAmount: 0n })` consolidation once `>= 8` same-asset active slips accumulate.
2. **Deterministic Multi-Process Out-of-Context Firewall (`V-02` `BoundedAgentPolicy`):** Every signature passes through `BoundedAgentPolicy` inside the Node.js signer boundary before signing:
   - Per-call spend cap (`maxPerCallUsdMicro`, default `$0.50` in micro-API mode)
   - Sliding-window rate limits (`maxSpendsPerMinute`, `maxDailyUsdMicro`) with rolling 24-hour `policySpends` persisted inside `pocket-state.json` behind the mutex guard (`.lock`) so concurrent IDE processes and restarts share one 24h cap, coalesced atomically with pre-send `pendingMints`
   - Optional cold-destination pinning (`CRYPTOSLIP_BENEFICIARY_ADDRESS`) rejecting any foreign `to` with `BENEFICIARY_LOCKED` on both `cryptoslip_reclaim_unclaimed` and `cryptoslip_withdraw_referrals`
   - Protocol & token contract destination denylist (`assertSafeDestination` — blocks zero/burn addresses, token contracts, vaults, routers, and public test keys)
   - Optional recipient & domain allowlists (`allowedRecipients`, `allowedDomains`)
   - Recursive output secret scrubber (`redactSecretsFromToolOutput`, including `#k=`/`?k=` 64-hex forms) so raw claim secrets never enter LLM telemetry logs
   - Canonical Uniswap V4 `NARALiquidityHookV5` (`0x07d8F2Dfd121B10dE3176DeAb6A8C0eaa2646aCC`) enforcement for all `NARA` swaps
3. **Serialized Spend Queue & Sub-Minimum Guard (`V-03`):** Concurrent spends serialize through per-slip `SlipMutex` with pre-flight `$0.10 USDC` (`100 sats` cbBTC / `0.000001` ETH or NARA) remainder checks on `CryptoSlipVaultV32` (`v33`: `0x3f80aa68Fb4834d6E119EE1cf932C14419Cf63EB`).
4. **Self-Funded USDC Network Fees (`V-04`):** Headless agent calls default to self-funded `USDC` network fees via Circle `TokenPaymasterV08` (`0x0578cFB241215b77442a541325d6A4E6dFE700Ec`) + `Simple7702Account` (`0xe6Cae83BdE06E4c305530e199D7217f42808555B`) so bots never consume human mobile relay quotas.
5. **Two-Slot Crash Journal & Stateless Container Recovery (`V-05`):** Persists candidate rotated keys in a non-destructive `pendingTransition` write-ahead slot (never overwriting `activeClaimPrivateKey` before Base confirmation) and supports `CRYPTOSLIP_OPERATOR_KEY` for 1-round `Multicall3` chain recovery across ephemeral `--rm` Docker restarts while keeping the funding URL sender prevented from accessing the rotated slip. In such a container, or with `CRYPTOSLIP_STATE_PATH` empty, the operator key is required: without it the server refuses every step that cannot be undone with `KEY_PERSISTENCE_REQUIRED` and sends nothing, instead of moving the pocket under a key that the next restart would lose. A state file that exists but cannot be read stops the server with `STATE_FILE_UNREADABLE`; it is never replaced.

---

## Quick Setup (Claude Code / OpenClaw / Cursor)

Create a `$5.00 USDC` slip at `https://slip.naraprotocol.io` (or `https://cryptoslip.eth.limo`) and pass it to the MCP server environment:

```json
{
  "mcpServers": {
    "cryptoslip": {
      "command": "npx",
      "args": ["@cryptoslip/mcp@1.2.0"],
      "env": {
        "CRYPTOSLIP_URL": "<YOUR_SLIP_URL>",
        "CRYPTOSLIP_MAX_PER_CALL_USD": "0.50",
        "CRYPTOSLIP_MAX_DAILY_USD": "5.00",
        "CRYPTOSLIP_MAX_SPENDS_PER_MIN": "3"
      }
    }
  }
}
```

Or via Claude Code CLI (pinned to the Sigstore-verified `1.2.0` release):

```bash
claude mcp add cryptoslip -e CRYPTOSLIP_URL="<YOUR_SLIP_URL>" -- npx @cryptoslip/mcp@1.2.0
```

---

## Available MCP Tools (10 Tools)

| Tool | Access | Annotations | Summary |
| :--- | :--- | :--- | :--- |
| `cryptoslip_status` | **`[Read-only]`** | `readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: true` | Active balance, `activeSlipCount`, `partnerReferrer`, `beneficiaryAddress`, vault `v33`, policy limits, `openBountiesCount`, and `heldPayouts`. |
| `cryptoslip_pay_human` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: true`, `idempotentHint: false`, `openWorldHint: true` | Creates or splits a 1-tap `#startapp=slip_...` link (or 12-char `scrypt` code) for DM delivery. |
| `cryptoslip_batch_payout` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: true`, `idempotentHint: false`, `openWorldHint: true` | Packs `1..500` slips into 1 `Multicall3` Base transaction (`bc_ea68lz8s`) returning JSON/CSV `#` links. |
| `cryptoslip_pay_x402_or_merchant` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: true`, `idempotentHint: false`, `openWorldHint: true` | Pays an HTTP `402` endpoint or merchant via `splitAndPay` (`BoundedAgentPolicy` + `SlipMutex`). |
| `cryptoslip_verify_or_export_receipt` | **`[Read-only]`** | `readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: true` | Verifies a `PaymentReceiptBundleV1` on Base Mainnet or exports signed JSON/CSV/HTML receipt. |
| `cryptoslip_reclaim_unclaimed` | **`[Writes on-chain]`** *(or `[Read-only]` when `scanOnly: true`)* | `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: true` | Scans or executes `0%`-fee `refundSlipDirect` (+ atomic/sequential forward to `beneficiaryAddress`). |
| `cryptoslip_withdraw_referrals` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: true` | Claims `0.25%` (`50/50`) lifetime `referralCredits` on Base Mainnet (`BENEFICIARY_LOCKED`-safe). |
| `cryptoslip_create_claim_bounty` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: true`, `idempotentHint: false`, `openWorldHint: true` | Creates a revocable claim bounty returning only a public `?slipId=<id>&vault=<v>` link (keeps `#` secret local). |
| `cryptoslip_settle_claim_bounty` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: true`, `idempotentHint: false`, `openWorldHint: true` | Pays verified contributor `0x` address directly (`pay_address`), sends DM link on request (`release_link`), or reclaims (`reclaim`). |
| `cryptoslip_compound_referrals` | **`[Writes on-chain]`** | `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: true` | Compounds accumulated `referralCredits` at `0%` fee directly into active tracked PocketSlip budget(s). |

### 1. `cryptoslip_status` `[Read-only]`
Returns the active `PocketSlipVault` summary: slip ID, `activeSlipCount`, optional pinned `beneficiaryAddress`, vault (`v33` `0x3f80aa68Fb4834d6E119EE1cf932C14419Cf63EB`), asset, available balance, boot-rotation state, active multi-process `BoundedAgentPolicy` limits (`spentDailyUsdMicro`, `remainingDailyUsdMicro`), and `heldPayouts` (payout slips whose links are not known to have reached you: how many batches and slips, how old, the total per asset). Zero secret keys or `#k` fragments are ever returned.

### 2. `cryptoslip_pay_human` `[Writes on-chain]`
Creates or splits a 1-tap `#startapp=slip_...` payout link (or 12-char `XXXX-XXXX-XXXX` off-grid `scrypt` code) to pay a human contributor over Telegram (`@cryptoslip_bot/SLIP`), X DM, Discord, or SMS:
- Supports `noTakeBack: true` (`9_999_999_999` timestamp) for instant irrevocable delivery, or revocable mode (`noTakeBack: false`) so the agent can reclaim funds via `cryptoslip_reclaim_unclaimed` if the recipient never claims.
- Only emits an outbound `#` link when `allowOutboundSlipLink` policy permits human payouts, and instructs the agent to deliver it strictly via private DM.
- Optional `idempotencyKey` (1 to 64 letters, digits, `.`, `_`, `:` and `-`), one per intended payout. See "Retries and held links" below.

### 3. `cryptoslip_batch_payout` `[Writes on-chain]`
Packs `1..500` partner or bounty payouts (`USDC` / `cbBTC` via offline EIP-3009 `ReceiveWithAuthorization` + `MintPermit`) into **1 `Multicall3` transaction** on Base (`8453`) with Base Builder Code `bc_ea68lz8s`, returning structured JSON or CSV `#` links while preserving `creator = partnerWallet` for `0.25%` lifetime referral attribution. Takes the same optional `idempotencyKey`. A slip that the receipt did not show is listed under `unmatched`; its key stays with the server.

### Retries and held links (`cryptoslip_pay_human`, `cryptoslip_batch_payout`)
The key of every payout slip is saved atomically alongside the policy spend record (`policySpends`) in the server's pre-send state write before anything is sent, and kept until its link has reached you and for 24 hours after (30 days when Base did not show the slip). Two servers should not share one state file; if they do, neither drops the other's payout keys or 24-hour spend history. If a payout call times out, is cancelled, or fails with `PAYOUT_INCOMPLETE` or `PAYOUT_UNMATCHED`, **call it again with exactly the same arguments (and the same `idempotencyKey`, if you gave one)**: you get the first payout's links with `replayed: true`, and nothing is paid twice or double-counted against policy limits. If the answer is `PAYOUT_PENDING`, the first payout may still land: wait until the time it names, then call again. Never change the amount or the recipient to "try again": that is a new payout. Without an `idempotencyKey`, the same arguments after a delivered answer pay again.

### 4. `cryptoslip_pay_x402_or_merchant` `[Writes on-chain]`
Pays an HTTP `402` API endpoint, `withCryptoSlip()` tollbooth, or merchant wallet (`0x...` or `#startapp=pos_<address>`) from the active PocketSlip via `splitAndPay`:
- Enforces `BoundedAgentPolicy` spend cap, sliding-window rate limit, and `assertSafeDestination`.
- Retains remaining change inside a rotated `1:1` shielded child slip so the agent's balance stays private.

### 5. `cryptoslip_verify_or_export_receipt` `[Read-only]`
Verifies an inbound `PaymentReceiptBundleV1` on Base Mainnet in a single RPC check (`verifyPaymentReceiptOnChain`), or exports a signed receipt bundle (`JSON`, `CSV`, or self-contained printable HTML) proving exact settlement. Exported receipts keep their full transaction hash and any caller-supplied 64-hex order reference intact across JSON, CSV, and HTML; pending or failed tool errors (`SPLIT_CONFIRMATION_PENDING`, `PAYOUT_INCOMPLETE`, `PaymasterPendingError`, reverts, timeouts) also return the public `txHash` or `userOpHash` to look up on Base while keeping all private keys and unrelated claim secrets redacted.

### 6. `cryptoslip_reclaim_unclaimed` `[Writes on-chain]` *(or `[Read-only]` with `scanOnly: true`)*
Executes a `0%`-fee `refundSlipDirect` on Base to recover funds from an unclaimed revocable DM slip (`cancelLockedUntil == 0` and `nonces == 0`), including held revocable payout slips found by claim signer. Accepts optional `to` (pinned strictly to `CRYPTOSLIP_BENEFICIARY_ADDRESS` when set, throwing `BENEFICIARY_LOCKED` on any foreign destination) and forwards recovered funds at `0%` protocol fee via atomic Circle Paymaster / EIP-7702 batch or sequential transfer.

### 7. `cryptoslip_withdraw_referrals` `[Writes on-chain]`
Reads and withdraws accumulated `0.25%` (`50/50` protocol fee share) lifetime `referralCredits` earned in `USDC`, `cbBTC`, `ETH`, or `NARA` on `CryptoSlipVaultV32`. Enforces `CRYPTOSLIP_BENEFICIARY_ADDRESS` (`BENEFICIARY_LOCKED`) before sending any transaction if a mismatched `to` is supplied.

### 8. `cryptoslip_create_claim_bounty` `[Writes on-chain]`
Creates a revocable (`cancelLockedUntil = 0`) claim bounty slip while keeping its claim secret strictly inside local `0600` `pocket-state.json` (`pendingBounties[]`, never returned in LLM output). Returns only a public `?slipId=<id>&vault=<v>` verification URL.

### 9. `cryptoslip_settle_claim_bounty` `[Writes on-chain]`
Settles an open local claim bounty by paying a verified contributor `0x` address directly on Base (`action: "pay_address"` — the `#` secret never enters model context), releasing the private DM claim link on explicit request (`action: "release_link"`), or reclaiming unfulfilled funds at `0%` fee (`action: "reclaim"`, honoring `CRYPTOSLIP_BENEFICIARY_ADDRESS`).

### 10. `cryptoslip_compound_referrals` `[Writes on-chain]`
Converts eligible accumulated `referralCredits` at `0%` fee directly into active tracked PocketSlip budget(s) via `claimReferralAsSlip`, honoring `BoundedAgentPolicy` rate limits and `CRYPTOSLIP_DISABLE_AUTO_CONSOLIDATE=1`.

---

## Agent Operating Rules

1. **Never paste raw `#k` URLs into public timelines.** When `cryptoslip_pay_human` generates an open `#` link, send it only inside a direct message to the intended recipient, or use `mode: "code"` (`12-char scrypt` code) for two-step verification.
2. **Respect `BoundedAgentPolicy` refusals.** If a tool call throws a policy cap, rate-limit, `BENEFICIARY_LOCKED`, or blocked-destination error, halt and ask the human operator rather than retrying in a loop.
   A payout that timed out or failed after its send is the exception: repeat it once with the same arguments, as "Retries and held links" says.
3. **Verify inbound payments on-chain.** Before fulfilling a paid request for another agent or user, call `cryptoslip_verify_or_export_receipt` to confirm Base Mainnet settlement finality.
