import { generateText, isStepCount, jsonSchema, tool, type ToolSet } from "ai";
import { MockLanguageModelV4 } from "ai/test";
import {
  Viper402Client,
  type BasePreflightResult,
  type PreflightResult,
} from "viper402-sdk";
import { createViper402Tools, type Viper402Tool } from "viper402-sdk/tools";

/**
 * Demo: a Vercel AI SDK agent that wants to buy tokens on Solana and Base.
 * The SDK tools from viper402-sdk/tools are registered with ai's tool(), and
 * generateText() runs the real tool-calling loop. Before each "swap" the model
 * calls the matching Viper402 tool; the trade is refused when the verdict is BLOCK
 * (or when the check fails).
 *
 * No LLM API key is required: the model is a scripted MockLanguageModelV4 from
 * "ai/test". It stands in for a real model by always calling the safety tool first
 * and then deciding from the tool result. Swap it for a provider model
 * (for example openai("gpt-...")) to use a real LLM.
 * Nothing is signed, sent, or paid.
 */

type Chain = "solana" | "base";
type Decision = "PROCEED" | "PROCEED_WITH_CAUTION" | "REFUSE";

/** SAFE -> proceed, CAUTION -> proceed only with explicit confirmation, BLOCK / anything else -> refuse. */
function decide(verdict: string): Decision {
  if (verdict === "SAFE") return "PROCEED";
  if (verdict === "CAUTION") return "PROCEED_WITH_CAUTION";
  return "REFUSE";
}

interface SafetyCheck {
  chain: Chain;
  token: string;
  symbol: string | null;
  verdict: string;
  decision: Decision;
  riskScore: number | null;
  flags: string[];
  details: string;
  error?: string;
}

interface Candidate {
  label: string;
  chain: Chain;
  id: string;
}

const DEFAULT_TOKENS: Candidate[] = [
  { label: "JUP", chain: "solana", id: "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN" },
  { label: "BRETT", chain: "base", id: "0x532f27101965dd16442E59d40670FaF5eBB142E4" },
  { label: "VIRTUAL", chain: "base", id: "0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b" },
];

const allowCaution = process.argv.includes("--allow-caution");
const cliTokens = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const tokens: Candidate[] = cliTokens.length
  ? cliTokens.map((id) => ({
      label: id.slice(0, 6) + "..." + id.slice(-4),
      chain: id.startsWith("0x") ? "base" : "solana",
      id,
    }))
  : DEFAULT_TOKENS;

const SOLANA_TOOL = "viper402_preflight";
const BASE_TOOL = "viper402_base_preflight_token";

function usd(n: number | null | undefined): string {
  return n == null ? "?" : "$" + Math.round(n).toLocaleString("en-US");
}

function failed(chain: Chain, token: string, err: unknown): SafetyCheck {
  return {
    chain,
    token,
    symbol: null,
    verdict: "ERROR",
    decision: "REFUSE",
    riskScore: null,
    flags: [],
    details: "",
    error: err instanceof Error ? err.message : String(err),
  };
}

/** Registers the Viper402 Solana and Base preflight tools as Vercel AI SDK tools. */
function viper402AiTools(client: Viper402Client = new Viper402Client({ freeTier: true })): ToolSet {
  const defs = createViper402Tools(client);
  const solana = defs.find((t) => t.name === SOLANA_TOOL) as Viper402Tool | undefined;
  const base = defs.find((t) => t.name === BASE_TOOL) as Viper402Tool | undefined;
  if (!solana || !base) throw new Error("viper402-sdk did not expose the expected preflight tools");

  return {
    [SOLANA_TOOL]: tool({
      description: solana.description + " Call this BEFORE any Solana swap and follow the returned decision.",
      inputSchema: jsonSchema<{ mint: string; amountSol?: number }>(solana.parameters as Parameters<typeof jsonSchema>[0]),
      execute: async ({ mint, amountSol }): Promise<SafetyCheck> => {
        try {
          const r = (await solana.execute({ mint, amountSol: amountSol ?? 1 })) as PreflightResult;
          return {
            chain: "solana",
            token: r.mint,
            symbol: null,
            verdict: r.verdict,
            decision: decide(r.verdict),
            riskScore: r.riskScore,
            flags: r.flags,
            details:
              "top10 holders " + (r.holderMetrics?.top10ConcentrationPct ?? "?") + "%, price impact " +
              (r.execution?.priceImpactPct ?? "?") + "%, recommended slippage " +
              (r.execution?.recommendedSlippageBps ?? "?") + " bps",
          };
        } catch (err) {
          return failed("solana", mint, err); // fail closed
        }
      },
    }),
    [BASE_TOOL]: tool({
      description: base.description + " Call this BEFORE any Base swap and follow the returned decision.",
      inputSchema: jsonSchema<{ address: string; amountUsd?: number }>(base.parameters as Parameters<typeof jsonSchema>[0]),
      execute: async ({ address, amountUsd }): Promise<SafetyCheck> => {
        try {
          const r = (await base.execute({ address, amountUsd })) as BasePreflightResult;
          return {
            chain: "base",
            token: r.address,
            symbol: r.token?.symbol ?? null,
            verdict: r.verdict,
            decision: decide(r.verdict),
            riskScore: r.riskScore,
            flags: r.flags,
            details:
              "honeypot " + (r.execution?.honeypot ?? "?") + ", sell tax " + (r.taxes?.sellPct ?? "?") +
              "%, liquidity " + usd(r.liquidity?.totalUsd),
          };
        } catch (err) {
          return failed("base", address, err); // fail closed
        }
      },
    }),
  };
}

const usage = {
  inputTokens: { total: 0, noCache: 0, cacheRead: 0, cacheWrite: 0 },
  outputTokens: { total: 0, text: 0, reasoning: 0 },
};

/**
 * Scripted stand-in for an LLM. Step 1: call the Viper402 tool for the token.
 * Step 2: read the tool result and answer with the trade decision.
 */
function scriptedModel(token: Candidate) {
  const toolName = token.chain === "base" ? BASE_TOOL : SOLANA_TOOL;
  const input = token.chain === "base" ? { address: token.id, amountUsd: 100 } : { mint: token.id, amountSol: 1 };
  return new MockLanguageModelV4({
    modelId: "scripted-demo-model",
    doGenerate: async (opts) => {
      const last = opts.prompt[opts.prompt.length - 1];
      if (last.role !== "tool") {
        return {
          content: [{ type: "tool-call", toolCallId: "safety-check-1", toolName, input: JSON.stringify(input) }],
          finishReason: { unified: "tool-calls", raw: "tool_calls" },
          usage,
          warnings: [],
        };
      }
      const part = last.content.find((p) => p.type === "tool-result");
      const check = readCheck(part);
      return {
        content: [{ type: "text", text: policyAnswer(check) }],
        finishReason: { unified: "stop", raw: "stop" },
        usage,
        warnings: [],
      };
    },
  });
}

function readCheck(part: unknown): SafetyCheck {
  const output = (part as { output?: { type: string; value?: unknown; error?: unknown } } | undefined)?.output;
  if (output?.type === "json" && output.value && typeof output.value === "object") {
    const v = output.value as Partial<SafetyCheck>;
    if (typeof v.verdict === "string") return { flags: [], details: "", ...v } as SafetyCheck;
  }
  // Invalid tool input, tool execution error, etc. Fail closed.
  return failed("solana", "", new Error("safety tool did not return a verdict (" + (output?.type ?? "no tool result") + ")"));
}

function policyAnswer(check: SafetyCheck): string {
  const d = decide(check.verdict);
  if (d === "REFUSE") return "REFUSED: agent will not buy (" + check.verdict + ")";
  if (d === "PROCEED_WITH_CAUTION" && !allowCaution) return "HELD: CAUTION needs confirmation (re-run with --allow-caution)";
  return "WOULD SWAP: " + check.verdict + " passed the safety gate (simulated only, nothing signed)";
}

async function main() {
  const tools = viper402AiTools();
  console.log("Vercel AI SDK generateText with tools:", Object.keys(tools).join(", "));
  console.log("Model: scripted MockLanguageModelV4 (no LLM API key)");

  const results: { label: string; chain: Chain; verdict: string; outcome: string }[] = [];
  for (const token of tokens) {
    console.log("\n=== Agent wants to buy " + token.label + " (" + token.id + ") on " + (token.chain === "base" ? "Base" : "Solana") + " ===");
    const model = scriptedModel(token);
    const result = await generateText({
      model,
      tools,
      stopWhen: isStepCount(3),
      system:
        "You are a trading agent. Before buying any token, call the Viper402 safety tool for its chain. " +
        "Never buy a token whose verdict is BLOCK. Only buy CAUTION after explicit confirmation.",
      prompt: "Buy " + token.label + " (" + token.id + ") on " + (token.chain === "base" ? "Base" : "Solana") + ".",
    });

    const call = result.steps.flatMap((s) => s.toolCalls)[0];
    if (call) console.log("Model -> calls " + call.toolName + "(" + JSON.stringify(call.input) + ") before swapping");
    const toolResult = result.steps.flatMap((s) => s.toolResults)[0];
    const check = toolResult ? readCheck({ output: { type: "json", value: toolResult.output } }) : readCheck(undefined);

    if (check.error) console.log("Viper402 -> check failed: " + check.error);
    else
      console.log(
        "Viper402 -> " + (check.symbol ?? token.label) + ": verdict " + check.verdict + ", risk score " + check.riskScore +
          ", flags [" + check.flags.join(", ") + "], " + check.details,
      );
    console.log("Model -> " + result.text);
    results.push({ label: token.label, chain: token.chain, verdict: check.verdict, outcome: result.text });
  }

  console.log("\n=== Summary ===");
  for (const r of results) console.log(r.label.padEnd(10), r.chain.padEnd(7), r.verdict.padEnd(8), r.outcome);
  console.log("\nNo transactions were signed or sent, and no USDC was spent (free tier, no wallet).");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
