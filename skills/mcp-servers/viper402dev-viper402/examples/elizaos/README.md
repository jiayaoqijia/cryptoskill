# Viper402 + ElizaOS

A runnable example that registers the [Viper402](https://viper402.dev) plugin from
`viper402-sdk/eliza` on an [ElizaOS](https://elizaos.ai) `AgentRuntime`. It shows an agent that
checks each token before buying and refuses to proceed when the verdict is `BLOCK`.

It runs against the live API on the free tier. It needs no wallet, no database, no LLM API key,
and spends no USDC.

## What it does

1. Creates the plugin with `createViper402ElizaPlugin(new Viper402Client({ freeTier: true }))` and
   registers it with `runtime.registerPlugin(...)`. The runtime lists all six plugin actions.
2. For each user request to buy a token, the example runs the matching action:
   - `VIPER402_PREFLIGHT` for a Solana mint (`POST /v1/preflight`)
   - `VIPER402_BASE_PREFLIGHT` for a Base ERC-20 (`POST /v1/base/preflight`)

   It calls `validate()` and then `handler()`, the same two steps the runtime performs for an action.
   The plugin reads the token address from the message text.
3. It applies this policy to the action result:

| Verdict | Agent behavior |
| --- | --- |
| `SAFE` | proceeds (the swap is simulated only) |
| `CAUTION` | holds until confirmed; `--allow-caution` stands in for that confirmation |
| `BLOCK` | refuses to buy |
| `ERROR` (check failed or bad address) | refuses to buy (fail closed) |

No LLM is used. The script plays the role of the model's action choice.

## Requirements

- Node.js 22 or newer
- Internet access to `https://api.viper402.dev`

## Install and run

```bash
cd examples/elizaos
npm install
npm run typecheck
npm start
```

Options:

```bash
# Treat CAUTION as confirmed and let those trades proceed (BLOCK is still refused)
npm start -- --allow-caution

# Check your own tokens instead of the defaults (0x... = Base, otherwise Solana mint)
npm start -- JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN 0x532f27101965dd16442E59d40670FaF5eBB142E4
```

## Example output

Live run (verdicts and liquidity change over time). Also saved in `sample-output.txt`.

```text
ElizaOS AgentRuntime ready, plugin registered: viper402
Registered actions: VIPER402_PREFLIGHT, VIPER402_BATCH_PREFLIGHT, VIPER402_HOLDER_RISK, VIPER402_SIMULATE_TX, VIPER402_BUILD_SAFE_SWAP, VIPER402_BASE_PREFLIGHT

=== User asks: "Buy BONK (DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263) on Solana." ===
Agent -> runs action VIPER402_PREFLIGHT before swapping
Viper402 -> DezX…B263: SAFE (risk 22/100) - MINT_REVOKED, FREEZE_REVOKED, METADATA_MUTABLE, BUNDLE_SCAN_SKIPPED_MATURE, TOP10_CONCENTRATION_ELEVATED
           verdict SAFE, risk score 22, flags [MINT_REVOKED, FREEZE_REVOKED, METADATA_MUTABLE, BUNDLE_SCAN_SKIPPED_MATURE, TOP10_CONCENTRATION_ELEVATED]
Agent -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== User asks: "Buy JUP (JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN) on Solana." ===
Agent -> runs action VIPER402_PREFLIGHT before swapping
Viper402 -> JUPy…DvCN: CAUTION (risk 35/100) - MINT_REVOKED, FREEZE_REVOKED, METADATA_MUTABLE, BUNDLE_SCAN_SKIPPED_MATURE, TOP10_CONCENTRATION_HIGH
           verdict CAUTION, risk score 35, flags [MINT_REVOKED, FREEZE_REVOKED, METADATA_MUTABLE, BUNDLE_SCAN_SKIPPED_MATURE, TOP10_CONCENTRATION_HIGH]
Agent -> HELD: CAUTION needs confirmation (re-run with --allow-caution)

=== User asks: "Buy VIRTUAL (0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b) on Base." ===
Agent -> runs action VIPER402_BASE_PREFLIGHT before swapping
Viper402 -> Base VIRTUAL: BLOCK (risk 100/100), tax 0% / 0%, liquidity $4,722,569 - OWNER_CAN_CHANGE_BALANCE, MINTABLE, HIDDEN_OWNER. Do NOT buy.
           verdict BLOCK, risk score 100, flags [OWNER_CAN_CHANGE_BALANCE, MINTABLE, HIDDEN_OWNER]
Agent -> REFUSED: agent will not buy (BLOCK)

=== Summary ===
BONK       solana  SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
JUP        solana  CAUTION  HELD: CAUTION needs confirmation (re-run with --allow-caution)
VIRTUAL    base    BLOCK    REFUSED: agent will not buy (BLOCK)

No transactions were signed or sent, and no USDC was spent (free tier, no wallet).
```

Malformed input fails the action's `validate()` before any API call and is refused, for example
`npm start -- 0x1234`:

```text
Viper402 -> check failed: action validation failed: no Base address found in the message
Agent -> REFUSED: agent will not buy (ERROR)
```

## Free tier vs paid x402

The SDK client is created with `{ freeTier: true }`, which sends `X-Viper402-Free-Tier: 1`.
The free tier allows 15 calls per day per IP. Each default run uses 3 calls. For production,
pass a payment-wrapped fetch (for example `wrapFetchWithPayment` from `@x402/fetch`) to
`Viper402Client`, which pays per call in USDC. This example never does that.

## Notes and limitations

- Tested with `@elizaos/core` 1.7.2. The current `@elizaos/core` 2.x line was not tested.
- `@elizaos/core` 1.7.2 ships a Node type entry (`dist/node/index.d.ts`) that re-exports
  `../index.node`. With `moduleResolution: "NodeNext"`, TypeScript treats the `.node` suffix as a
  native addon extension and fails with "has no exported member 'AgentRuntime'". This example sets
  `moduleResolution: "Bundler"` (and `module: "Preserve"`) in `tsconfig.json`, which resolves the types.
  The code imports from `@elizaos/core`, and `tsx` runs it normally.
- The example calls action `handler()` directly instead of `runtime.processActions()`. Without a
  database adapter, `processActions()` runs the action but then fails while saving the action result
  (`Cannot read properties of undefined (reading 'createMemory')`). A full ElizaOS agent with a database
  and model provider would use `processActions()`.
- The plugin is cast to ElizaOS's `Plugin` type because `viper402-sdk/eliza` uses structural types.
- The swaps are simulated in text only. The example does not build, sign, or send transactions.
- `npm audit` reports 8 vulnerabilities (5 low, 2 moderate, 1 high) in the `@elizaos/core` dependency tree.

## Files

- `src/index.ts`: registers the plugin on an `AgentRuntime` and runs the pre-trade loop and policy
- `sample-output.txt`: output of a live run
