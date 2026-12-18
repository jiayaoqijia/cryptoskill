import { DynamicStructuredTool } from "@langchain/core/tools";
import { createAgent, FakeToolCallingModel } from "langchain";
import {
  Viper402Client,
  type BasePreflightResult,
  type PreflightResult,
} from "viper402-sdk";
import { createViper402Tools, type Viper402Tool } from "viper402-sdk/tools";

/**
 * Demo: a LangChain agent that wants to buy tokens on Solana and Base.
 * The SDK tools from viper402-sdk/tools become DynamicStructuredTool instances, and
 * createAgent() runs the real agent loop. Before each "swap" the model calls the
 * matching Viper402 tool; the trade is refused when the verdict is BLOCK
 * (or when the check fails).
 *
 * No LLM API key is required: the chat model is LangChain's FakeToolCallingModel.
 * It stands in for a real model by calling the safety tool first; the trade decision
 * is then applied to the tool result by the policy below. Swap it for a real chat
 * model (for example via initChatModel) in production.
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
  { label: "AR7p...UP3Q", chain: "solana", id: "AR7pbWyfRg22TDKrmzLkuDUxLk5HMSfJEZdc2vXGUP3Q" },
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

/** LangChain tools built from the framework-neutral viper402-sdk/tools definitions. */
function viper402LangChainTools(client: Viper402Client = new Viper402Client({ freeTier: true })) {
  const defs = createViper402Tools(client);
  const solana = defs.find((t) => t.name === SOLANA_TOOL) as Viper402Tool | undefined;
  const base = defs.find((t) => t.name === BASE_TOOL) as Viper402Tool | undefined;
  if (!solana || !base) throw new Error("viper402-sdk did not expose the expected preflight tools");

  return [
    new DynamicStructuredTool({
      name: SOLANA_TOOL,
      description: solana.description + " Call this BEFORE any Solana swap and follow the returned decision.",
      schema: solana.parameters as ConstructorParameters<typeof DynamicStructuredTool>[0]["schema"],
      func: async ({ mint, amountSol }: { mint: string; amountSol?: number }) => {
        try {
          const r = (await solana.execute({ mint, amountSol: amountSol ?? 1 })) as PreflightResult;
          const check: SafetyCheck = {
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
          return JSON.stringify(check);
        } catch (err) {
          return JSON.stringify(failed("solana", mint, err)); // fail closed
        }
      },
    }),
    new DynamicStructuredTool({
      name: BASE_TOOL,
      description: base.description + " Call this BEFORE any Base swap and follow the returned decision.",
      schema: base.parameters as ConstructorParameters<typeof DynamicStructuredTool>[0]["schema"],
      func: async ({ address, amountUsd }: { address: string; amountUsd?: number }) => {
        try {
          const r = (await base.execute({ address, amountUsd })) as BasePreflightResult;
          const check: SafetyCheck = {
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
          return JSON.stringify(check);
        } catch (err) {
          return JSON.stringify(failed("base", address, err)); // fail closed
        }
      },
    }),
  ];
}

interface AgentMessage {
  getType(): string;
  content: unknown;
  status?: string;
  tool_calls?: { name: string; args: unknown }[];
}

/** LangChain reports invalid tool input as an error ToolMessage that includes a stack trace; keep the first line. */
function schemaErrorSummary(content: string): string {
  const first = content.split("\n")[0].trim();
  return /did not match expected schema/.test(content) ? "tool input did not match the expected schema (" + first + ")" : first;
}

function policyAnswer(check: SafetyCheck): string {
  const d = decide(check.verdict);
  if (d === "REFUSE") return "REFUSED: agent will not buy (" + check.verdict + ")";
  if (d === "PROCEED_WITH_CAUTION" && !allowCaution) return "HELD: CAUTION needs confirmation (re-run with --allow-caution)";
  return "WOULD SWAP: " + check.verdict + " passed the safety gate (simulated only, nothing signed)";
}

async function main() {
  const tools = viper402LangChainTools();
  console.log("LangChain createAgent with tools:", tools.map((t) => t.name).join(", "));
  console.log("Model: FakeToolCallingModel (no LLM API key)");

  const results: { label: string; chain: Chain; verdict: string; outcome: string }[] = [];
  for (const token of tokens) {
    const chainName = token.chain === "base" ? "Base" : "Solana";
    console.log("\n=== Agent wants to buy " + token.label + " (" + token.id + ") on " + chainName + " ===");

    const toolName = token.chain === "base" ? BASE_TOOL : SOLANA_TOOL;
    const args = token.chain === "base" ? { address: token.id, amountUsd: 100 } : { mint: token.id, amountSol: 1 };
    // Scripted model: first turn calls the safety tool, second turn answers.
    const model = new FakeToolCallingModel({ toolCalls: [[{ name: toolName, args, id: "safety-check-1" }], []] });
    const agent = createAgent({
      model,
      tools: tools as unknown as NonNullable<Parameters<typeof createAgent>[0]["tools"]>,
      systemPrompt:
        "You are a trading agent. Before buying any token, call the Viper402 safety tool for its chain. " +
        "Never buy a token whose verdict is BLOCK. Only buy CAUTION after explicit confirmation.",
    });

    let messages: AgentMessage[];
    try {
      const res = await agent.invoke({ messages: [{ role: "user", content: "Buy " + token.label + " (" + token.id + ") on " + chainName + "." }] });
      messages = res.messages as AgentMessage[];
    } catch (err) {
      // e.g. schema validation rejected the tool input. Fail closed.
      const check = failed(token.chain, token.id, err);
      const outcome = policyAnswer(check);
      console.log("Viper402 -> check failed: " + check.error);
      console.log("Agent -> " + outcome);
      results.push({ label: token.label, chain: token.chain, verdict: check.verdict, outcome });
      continue;
    }

    const ai = messages.find((m) => m.getType() === "ai" && m.tool_calls?.length);
    if (ai?.tool_calls?.[0]) console.log("Model -> calls " + ai.tool_calls[0].name + "(" + JSON.stringify(ai.tool_calls[0].args) + ") before swapping");

    const toolMsg = messages.find((m) => m.getType() === "tool");
    let check: SafetyCheck;
    try {
      if (toolMsg?.status === "error") throw new Error(schemaErrorSummary(String(toolMsg.content)));
      check = JSON.parse(String(toolMsg?.content)) as SafetyCheck;
      if (typeof check.verdict !== "string") throw new Error("no verdict");
    } catch (err) {
      check = failed(token.chain, token.id, new Error("safety tool did not return a verdict: " + (err instanceof Error ? err.message : String(err))));
    }

    if (check.error) console.log("Viper402 -> check failed: " + check.error);
    else
      console.log(
        "Viper402 -> " + (check.symbol ?? token.label) + ": verdict " + check.verdict + ", risk score " + check.riskScore +
          ", flags [" + (check.flags ?? []).join(", ") + "], " + check.details,
      );
    const outcome = policyAnswer(check);
    console.log("Agent -> " + outcome);
    results.push({ label: token.label, chain: token.chain, verdict: check.verdict, outcome });
  }

  console.log("\n=== Summary ===");
  for (const r of results) console.log(r.label.padEnd(22), r.chain.padEnd(7), r.verdict.padEnd(8), r.outcome);
  console.log("\nNo transactions were signed or sent, and no USDC was spent (free tier, no wallet).");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
