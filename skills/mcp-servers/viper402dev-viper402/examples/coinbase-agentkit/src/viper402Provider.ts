import "reflect-metadata";
import { customActionProvider, type CustomActionProvider } from "@coinbase/agentkit";
import { Viper402Client, type BasePreflightResult } from "viper402-sdk";
import { createViper402Tools } from "viper402-sdk/tools";
import { z } from "zod";

export const BASE_PREFLIGHT_ACTION = "viper402_base_preflight_token";

const BasePreflightSchema = z.object({
  address: z
    .string()
    .regex(/^0x[0-9a-fA-F]{40}$/, "Base ERC-20 contract address (0x + 40 hex characters)"),
  amountUsd: z.number().positive().optional().describe("Optional trade size in USD for a price-impact estimate"),
});

/**
 * Registers Viper402's Base pre-trade check as an AgentKit action.
 *
 * The action reuses the framework-neutral tool definition from viper402-sdk/tools
 * (name, description), so the agent sees the same "do not buy BLOCK tokens" guidance
 * as in the Solana Agent Kit / Vercel AI SDK / LangChain adapters.
 *
 * The client uses the Viper402 free tier (X-Viper402-Free-Tier: 1, 15 calls/day/IP),
 * so no x402 payment and no wallet are involved.
 */
export function viper402ActionProvider(
  client: Viper402Client = new Viper402Client({ freeTier: true }),
): CustomActionProvider<any> {
  const tool = createViper402Tools(client).find((t) => t.name === BASE_PREFLIGHT_ACTION);
  if (!tool) throw new Error("viper402-sdk did not expose " + BASE_PREFLIGHT_ACTION);

  return customActionProvider<any>([
    {
      name: BASE_PREFLIGHT_ACTION,
      description:
        tool.description +
        " Call this BEFORE any Base swap or token purchase and follow the returned decision.",
      schema: BasePreflightSchema,
      // One argument => AgentKit treats this as a wallet-less action.
      invoke: async (args: z.infer<typeof BasePreflightSchema>): Promise<string> => {
        try {
          const r = (await tool.execute({ address: args.address, amountUsd: args.amountUsd })) as BasePreflightResult;
          return JSON.stringify(summarize(r));
        } catch (err) {
          // Fail closed: if the check cannot run, the agent must not trade.
          return JSON.stringify({
            address: args.address,
            verdict: "ERROR",
            decision: "REFUSE",
            error: err instanceof Error ? err.message : String(err),
          });
        }
      },
    },
  ]);
}

export type SafetySummary = ReturnType<typeof summarize>;

function summarize(r: BasePreflightResult) {
  return {
    address: r.address,
    symbol: r.token?.symbol ?? null,
    verdict: r.verdict,
    riskScore: r.riskScore,
    decision: decide(r.verdict),
    flags: r.flags,
    honeypot: r.execution?.honeypot ?? null,
    sellTaxPct: r.taxes?.sellPct ?? null,
    liquidityUsd: r.liquidity?.totalUsd ?? null,
    notes: r.notes,
  };
}

/** SAFE -> proceed, CAUTION -> proceed only with explicit confirmation, BLOCK / anything else -> refuse. */
export function decide(verdict: string): "PROCEED" | "PROCEED_WITH_CAUTION" | "REFUSE" {
  if (verdict === "SAFE") return "PROCEED";
  if (verdict === "CAUTION") return "PROCEED_WITH_CAUTION";
  return "REFUSE";
}
