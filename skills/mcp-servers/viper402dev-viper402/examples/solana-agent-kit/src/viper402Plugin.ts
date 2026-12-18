import type { Action, Plugin } from "solana-agent-kit";
import {
  Viper402Client,
  type BasePreflightResult,
  type PreflightResult,
} from "viper402-sdk";
import { createViper402Tools, type Viper402Tool } from "viper402-sdk/tools";
import { z } from "zod";

export const SOLANA_PREFLIGHT_ACTION = "VIPER402_PREFLIGHT";
export const BASE_PREFLIGHT_ACTION = "VIPER402_BASE_PREFLIGHT_TOKEN";

export type Decision = "PROCEED" | "PROCEED_WITH_CAUTION" | "REFUSE";

/** SAFE -> proceed, CAUTION -> proceed only with explicit confirmation, BLOCK / anything else -> refuse. */
export function decide(verdict: string): Decision {
  if (verdict === "SAFE") return "PROCEED";
  if (verdict === "CAUTION") return "PROCEED_WITH_CAUTION";
  return "REFUSE";
}

/** Compact result handed back to the agent. verdict ERROR means the check could not run. */
export interface SafetyCheck {
  chain: "solana" | "base";
  token: string;
  symbol: string | null;
  verdict: string;
  decision: Decision;
  riskScore: number | null;
  flags: string[];
  details: string;
  error?: string;
}

const SOLANA_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const BASE_ADDRESS = /^0x[0-9a-fA-F]{40}$/;

/**
 * Wraps Viper402 tools from viper402-sdk/tools as Solana Agent Kit actions.
 *
 * Solana Agent Kit catches errors thrown by an action handler and resolves them to
 * { status: "error", message }, so a failed check never throws here either: it comes
 * back as verdict ERROR, which the policy treats as REFUSE (fail closed).
 */
function toAction(
  tool: Viper402Tool,
  name: string,
  schema: z.ZodTypeAny,
  run: (input: Record<string, unknown>) => Promise<SafetyCheck>,
  failChain: "solana" | "base",
  tokenKey: string,
): Action {
  return {
    name,
    similes: [tool.name.toUpperCase(), "CHECK_TOKEN_SAFETY", "PRE_TRADE_SAFETY_CHECK"],
    description:
      tool.description + " Call this BEFORE any swap or token purchase and follow the returned decision.",
    examples: [],
    schema,
    handler: async (_agent, input) => {
      try {
        const parsed = schema.safeParse(input);
        if (!parsed.success) {
          throw new Error(parsed.error.issues.map((i) => i.message).join("; "));
        }
        return { status: "success", ...(await run(parsed.data as Record<string, unknown>)) };
      } catch (err) {
        const check: SafetyCheck = {
          chain: failChain,
          token: String(input?.[tokenKey] ?? ""),
          symbol: null,
          verdict: "ERROR",
          decision: "REFUSE",
          riskScore: null,
          flags: [],
          details: "",
          error: err instanceof Error ? err.message : String(err),
        };
        return { status: "error", ...check };
      }
    },
  };
}

function usd(n: number | null | undefined): string {
  return n == null ? "?" : "$" + Math.round(n).toLocaleString("en-US");
}

/**
 * Solana Agent Kit plugin that registers VIPER402_PREFLIGHT (Solana) and
 * VIPER402_BASE_PREFLIGHT_TOKEN (Base). The client uses the Viper402 free tier
 * (X-Viper402-Free-Tier: 1, 15 calls/day/IP), so no x402 payment and no wallet are involved.
 */
export function viper402Plugin(
  client: Viper402Client = new Viper402Client({ freeTier: true }),
): Plugin {
  const tools = createViper402Tools(client);
  const solana = tools.find((t) => t.name === "viper402_preflight");
  const base = tools.find((t) => t.name === "viper402_base_preflight_token");
  if (!solana || !base) throw new Error("viper402-sdk did not expose the expected preflight tools");

  const solanaAction = toAction(
    solana,
    SOLANA_PREFLIGHT_ACTION,
    z.object({
      mint: z.string().regex(SOLANA_MINT, "mint must be a base58 Solana mint address"),
      amountSol: z.number().positive().optional(),
    }),
    async (input) => {
      const r = (await solana.execute({ mint: input.mint, amountSol: input.amountSol ?? 1 })) as PreflightResult;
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
    },
    "solana",
    "mint",
  );

  const baseAction = toAction(
    base,
    BASE_PREFLIGHT_ACTION,
    z.object({
      address: z.string().regex(BASE_ADDRESS, "address must be a 0x-prefixed 40-hex Base ERC-20 contract address"),
      amountUsd: z.number().positive().optional(),
    }),
    async (input) => {
      const r = (await base.execute({ address: input.address, amountUsd: input.amountUsd })) as BasePreflightResult;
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
    },
    "base",
    "address",
  );

  return {
    name: "viper402",
    methods: {},
    actions: [solanaAction, baseAction],
    initialize() {},
  };
}
