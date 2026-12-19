import { createHash, randomBytes } from "node:crypto";

interface PreviewRecord {
  configHash: string;
  expiresAt: number;
}

export interface StrategyConfigInput {
  mode: "preview" | "apply";
  preview_token?: string;
  strategy_id?: string;
  strategy_type: "single" | "batch";
  config: {
    pair_id?: string;
    batch_filter?: {
      category?: "all" | "crypto" | "stocks_etf";
      exchanges?: string[];
      max_concurrent_groups?: number;
      fixed_take_profit_pct?: number;
    };
    per_leg_budget_usdt: number;
    leverage?: number;
    mean_window: "4h" | "12h" | "24h" | "7d" | "30d";
    open_deviation_pct: number;
    min_coverage_pct?: number;
    min_top_book_multiplier?: number;
    exit_reversion_offset_pct: number;
    stop_loss_pct: number;
    max_holding_mins: number;
  };
}

export class MarsEdgeBotClient {
  private readonly botUrl?: string;
  private readonly botToken?: string;
  private readonly previews = new Map<string, PreviewRecord>();

  constructor() {
    const rawUrl = process.env.MARSEDGE_BOT_URL?.trim();
    this.botUrl = rawUrl ? rawUrl.replace(/\/+$/, "") : undefined;
    this.botToken = process.env.MARSEDGE_BOT_TOKEN?.trim() || undefined;
  }

  isConfigured(): boolean {
    return Boolean(this.botUrl);
  }

  unconfiguredGuide() {
    return {
      configured: false,
      message:
        "Self-hosted MarsEdge Bot is not connected in this MCP session. Plane A market discovery works without it; to enable non-custodial automated execution or log diagnostics, deploy MarsEdge Bot v1.2.4+ on your VPS, generate a scoped Agent Token in Overview -> AI Agent / MCP Access, and set MARSEDGE_BOT_URL + MARSEDGE_BOT_TOKEN.",
      setup_guide_url: "https://marsedge.vip/en/automation/",
      required_env: ["MARSEDGE_BOT_URL", "MARSEDGE_BOT_TOKEN"],
    };
  }

  private assertWriteAllowed(): void {
    if (this.botToken?.startsWith("mebot_ro_")) {
      throw new Error(
        "Current MARSEDGE_BOT_TOKEN is read-only (mebot_ro_*). Generate a Guardrailed Strategy token (mebot_rw_*) in your Bot Console to modify strategies or pause openings."
      );
    }
  }

  private async request<T>(
    method: "GET" | "POST",
    path: string,
    body?: unknown
  ): Promise<T> {
    if (!this.botUrl) {
      throw new Error("MARSEDGE_BOT_URL is not configured.");
    }
    const headers: Record<string, string> = {
      Accept: "application/json",
      "User-Agent": "@marsedge/mcp-server/1.0.0",
    };
    if (this.botToken) {
      headers["Authorization"] = `Bearer ${this.botToken}`;
    }
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
    }

    const res = await fetch(`${this.botUrl}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(15_000),
    });

    if (res.status === 401 || res.status === 403) {
      const errText = await res.text().catch(() => "");
      throw new Error(
        `MarsEdge Bot rejected request (HTTP ${res.status}): ${errText.slice(0, 240)}`
      );
    }
    if (!res.ok) {
      const errText = await res.text().catch(() => "");
      throw new Error(
        `MarsEdge Bot ${method} ${path} failed with HTTP ${res.status}: ${errText.slice(0, 240)}`
      );
    }
    return (await res.json()) as T;
  }

  async getOverview(pnlLookback: "24h" | "7d" | "30d" = "24h") {
    if (!this.isConfigured()) return this.unconfiguredGuide();
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/agent/overview?period=${pnlLookback}`
    );
  }

  async diagnoseLogs(params: {
    lookback_hours?: number;
    symbol?: string;
    include_samples?: number;
  }) {
    if (!this.isConfigured()) return this.unconfiguredGuide();

    const qs = new URLSearchParams({
      hours: String(params.lookback_hours ?? 24),
      limit: String(params.include_samples ?? 5),
    });
    if (params.symbol) {
      qs.set("asset", params.symbol.trim().toUpperCase());
    }
    return this.request<Record<string, unknown>>(
      "GET",
      `/api/agent/diagnose-logs?${qs.toString()}`
    );
  }

  async configureStrategy(input: StrategyConfigInput) {
    if (!this.isConfigured()) return this.unconfiguredGuide();

    const payloadHash = createHash("sha256")
      .update(
        JSON.stringify({
          strategy_id: input.strategy_id ?? null,
          strategy_type: input.strategy_type,
          config: input.config,
        })
      )
      .digest("hex");

    if (input.mode === "preview") {
      const botValidation = await this.request<Record<string, unknown>>(
        "POST",
        "/api/agent/strategy",
        {
          mode: "preview",
          strategy_type: input.strategy_type,
          config: input.config,
        }
      );

      if (botValidation.status === "REJECTED_BY_HARD_LIMITS") {
        return botValidation;
      }

      const token = `prev_${randomBytes(12).toString("hex")}`;
      this.previews.set(token, {
        configHash: payloadHash,
        expiresAt: Date.now() + 5 * 60 * 1000,
      });

      return {
        ...botValidation,
        preview_token: token,
        expires_in_secs: 300,
        next_step:
          "Present this preview and risk summary to the user. Only invoke mode='apply' with preview_token after explicit user confirmation.",
      };
    }

    this.assertWriteAllowed();
    if (!input.preview_token) {
      throw new Error(
        "PREVIEW_REQUIRED: Call marsedge_bot_configure_strategy with mode='preview' first and obtain user confirmation."
      );
    }

    const record = this.previews.get(input.preview_token);
    if (!record || record.expiresAt < Date.now()) {
      this.previews.delete(input.preview_token);
      throw new Error(
        "PREVIEW_EXPIRED: preview_token is invalid or expired (5m TTL). Run mode='preview' again."
      );
    }
    if (record.configHash !== payloadHash) {
      throw new Error(
        "PREVIEW_MISMATCH: Strategy config differs from the previewed payload. Run mode='preview' again with the updated parameters."
      );
    }
    this.previews.delete(input.preview_token);

    return this.request<Record<string, unknown>>(
      "POST",
      "/api/agent/strategy",
      {
        mode: "apply",
        strategy_type: input.strategy_type,
        config: input.config,
      }
    );
  }

  async setRunState(params: {
    action: "pause_opening" | "close_only" | "resume";
    strategy_id?: string;
    reason?: string;
  }) {
    if (!this.isConfigured()) return this.unconfiguredGuide();
    this.assertWriteAllowed();

    return this.request<Record<string, unknown>>(
      "POST",
      "/api/agent/run-state",
      params
    );
  }
}
