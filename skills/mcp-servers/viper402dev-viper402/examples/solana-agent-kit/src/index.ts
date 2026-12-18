import { SolanaAgentKit, type Action } from "solana-agent-kit";
import { ReadOnlyWallet } from "./readOnlyWallet.js";
import {
  BASE_PREFLIGHT_ACTION,
  SOLANA_PREFLIGHT_ACTION,
  decide,
  viper402Plugin,
  type SafetyCheck,
} from "./viper402Plugin.js";

/**
 * Demo: a Solana Agent Kit agent that wants to buy tokens on Solana (and one on Base).
 * Before each "swap" it calls the matching Viper402 preflight action and refuses to
 * proceed when the verdict is BLOCK (or when the check fails).
 *
 * No LLM is required: the loop below plays the agent's action-selection role and
 * calls the registered actions the way Solana Agent Kit's LangChain / Vercel AI
 * adapters do (validate input against the action schema, then run the handler).
 * Nothing is signed, sent, or paid.
 */

interface Candidate {
  label: string;
  chain: "solana" | "base";
  id: string;
}

const DEFAULT_TOKENS: Candidate[] = [
  { label: "BONK", chain: "solana", id: "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263" },
  { label: "AR7p...UP3Q", chain: "solana", id: "AR7pbWyfRg22TDKrmzLkuDUxLk5HMSfJEZdc2vXGUP3Q" },
  { label: "VIRTUAL (Base)", chain: "base", id: "0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b" },
];

// Allow CAUTION trades only with --allow-caution (stands in for a human confirming).
const allowCaution = process.argv.includes("--allow-caution");
const cliTokens = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const tokens: Candidate[] = cliTokens.length
  ? cliTokens.map((id) => ({
      label: id.slice(0, 6) + "..." + id.slice(-4),
      chain: id.startsWith("0x") ? "base" : "solana",
      id,
    }))
  : DEFAULT_TOKENS;

async function main() {
  const wallet = new ReadOnlyWallet();
  const agent = new SolanaAgentKit(wallet, "https://api.mainnet-beta.solana.com", {}).use(viper402Plugin());

  console.log("Solana Agent Kit ready with read-only wallet:", wallet.publicKey.toBase58());
  console.log("Registered actions:", agent.actions.map((a) => a.name).join(", "));

  const results: { label: string; chain: string; verdict: string; outcome: string }[] = [];
  for (const token of tokens) {
    console.log("\n=== Agent wants to buy " + token.label + " (" + token.id + ") on " + (token.chain === "base" ? "Base" : "Solana") + " ===");
    const outcome = await considerBuy(agent, token);
    results.push({ label: token.label, chain: token.chain, ...outcome });
  }

  console.log("\n=== Summary ===");
  for (const r of results) console.log(r.label.padEnd(22), r.chain.padEnd(7), r.verdict.padEnd(8), r.outcome);
  console.log("\nNo transactions were signed or sent, and no USDC was spent (free tier, read-only wallet).");
}

async function considerBuy(agent: SolanaAgentKit, token: Candidate): Promise<{ verdict: string; outcome: string }> {
  const actionName = token.chain === "base" ? BASE_PREFLIGHT_ACTION : SOLANA_PREFLIGHT_ACTION;
  const action = agent.actions.find((a) => a.name === actionName);
  if (!action) throw new Error(actionName + " was not registered");
  const input = token.chain === "base" ? { address: token.id, amountUsd: 100 } : { mint: token.id, amountSol: 1 };

  console.log("Agent -> calls " + action.name + " before swapping");
  const check = await runAction(agent, action, input);

  if (check.error) {
    console.log("Viper402 -> check failed: " + check.error);
  } else {
    console.log(
      "Viper402 -> " + (check.symbol ?? token.label) + ": verdict " + check.verdict + ", risk score " + check.riskScore +
        ", flags [" + check.flags.join(", ") + "], " + check.details,
    );
  }

  const decision = decide(check.verdict);
  if (decision === "REFUSE") {
    const outcome = "REFUSED: agent will not buy (" + check.verdict + ")";
    console.log("Agent -> " + outcome);
    return { verdict: check.verdict, outcome };
  }
  if (decision === "PROCEED_WITH_CAUTION" && !allowCaution) {
    const outcome = "HELD: CAUTION needs confirmation (re-run with --allow-caution)";
    console.log("Agent -> " + outcome);
    return { verdict: check.verdict, outcome };
  }
  const outcome = "WOULD SWAP: " + check.verdict + " passed the safety gate (simulated only, nothing signed)";
  console.log("Agent -> " + outcome);
  return { verdict: check.verdict, outcome };
}

async function runAction(agent: SolanaAgentKit, action: Action, input: Record<string, unknown>): Promise<SafetyCheck> {
  const parsed = action.schema.safeParse(input);
  if (!parsed.success) {
    return errorCheck(parsed.error.issues.map((i) => i.message).join("; "));
  }
  try {
    const out = (await action.handler(agent, input)) as Partial<SafetyCheck>;
    if (typeof out?.verdict !== "string") return errorCheck("action returned no verdict");
    return { flags: [], details: "", ...out } as SafetyCheck;
  } catch (err) {
    return errorCheck(err instanceof Error ? err.message : String(err));
  }
}

function errorCheck(error: string): SafetyCheck {
  return { chain: "solana", token: "", symbol: null, verdict: "ERROR", decision: "REFUSE", riskScore: null, flags: [], details: "", error };
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
