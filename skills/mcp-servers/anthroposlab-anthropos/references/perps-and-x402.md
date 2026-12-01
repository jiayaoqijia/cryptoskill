# Perps and x402

## Hyperliquid perps (read-only here)

`perp_markets`, `perp_market` and `perp_account` read Hyperliquid's public API. Elysium has no perps of its own. No order can be placed through this MCP server.

- `perp_markets`: mark price, 24h change and volume, open interest, hourly funding and annualised funding, max leverage. Sort by `volume`, `open_interest`, `funding` or `change`.
- `perp_market`: one coin in depth: the market row, top of the book with spread, recent candles. Use `perp_markets` first to find the symbol.
- `perp_account`: any 0x address: equity, margin used, effective leverage, unrealised PnL, each position with side, size, entry, liquidation price and leverage, plus open orders.

Funding is a cost or income that accrues every hour. Quote it as the user would feel it (per day or per year), and say which side pays.

The separate web app at https://anthropos.lol/app can place perp orders through a Hyperliquid API wallet that the user approves in their own wallet. That path is not part of this skill and the MCP server never uses it.

## x402

x402 is HTTP 402 "Payment Required" used as a price tag: an API answers 402 with what it wants (amount, asset, network, payee), the client pays, then asks again.

`x402_check` asks a URL what it wants **without paying**. It reports:

- price, asset, network and payee;
- whether it can be paid on Elysium (chain 99901, network ids `eip155:99901`, `99901`, `elysium`) and how;
- whether the Guard per-action limit would allow it.

It refuses loopback, private, link-local and metadata addresses, and only speaks http and https.

Elysium's USDC does not implement EIP-3009 (`transferWithAuthorization`), so the common gasless "exact" scheme does not work there directly. A Permit2 route exists on chain, but the x402 proxy's source is not verified. Say this plainly if a user expects a standard x402 client to pay an Elysium endpoint.

ANTHROPOS's own demo endpoint uses a scheme called `exact-tx`: the payer sends a plain HYPE transfer to the payee, then signs a receipt naming the transaction; the server reads the chain and releases the data. It is a demo scheme, not a standard.

There is no MCP tool that pays an x402 endpoint yet. Do not imply that one exists.
