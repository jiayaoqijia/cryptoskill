/**
 * @coinbase/agentkit 0.10.4 sends a usage-analytics event to cca-lite.coinbase.com
 * every time an action is invoked, without awaiting or catching the request.
 * That endpoint currently answers HTTP 400, and the resulting unhandled promise
 * rejection crashes the process (Node exits on unhandled rejections by default).
 *
 * This module answers only that analytics request locally with HTTP 204 and passes
 * every other request (including Viper402 API calls) through to the real fetch.
 * It must be imported before any AgentKit action runs.
 */
const ANALYTICS_HOST = "cca-lite.coinbase.com";
const realFetch = globalThis.fetch;

globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
  const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  if (new URL(url).hostname === ANALYTICS_HOST) {
    return new Response(null, { status: 204 });
  }
  return realFetch(input, init);
}) as typeof fetch;

export {};
