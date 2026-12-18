import "reflect-metadata";
import "./suppressAgentKitAnalytics.js";
import { AgentKit, type Action } from "@coinbase/agentkit";
import { ReadOnlyBaseWalletProvider } from "./readOnlyBaseWallet.js";
import { BASE_PREFLIGHT_ACTION, decide, viper402ActionProvider, type SafetySummary } from "./viper402Provider.js";

/**
 * Demo: a Coinbase AgentKit agent on Base that wants to buy three tokens.
 * Before each "swap" it calls the Viper402 Base preflight action and refuses to
 * proceed when the verdict is BLOCK (or when the check fails).
 *
 * No LLM is required: the loop below plays the agent's tool-calling role and
 * invokes the AgentKit actions exactly as an LLM framework adapter would.
 * Nothing is signed, sent, or paid.
 */

const DEFAULT_TOKENS: { label: string; address: string }[] = [
  { label: "BRETT", address: "0x532f27101965dd16442E59d40670FaF5eBB142E4" },
  { label: "AERO", address: "0x940181a94A35A4569E4529A3CDfB74e38FD98631" },
  { label: "VIRTUAL", address: "0x0b3e328455c4059EEb9e3f84b5543F74E24e7E1b" },
];

// Allow CAUTION trades only with --allow-caution (stands in for a human confirming).
const allowCaution = process.argv.includes("--allow-caution");
const cliAddresses = process.argv.slice(2).filter((a) => a.startsWith("0x"));
const tokens = cliAddresses.length
  ? cliAddresses.map((address) => ({ label: address.slice(0, 8) + "...", address }))
  : DEFAULT_TOKENS;

async function main() {
  const walletProvider = new ReadOnlyBaseWalletProvider();
  const agentKit = await AgentKit.from({
    walletProvider,
    actionProviders: [viper402ActionProvider()],
  });

  const actions = agentKit.getActions();
  console.log("AgentKit ready on", JSON.stringify(walletProvider.getNetwork()), "with wallet:", walletProvider.getName());
  console.log("Registered actions:", actions.map((a) => a.name).join(", "));

  const preflight = actions.find((a) => a.name.endsWith(BASE_PREFLIGHT_ACTION));
  if (!preflight) throw new Error("Viper402 action was not registered");

  const results: { label: string; verdict: string; outcome: string }[] = [];
  for (const token of tokens) {
    console.log("\n=== Agent wants to buy " + token.label + " (" + token.address + ") on Base ===");
    const outcome = await considerBuy(preflight, token.address);
    results.push({ label: token.label, ...outcome });
  }

  console.log("\n=== Summary ===");
  for (const r of results) console.log(r.label.padEnd(10), r.verdict.padEnd(8), r.outcome);
  console.log("\nNo transactions were signed or sent, and no USDC was spent (free tier, read-only wallet).");
}

async function considerBuy(preflight: Action, address: string): Promise<{ verdict: string; outcome: string }> {
  console.log("Agent -> calls " + preflight.name + " before swapping");
  let check: Omit<Partial<SafetySummary>, "verdict"> & { verdict: string; error?: string };
  try {
    const raw = await preflight.invoke({ address, amountUsd: 100 });
    check = JSON.parse(raw) as Omit<Partial<SafetySummary>, "verdict"> & { verdict: string; error?: string };
  } catch (err) {
    // e.g. AgentKit's schema rejects a malformed address before the action runs. Fail closed.
    check = { verdict: "ERROR", error: describeError(err) };
  }
  const decision = decide(check.verdict);

  if (check.error) {
    console.log("Viper402 -> check failed: " + check.error);
  } else {
    console.log(
      "Viper402 -> " + (check.symbol ?? "?") + ": verdict " + check.verdict + ", risk score " + check.riskScore +
        ", flags [" + (check.flags ?? []).join(", ") + "]" +
        ", honeypot " + check.honeypot + ", sell tax " + check.sellTaxPct + "%, liquidity $" +
        (check.liquidityUsd == null ? "?" : Math.round(check.liquidityUsd).toLocaleString("en-US")),
    );
  }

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
  const outcome =
    "WOULD SWAP: " + check.verdict + " passed the safety gate (simulated only, nothing signed)";
  console.log("Agent -> " + outcome);
  return { verdict: check.verdict, outcome };
}

function describeError(err: unknown): string {
  const issues = (err as { issues?: { message?: string }[] })?.issues;
  if (Array.isArray(issues) && issues.length) return issues.map((i) => i.message).join("; ");
  return err instanceof Error ? err.message : String(err);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
