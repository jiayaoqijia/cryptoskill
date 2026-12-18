import { AgentRuntime, type Memory, type Plugin } from "@elizaos/core";
import { Viper402Client, type BasePreflightResult, type PreflightResult } from "viper402-sdk";
import { createViper402ElizaPlugin, type ElizaAction } from "viper402-sdk/eliza";

/**
 * Demo: an ElizaOS agent that is asked to buy tokens on Solana and Base.
 * The viper402-sdk/eliza plugin is registered on a real AgentRuntime. For each request
 * the agent runs the matching Viper402 action (VIPER402_PREFLIGHT or
 * VIPER402_BASE_PREFLIGHT) and refuses the trade when the verdict is BLOCK
 * (or when the check fails).
 *
 * No LLM API key, database, or wallet is required: the script plays the role of the
 * model's action choice and calls the registered action handlers directly, the same
 * way the runtime does. Nothing is signed, sent, or paid.
 */

type Chain = "solana" | "base";
type Decision = "PROCEED" | "PROCEED_WITH_CAUTION" | "REFUSE";

/** SAFE -> proceed, CAUTION -> proceed only with explicit confirmation, BLOCK / anything else -> refuse. */
function decide(verdict: string): Decision {
  if (verdict === "SAFE") return "PROCEED";
  if (verdict === "CAUTION") return "PROCEED_WITH_CAUTION";
  return "REFUSE";
}

interface Candidate {
  label: string;
  chain: Chain;
  id: string;
}

const DEFAULT_TOKENS: Candidate[] = [
  { label: "BONK", chain: "solana", id: "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263" },
  { label: "JUP", chain: "solana", id: "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN" },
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

const USER_ID = "00000000-0000-4000-8000-000000000001";
const ROOM_ID = "00000000-0000-4000-8000-000000000002";

async function main() {
  const plugin = createViper402ElizaPlugin(new Viper402Client({ freeTier: true }));

  // No database adapter: the example only registers the plugin and runs actions.
  const runtime = new AgentRuntime({ character: { name: "Viper402DemoAgent", bio: "Demo agent that checks tokens with Viper402 before trading." } });
  await runtime.registerPlugin(plugin as unknown as Plugin);
  console.log("ElizaOS AgentRuntime ready, plugin registered:", plugin.name);
  console.log("Registered actions:", runtime.actions.map((a) => a.name).join(", "));

  const results: { label: string; chain: Chain; verdict: string; outcome: string }[] = [];
  for (const token of tokens) {
    const chainName = token.chain === "base" ? "Base" : "Solana";
    const text = "Buy " + token.label + " (" + token.id + ") on " + chainName + ".";
    console.log("\n=== User asks: \"" + text + "\" ===");

    const actionName = token.chain === "base" ? "VIPER402_BASE_PREFLIGHT" : "VIPER402_PREFLIGHT";
    const action = runtime.actions.find((a) => a.name === actionName) as unknown as ElizaAction | undefined;
    if (!action) throw new Error(actionName + " was not registered");

    const message = {
      entityId: USER_ID,
      roomId: ROOM_ID,
      content: { text, source: "example" },
    } as unknown as Memory;

    console.log("Agent -> runs action " + action.name + " before swapping");
    const check = await runCheck(runtime, action, message, token);

    if (check.error) console.log("Viper402 -> check failed: " + check.error);
    else console.log("Viper402 -> " + check.text + "\n           verdict " + check.verdict + ", risk score " + check.riskScore + ", flags [" + check.flags.join(", ") + "]");

    const d = decide(check.verdict);
    let outcome: string;
    if (d === "REFUSE") outcome = "REFUSED: agent will not buy (" + check.verdict + ")";
    else if (d === "PROCEED_WITH_CAUTION" && !allowCaution) outcome = "HELD: CAUTION needs confirmation (re-run with --allow-caution)";
    else outcome = "WOULD SWAP: " + check.verdict + " passed the safety gate (simulated only, nothing signed)";
    console.log("Agent -> " + outcome);
    results.push({ label: token.label, chain: token.chain, verdict: check.verdict, outcome });
  }

  console.log("\n=== Summary ===");
  for (const r of results) console.log(r.label.padEnd(10), r.chain.padEnd(7), r.verdict.padEnd(8), r.outcome);
  console.log("\nNo transactions were signed or sent, and no USDC was spent (free tier, no wallet).");
  await runtime.stop();
}

interface Check {
  verdict: string;
  riskScore: number | null;
  flags: string[];
  text: string;
  error?: string;
}

async function runCheck(runtime: AgentRuntime, action: ElizaAction, message: Memory, token: Candidate): Promise<Check> {
  try {
    const valid = await action.validate(runtime, message as never, undefined);
    if (!valid) return errorCheck("action validation failed: no " + (token.chain === "base" ? "Base address" : "Solana mint") + " found in the message");

    // The callback is what ElizaOS uses to post the action's reply into the conversation.
    const result = await action.handler(runtime, message as never, undefined, undefined, () => {});
    if (!result.success) return errorCheck(result.error ?? result.text);

    if (token.chain === "base") {
      const r = result.data as BasePreflightResult;
      return { verdict: r.verdict, riskScore: r.riskScore, flags: r.flags, text: result.text };
    }
    const r = result.data as PreflightResult;
    return { verdict: r.verdict, riskScore: r.riskScore, flags: r.flags, text: result.text };
  } catch (err) {
    return errorCheck(err instanceof Error ? err.message : String(err)); // fail closed
  }
}

function errorCheck(error: string): Check {
  return { verdict: "ERROR", riskScore: null, flags: [], text: "", error };
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
