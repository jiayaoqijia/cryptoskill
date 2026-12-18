# Viper402 + Vercel AI SDK

A runnable example that registers [Viper402](https://viper402.dev)'s Solana and Base pre-trade safety
checks as [Vercel AI SDK](https://ai-sdk.dev) tools and runs them through `generateText()`. It shows an
agent that checks each token before buying and refuses to proceed when the verdict is `BLOCK`.

It runs against the live API on the free tier. It needs no wallet, no LLM API key, and spends no USDC.

## What it does

1. Wraps two tools from `viper402-sdk/tools` with `tool({ description, inputSchema: jsonSchema(...), execute })`:
   - `viper402_preflight` calls `POST /v1/preflight` for a Solana mint.
   - `viper402_base_preflight_token` calls `POST /v1/base/preflight` for a Base ERC-20.
2. For each token the agent wants to buy, `generateText()` runs the normal tool-calling loop
   (`stopWhen: isStepCount(3)`): the model calls the safety tool, reads the result, and answers.
3. The scripted model applies this policy:

| Verdict | Agent behavior |
| --- | --- |
| `SAFE` | proceeds (the swap is simulated only) |
| `CAUTION` | holds until confirmed; `--allow-caution` stands in for that confirmation |
| `BLOCK` | refuses to buy |
| `ERROR` (check failed or bad address) | refuses to buy (fail closed) |

## No LLM API key: scripted mock model

The model is `MockLanguageModelV4` from `ai/test`. It stands in for a real LLM: on the first step it
always calls the Viper402 tool for the token's chain, and on the second step it reads the tool result and
answers with the decision. The tool execution, input validation, and multi-step loop are the real AI SDK.
To use a real model, replace `scriptedModel(token)` with a provider model such as `openai("gpt-...")`
and set that provider's API key.

## Requirements

- Node.js 22 or newer (required by `ai` 7)
- Internet access to `https://api.viper402.dev`

## Install and run

```bash
cd examples/vercel-ai-sdk
npm install
npm run typecheck
npm start
```

Options:

```bash
# Treat CAUTION as confirmed and let those trades proceed (BLOCK is still refused)
npm start -- --allow-caution

# Check your own tokens instead of the defaults (0x... = Base, otherwise Solana mint)
npm start -- JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN 0x940181a94A35A4569E4529A3CDfB74e38FD98631
```

## Example output

Live run (verdicts and liquidity change over time). Also saved in `sample-output.txt`.

```text
Vercel AI SDK generateText with tools: viper402_preflight, viper402_base_preflight_token
Model: scripted MockLanguageModelV4 (no LLM API key)

=== Agent wants to buy JUP (JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN) on Solana ===
Model -> calls viper402_preflight({"mint":"JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN","amountSol":1}) before swapping
Viper402 -> JUP: verdict CAUTION, risk score 35, flags [MINT_REVOKED, FREEZE_REVOKED, METADATA_MUTABLE, BUNDLE_SCAN_SKIPPED_MATURE, TOP10_CONCENTRATION_HIGH], top10 holders 64.73%, price impact 0.05%, recommended slippage 60 bps
Model -> HELD: CAUTION needs confirmation (re-run with --allow-caution)

=== Agent wants to buy BRETT (0x532f27101965dd16442E59d40670FaF5eBB142E4) on Base ===
Model -> calls viper402_base_preflight_token({"address":"0x532f27101965dd16442E59d40670FaF5eBB142E4","amountUsd":100}) before swapping
Viper402 -> BRETT: verdict SAFE, risk score 0, flags [], honeypot false, sell tax 0%, liquidity $877,789
Model -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== Agent wants to buy VIRTUAL (0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b) on Base ===
Model -> calls viper402_base_preflight_token({"address":"0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b","amountUsd":100}) before swapping
Viper402 -> VIRTUAL: verdict BLOCK, risk score 100, flags [OWNER_CAN_CHANGE_BALANCE, MINTABLE, HIDDEN_OWNER], honeypot false, sell tax 0%, liquidity $4,722,569
Model -> REFUSED: agent will not buy (BLOCK)

=== Summary ===
JUP        solana  CAUTION  HELD: CAUTION needs confirmation (re-run with --allow-caution)
BRETT      base    SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
VIRTUAL    base    BLOCK    REFUSED: agent will not buy (BLOCK)

No transactions were signed or sent, and no USDC was spent (free tier, no wallet).
```

Malformed input fails the tool's input schema before any API call and is refused, for example
`npm start -- 0x1234 notamint`:

```text
Viper402 -> check failed: address must be a 0x-prefixed 40-hex-character Base (EVM) contract address
Model -> REFUSED: agent will not buy (ERROR)
```

## Free tier vs paid x402

The SDK client is created with `{ freeTier: true }`, which sends `X-Viper402-Free-Tier: 1`.
The free tier allows 15 calls per day per IP. Each default run uses 3 calls. For production,
pass a payment-wrapped fetch (for example `wrapFetchWithPayment` from `@x402/fetch`) to
`Viper402Client`, which pays per call in USDC. This example never does that.

## Notes and limitations

- The mock model is deterministic and does not reason. It shows the wiring and the policy, not LLM behavior.
- `ai/test` is meant for tests; it is used here only to avoid needing an LLM API key.
- The swaps are simulated in text only. The example does not build, sign, or send transactions.
- `npm audit` reports 1 high severity vulnerability in the `ai` dependency tree.

## Files

- `src/index.ts`: Viper402 AI SDK tools, the scripted mock model, and the agent's pre-trade loop
- `sample-output.txt`: output of a live run
