// viper402-web: static landing page on Workers Static Assets.
// Canonical host is https://viper402.dev — www.viper402.dev 301-redirects to it.
// /mcp (and /.well-known/mcp.json) are proxied to the hosted Streamable HTTP MCP server on
// https://api.viper402.dev so remote MCP clients and directory verifiers that probe <website>/mcp work.
const MCP_PROXY_PATHS = new Set(["/mcp", "/mcp/", "/.well-known/mcp.json"]);
const API_ORIGIN = "https://api.viper402.dev";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === "www.viper402.dev") {
      url.hostname = "viper402.dev";
      url.protocol = "https:";
      return Response.redirect(url.toString(), 301);
    }
    if (MCP_PROXY_PATHS.has(url.pathname)) {
      const target = API_ORIGIN + (url.pathname === "/mcp/" ? "/mcp" : url.pathname) + url.search;
      const headers = new Headers(request.headers);
      headers.delete("host");
      const init = { method: request.method, headers, redirect: "manual" };
      if (request.method !== "GET" && request.method !== "HEAD") init.body = await request.arrayBuffer();
      const upstream = await fetch(target, init);
      const res = new Response(upstream.body, upstream);
      res.headers.set("X-Viper402-Mcp-Upstream", API_ORIGIN);
      return res;
    }
    return env.ASSETS.fetch(request);
  },
};
