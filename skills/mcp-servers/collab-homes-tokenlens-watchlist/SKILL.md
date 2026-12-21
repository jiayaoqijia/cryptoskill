---
name: tokenlens-watchlist
description: Preview TokenLens AI liquidity assessments for a Base token watchlist. Check free coverage, quote only eligible contracts and compare previously acquired reports. No payment or wallet connection.
---

# Review a Base watchlist

Use public Base ERC-20 addresses supplied by the user. Ask for addresses if given only symbols. Remove duplicates by lowercased address. Never send private holdings, credentials or trading instructions.

1. Call `tokenlens_coverage` once per address using `{"token":"0x…"}` on the remote MCP server at https://tokenlens-ai.igor-3d2.workers.dev/mcp. Skip uncovered tokens. Mark errors as unknown.
2. For covered addresses, request `tokenlens_verdict` with the same arguments and no payment metadata, using a client with automatic payments disabled. Alternatively run the unsigned [Node example](https://github.com/Collab-Homes/tokenlens-ai-mcp/blob/main/examples/watchlist.mjs) from the repository. It checks the x402 offer and skips wallet access.
3. List the quoted addresses and subtotal at 0.02 USDC per report on Base. Stop at the quote. No payment is authorized. Stop if the price differs or the wallet displays a warning.
4. If the user supplies previously acquired reports, compare only the same token, chain and protocol. Sort by source block, ignore duplicates, and flag fee tier changes separately. Compare `assessment.maxAbsPriceChangeBps` and `assessment.maxTwoQuoteGapBps` in basis points. Keep the block numbers and report dates. If only quotes are available, state that no updated measurements were obtained.

For two saved JSON responses, run [the local comparison](https://github.com/Collab-Homes/tokenlens-ai-mcp/blob/main/examples/compare.mjs) with `node examples/compare.mjs earlier.json later.json`. It reads both files locally. Running without arguments uses two historical WETH samples. Label these as a demo and never present them as fresh data.

The [historical WETH example](https://tokenlens-ai.igor-3d2.workers.dev/samples/verdict.json) shows the output format. AI prioritizes measured observations. Coverage and simulated quotes cannot prove token safety, sellability or future execution.
