# Zero-Budget Passive Distribution Status (`thamara-mcp`)

## Active Registry Pipeline (Automated)
1. **Official MCP Registry (`registry.modelcontextprotocol.io`):** Automated via [`.github/workflows/publish-mcp.yml`](./.github/workflows/publish-mcp.yml) using zero-secret GitHub OIDC (`tags: ["v*"]` or Actions → `Run workflow`).
   - Verify live listing once workflow finishes:
     `https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.sriharideveloper/thamara-mcp`
2. **PulseMCP (`pulsemcp.com`):** Automatically ingests listings directly from the Official MCP Registry while manual web submissions are paused.
3. **Glama.ai (`glama.ai/mcp/servers`):** Submitted via **Hosted endpoint** (`https://thamara.onrender.com/mcp`, `glama.json` maintainer `sriharideveloper`). Claim via email link once approved.
4. *(Note: Smithery.ai shut down web submissions; `smithery.yaml` remains cleanly included for legacy tools.)*
