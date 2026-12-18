# Viper402 + Coinbase AgentKit on Base

A runnable example that registers [Viper402](https://viper402.dev)'s Base pre-trade safety check
(`POST /v1/base/preflight`) as a [Coinbase AgentKit](https://www.coinbase.com/developer-platform/products/agentkit)
action. It then shows an agent that checks each Base token before buying and refuses to proceed
when the verdict is `BLOCK`.

It runs against the live API on the free tier. It needs no wallet private key, no CDP keys,
no LLM API key, and spends no USDC.

## What it does

1. Builds an `AgentKit` instance on Base mainnet with a read-only wallet provider (see below).
2. Registers `viper402_base_preflight_token` through AgentKit's `customActionProvider`. The action
   reuses the tool name and description from `viper402-sdk/tools` and calls
   `client.basePreflight({ address })` with the free-tier header `X-Viper402-Free-Tier: 1`.
3. For each token the agent wants to buy (BRETT, AERO, VIRTUAL by default), it invokes that
   AgentKit action and applies this policy:

   | Verdict | Agent behavior |
   | --- | --- |
   | `SAFE` | proceeds (the swap is simulated only) |
   | `CAUTION` | holds until confirmed; `--allow-caution` stands in for that confirmation |
   | `BLOCK` | refuses to buy |
   | `ERROR` (check failed or bad address) | refuses to buy (fail closed) |

No LLM is used. The loop in `src/index.ts` plays the agent's tool-calling role and invokes the
AgentKit actions the same way a framework adapter (LangChain, Vercel AI SDK, ...) would.

## Requirements

- Node.js 20 or newer
- Internet access to `https://api.viper402.dev`

## Install and run

```bash
cd examples/coinbase-agentkit
npm install
npm run typecheck
npm start
```

Options:

```bash
# Treat CAUTION as confirmed and let those trades proceed (BLOCK is still refused)
npm start -- --allow-caution

# Check your own Base token addresses instead of the defaults
npm start -- 0x532f27101965dd16442E59d40670FaF5eBB142E4 0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b
```

## Example output

Live run (verdicts and liquidity change over time):

```text
AgentKit ready on {"protocolFamily":"evm","networkId":"base-mainnet","chainId":"8453"} with wallet: read-only-base-demo
Registered actions: CustomActionProvider_viper402_base_preflight_token

=== Agent wants to buy BRETT (0x532f27101965dd16442E59d40670FaF5eBB142E4) on Base ===
Agent -> calls CustomActionProvider_viper402_base_preflight_token before swapping
Viper402 -> BRETT: verdict SAFE, risk score 0, flags [], honeypot false, sell tax 0%, liquidity $1,246,853
Agent -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== Agent wants to buy AERO (0x940181a94A35A4569E4529A3CDfB74e38FD98631) on Base ===
Agent -> calls CustomActionProvider_viper402_base_preflight_token before swapping
Viper402 -> AERO: verdict CAUTION, risk score 25, flags [MINTABLE], honeypot false, sell tax 0%, liquidity $5,434,849
Agent -> HELD: CAUTION needs confirmation (re-run with --allow-caution)

=== Agent wants to buy VIRTUAL (0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b) on Base ===
Agent -> calls CustomActionProvider_viper402_base_preflight_token before swapping
Viper402 -> VIRTUAL: verdict BLOCK, risk score 100, flags [OWNER_CAN_CHANGE_BALANCE, MINTABLE, HIDDEN_OWNER], honeypot false, sell tax 0%, liquidity $1,388,818
Agent -> REFUSED: agent will not buy (BLOCK)

=== Summary ===
BRETT      SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
AERO       CAUTION  HELD: CAUTION needs confirmation (re-run with --allow-caution)
VIRTUAL    BLOCK    REFUSED: agent will not buy (BLOCK)

No transactions were signed or sent, and no USDC was spent (free tier, read-only wallet).
```

AgentKit prefixes custom action names with the provider class, so the action shows up as
`CustomActionProvider_viper402_base_preflight_token`.

## Why no wallet private key is needed

`AgentKit.from()` always needs a wallet provider. If you pass none, it requires CDP API keys
(`cdpApiKeyId`, `cdpApiKeySecret`, `cdpWalletSecret`). The Viper402 check is a read-only HTTP
call that never signs or sends anything, so `src/readOnlyBaseWallet.ts` provides a
`ReadOnlyBaseWalletProvider`. It reports Base mainnet, holds no key, and throws if anything
asks it to transfer. To let the agent execute the trades this check approves, replace it with a
real provider such as `CdpEvmWalletProvider` or `ViemWalletProvider` configured for Base.

## Free tier vs paid x402

The SDK client is created with `{ freeTier: true }`, which sends `X-Viper402-Free-Tier: 1`.
The free tier allows 15 calls per day per IP. Each default run uses 3 calls. For production,
pass a payment-wrapped fetch (for example `wrapFetchWithPayment` from `@x402/fetch`) to
`Viper402Client`, which pays $0.01 per Base preflight in USDC. This example never does that.

## Notes and limitations

- `@coinbase/agentkit` 0.10.4 sends a usage-analytics event to `cca-lite.coinbase.com` on every
  action call and does not catch failures. That endpoint currently returns HTTP 400, and the
  unhandled rejection crashes Node. `src/suppressAgentKitAnalytics.ts` answers only that
  analytics request locally and passes every other request through unchanged.
- A `bigint` native-bindings warning from AgentKit's dependencies is harmless; the pure JS fallback is used.
- The swaps are simulated in text only. The example does not build, sign, or send transactions.

## Files

- `src/index.ts`: sets up AgentKit and runs the agent's pre-trade loop and policy
- `src/viper402Provider.ts`: the Viper402 Base preflight AgentKit action provider
- `src/readOnlyBaseWallet.ts`: keyless Base wallet provider
- `src/suppressAgentKitAnalytics.ts`: workaround for the AgentKit analytics crash
