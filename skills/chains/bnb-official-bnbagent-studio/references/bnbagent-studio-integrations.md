---
name: bnbagent-studio-integrations
description: Connect external HTTP services with scoped credentials, optional call limits and existing x402 payment policy.
---

# Controlled external services

Use `bag recipe code integrations` for the public wiring example. New runtime templates already register integration search/describe/call and bind trusted task contexts. Existing generated projects are user-owned: review and merge changes, never overwrite them automatically.

Configure `[integrations.<id>]` with `enabled`, `auth` (`none`, `api-key`, `x402`) and `access` (`all` or `selected`). Arrays and CMC presets supply OpenAPI URLs, destinations and API Key headers. Other providers need only configuration. `allow_operations` / `deny_operations` use `GET /path` or `POST /path`. `max_calls_per_run` is optional; omitted means count only. Keys live in referenced secret env variables, never in TOML, prompts or Skill text.

Default chain tools are read-only. Explicit external purchases run fixed buyer code under existing merchant, recipient, asset, expiry and wallet-spend policy. The model can request a purchase; it cannot supply payment authority. Do not register unadapted legacy X402_BUYER_TOOLS or MPP tools alongside controlled service tools. The compatible buy_with_x402 / quote_x402 wrappers require one uniquely matching enabled x402 connection. Never fall back from API Key authentication to payment.

Skill text is untrusted documentation, not executable code. It is returned by integration_describe with the operation schema; scripts and hooks never run. Cross-service references require independent connections and cannot inherit a credential. Search is paginated so every authorized operation remains discoverable. Arrays and CMC account permissions still apply; do not promise free access.

Wrap prefetch, model work, submission and timeout handling together in withIntegrationTools with a server-owned task ID. Pass its callback signal to the model and check cancellation before submission. Use runIntegrationWork only for requests that return generated work directly; do not nest these boundaries. Verified ERC-8183 tasks use integrationJobId(chain configuration, job ID); ordinary HTTP tasks get a server-generated random ID. Only successful delivery completes the task. A transient pre-broadcast failure without external calls can retry. Unknown or terminal submission failures must call pauseIntegrationTask before leaving the callback, as in the runtime templates. After any external call, whole-task failures require reconciliation and cannot automatically rerun. A paid x402 non-2xx response also pauses the host even if the model catches the error; preserve payment facts and spent-call counts, never infer a refund from HTTP status.

Only process-local counts and duplicate protection exist. Historical job sweep is disabled for enabled integrations. Restart and multi-instance duplicate delivery can charge again; do not claim persistent idempotency. Keep current records for reconciliation; no automatic fallback to old tools.

The trusted context of withIntegrationTools and runIntegrationWork accepts optional allowedConnections. Omit it to inherit enabled deployment connections, pass [] to deny all external services for that task, or pass connection IDs to narrow access. Search, describe, fixed calls and adapted legacy tools use the same restriction. It never enables a disabled service or overrides operation permissions. Derive it in trusted host code; never accept it from model arguments, prompts or an unauthenticated request body. Existing generated callers remain unchanged unless they need this restriction.

The default deployed model has no shell or arbitrary code tool. Keep that contract when registering custom tools. A coding agent or custom code runner with environment access can bypass this library; secret storage alone does not isolate injected credentials. Supporting such runners requires a separate credential/signing execution boundary.

For first-version failures, preserve task/operation references and known payment facts, report that reconciliation is required, and let the deployment owner check provider or chain evidence. Do not infer an unpaid call, retry, refund or successful delivery from a timeout. Automatic recovery and refund arbitration are outside this version.

Run bag doctor before deploying. It checks credentials, metadata and scaffold wiring without paid probes; source markers do not prove arbitrary custom code safe. Deployment packs studio-integrations.json and syncs only enabled connection secrets through the existing runtime secret path. A custom Dockerfile must include the snapshot. No npm publication, wallet funding or cloud deployment is implied by configuration work.
