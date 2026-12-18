# Viper402 + Solana Agent Kit

A runnable example that registers [Viper402](https://viper402.dev)'s pre-trade safety checks as a
[Solana Agent Kit](https://github.com/sendaifun/solana-agent-kit) plugin. It then shows an agent that
checks each token before buying and refuses to proceed when the verdict is `BLOCK`.

It runs against the live API on the free tier. It needs no wallet private key, no RPC API key,
no LLM API key, and spends no USDC.

## What it does

1. Builds a `SolanaAgentKit` with a read-only wallet (see below) and loads the `viper402` plugin
   with `.use()`.
2. The plugin (`src/viper402Plugin.ts`) turns two tools from `viper402-sdk/tools` into Solana Agent Kit actions:
   - `VIPER402_PREFLIGHT` calls `POST /v1/preflight` for a Solana mint.
   - `VIPER402_BASE_PREFLIGHT_TOKEN` calls `POST /v1/base/preflight` for a Base ERC-20.
3. For each token the agent wants to buy, it validates the input against the action schema, runs the
   action handler, and applies this policy:

| Verdict | Agent behavior |
| --- | --- |
| `SAFE` | proceeds (the swap is simulated only) |
| `CAUTION` | holds until confirmed; `--allow-caution` stands in for that confirmation |
| `BLOCK` | refuses to buy |
| `ERROR` (check failed or bad address) | refuses to buy (fail closed) |

No LLM is used. The loop in `src/index.ts` plays the agent's action-selection role and calls the
registered actions the way Solana Agent Kit's LangChain / Vercel AI adapters do.

## Requirements

- Node.js 22 or newer (required by `solana-agent-kit`)
- Internet access to `https://api.viper402.dev`

## Install and run

```bash
cd examples/solana-agent-kit
npm install
npm run typecheck
npm start
```

Options:

```bash
# Treat CAUTION as confirmed and let those trades proceed (BLOCK is still refused)
npm start -- --allow-caution

# Check your own tokens instead of the defaults (0x... = Base, otherwise Solana mint)
npm start -- DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 0x532f27101965dd16442E59d40670FaF5eBB142E4
```

## Example output

Live run (verdicts and liquidity change over time). Also saved in `sample-output.txt`.

```text
bigint: Failed to load bindings, pure JS will be used (try npm run rebuild?)
Solana Agent Kit ready with read-only wallet: 11111111111111111111111111111111
Registered actions: VIPER402_PREFLIGHT, VIPER402_BASE_PREFLIGHT_TOKEN

=== Agent wants to buy BONK (DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263) on Solana ===
Agent -> calls VIPER402_PREFLIGHT before swapping
Viper402 -> BONK: verdict SAFE, risk score 22, flags [MINT_REVOKED, FREEZE_REVOKED, METADATA_MUTABLE, BUNDLE_SCAN_SKIPPED_MATURE, TOP10_CONCENTRATION_ELEVATED], top10 holders 40.6%, price impact 0%, recommended slippage 50 bps
Agent -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== Agent wants to buy AR7p...UP3Q (AR7pbWyfRg22TDKrmzLkuDUxLk5HMSfJEZdc2vXGUP3Q) on Solana ===
Agent -> calls VIPER402_PREFLIGHT before swapping
Viper402 -> AR7p...UP3Q: verdict SAFE, risk score 12, flags [MINT_REVOKED, FREEZE_REVOKED, TOKEN_2022, METADATA_IMMUTABLE, LP_VAULTS_EXCLUDED, TOP10_CONCENTRATION_ELEVATED], top10 holders 47.39%, price impact 0%, recommended slippage 50 bps
Agent -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== Agent wants to buy VIRTUAL (Base) (0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b) on Base ===
Agent -> calls VIPER402_BASE_PREFLIGHT_TOKEN before swapping
Viper402 -> VIRTUAL: verdict BLOCK, risk score 100, flags [OWNER_CAN_CHANGE_BALANCE, MINTABLE, HIDDEN_OWNER], honeypot false, sell tax 0%, liquidity $4,722,569
Agent -> REFUSED: agent will not buy (BLOCK)

=== Summary ===
BONK                   solana  SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
AR7p...UP3Q            solana  SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
VIRTUAL (Base)         base    BLOCK    REFUSED: agent will not buy (BLOCK)

No transactions were signed or sent, and no USDC was spent (free tier, read-only wallet).
```

The Solana mint `AR7p...UP3Q` is a recently launched token. About 20 minutes before this run it
returned `BLOCK` (risk 75, `NO_ROUTE`); by the time of this run it had a route and returned `SAFE`.
The `BLOCK` refusal in this run comes from VIRTUAL on Base.

Malformed input is rejected before any API call and refused, for example
`npm start -- 0x1234 notamint`:

```text
Viper402 -> check failed: address must be a 0x-prefixed 40-hex Base ERC-20 contract address
Agent -> REFUSED: agent will not buy (ERROR)
```

## Why no wallet private key is needed

`SolanaAgentKit` always needs a wallet. The Viper402 check is a read-only HTTP call that never signs
or sends anything, so `src/readOnlyWallet.ts` provides a `ReadOnlyWallet`. It uses the default public
key (`11111111111111111111111111111111`), holds no private key, and throws if anything asks it to sign.
The RPC URL passed to `SolanaAgentKit` is the public mainnet endpoint and is not used by this example.
To let the agent execute the trades this check approves, replace the wallet with `KeypairWallet`.

## Free tier vs paid x402

The SDK client is created with `{ freeTier: true }`, which sends `X-Viper402-Free-Tier: 1`.
The free tier allows 15 calls per day per IP. Each default run uses 3 calls. For production,
pass a payment-wrapped fetch (for example `wrapFetchWithPayment` from `@x402/fetch`) to
`Viper402Client`, which pays per call in USDC. This example never does that.

## Notes and limitations

- A `bigint: Failed to load bindings` warning from Solana dependencies is harmless; the pure JS fallback is used.
- The plugin's action handlers catch their own errors and return `verdict: "ERROR"`, because Solana Agent Kit
  turns a thrown handler error into `{ status: "error" }`. Either way the agent refuses the trade.
- The swaps are simulated in text only. The example does not build, sign, or send transactions.
- `npm audit` reports 23 vulnerabilities (6 moderate, 17 high) in Solana Agent Kit's dependency tree. They were not reviewed for this example.

## Files

- `src/index.ts`: sets up Solana Agent Kit and runs the agent's pre-trade loop and policy
- `src/viper402Plugin.ts`: the Viper402 Solana Agent Kit plugin (Solana + Base preflight actions)
- `src/readOnlyWallet.ts`: keyless Solana wallet
- `sample-output.txt`: output of a live run
