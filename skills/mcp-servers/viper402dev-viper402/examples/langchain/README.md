# Viper402 + LangChain

A runnable example that registers [Viper402](https://viper402.dev)'s Solana and Base pre-trade safety
checks as [LangChain](https://docs.langchain.com) `DynamicStructuredTool`s and runs them inside a
`createAgent()` agent. It shows an agent that checks each token before buying and refuses to proceed
when the verdict is `BLOCK`.

It runs against the live API on the free tier. It needs no wallet, no LLM API key, and spends no USDC.

## What it does

1. Wraps two tools from `viper402-sdk/tools` as `DynamicStructuredTool`s, using the tool's JSON Schema
   as the LangChain `schema` (as shown in the `viper402-sdk` README):
   - `viper402_preflight` calls `POST /v1/preflight` for a Solana mint.
   - `viper402_base_preflight_token` calls `POST /v1/base/preflight` for a Base ERC-20.
2. For each token the agent wants to buy, `createAgent()` runs the normal agent loop: the model calls
   the safety tool, and the tool result comes back as a `ToolMessage`.
3. The example reads that `ToolMessage` and applies this policy:

| Verdict | Agent behavior |
| --- | --- |
| `SAFE` | proceeds (the swap is simulated only) |
| `CAUTION` | holds until confirmed; `--allow-caution` stands in for that confirmation |
| `BLOCK` | refuses to buy |
| `ERROR` (check failed or bad address) | refuses to buy (fail closed) |

## No LLM API key: fake tool-calling model

The chat model is LangChain's `FakeToolCallingModel`. It stands in for a real LLM: its first turn calls
the Viper402 tool for the token's chain, and its second turn ends the loop. The tool execution, schema
validation, and agent loop are the real LangChain ones. The fake model's final text just echoes the
conversation, so the trade decision is applied to the tool result by the policy in `src/index.ts`.
To use a real model, pass a real chat model (for example through `initChatModel`) and let it follow the
system prompt, which tells it never to buy `BLOCK` tokens.

## Requirements

- Node.js 20 or newer
- Internet access to `https://api.viper402.dev`

## Install and run

```bash
cd examples/langchain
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
LangChain createAgent with tools: viper402_preflight, viper402_base_preflight_token
Model: FakeToolCallingModel (no LLM API key)

=== Agent wants to buy AR7p...UP3Q (AR7pbWyfRg22TDKrmzLkuDUxLk5HMSfJEZdc2vXGUP3Q) on Solana ===
Model -> calls viper402_preflight({"mint":"AR7pbWyfRg22TDKrmzLkuDUxLk5HMSfJEZdc2vXGUP3Q","amountSol":1}) before swapping
Viper402 -> AR7p...UP3Q: verdict SAFE, risk score 12, flags [MINT_REVOKED, FREEZE_REVOKED, TOKEN_2022, METADATA_IMMUTABLE, LP_VAULTS_EXCLUDED, TOP10_CONCENTRATION_ELEVATED], top10 holders 47.39%, price impact 0%, recommended slippage 50 bps
Agent -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== Agent wants to buy BRETT (0x532f27101965dd16442E59d40670FaF5eBB142E4) on Base ===
Model -> calls viper402_base_preflight_token({"address":"0x532f27101965dd16442E59d40670FaF5eBB142E4","amountUsd":100}) before swapping
Viper402 -> BRETT: verdict SAFE, risk score 0, flags [], honeypot false, sell tax 0%, liquidity $877,789
Agent -> WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)

=== Agent wants to buy VIRTUAL (0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b) on Base ===
Model -> calls viper402_base_preflight_token({"address":"0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b","amountUsd":100}) before swapping
Viper402 -> VIRTUAL: verdict BLOCK, risk score 100, flags [OWNER_CAN_CHANGE_BALANCE, MINTABLE, HIDDEN_OWNER], honeypot false, sell tax 0%, liquidity $4,722,569
Agent -> REFUSED: agent will not buy (BLOCK)

=== Summary ===
AR7p...UP3Q            solana  SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
BRETT                  base    SAFE     WOULD SWAP: SAFE passed the safety gate (simulated only, nothing signed)
VIRTUAL                base    BLOCK    REFUSED: agent will not buy (BLOCK)

No transactions were signed or sent, and no USDC was spent (free tier, no wallet).
```

Malformed input fails the tool's schema before any API call and is refused, for example
`npm start -- 0x1234`:

```text
Viper402 -> check failed: safety tool did not return a verdict: tool input did not match the expected schema (...)
Agent -> REFUSED: agent will not buy (ERROR)
```

## Free tier vs paid x402

The SDK client is created with `{ freeTier: true }`, which sends `X-Viper402-Free-Tier: 1`.
The free tier allows 15 calls per day per IP. Each default run uses 3 calls. For production,
pass a payment-wrapped fetch (for example `wrapFetchWithPayment` from `@x402/fetch`) to
`Viper402Client`, which pays per call in USDC. This example never does that.

## Notes and limitations

- `FakeToolCallingModel` is a LangChain testing utility; it is used here only to avoid needing an LLM API key.
- `createAgent()` typings did not accept these `DynamicStructuredTool` instances directly (a structural
  type mismatch between `@langchain/core` tool types), so the tools are passed with a type cast. This is
  type-level only; the tools run normally.
- LangChain reports invalid tool input as an error `ToolMessage` that includes a stack trace. The example
  detects `status: "error"` and prints only the first line.
- The swaps are simulated in text only. The example does not build, sign, or send transactions.

## Files

- `src/index.ts`: Viper402 LangChain tools, the fake model, the agent loop, and the policy
- `sample-output.txt`: output of a live run
