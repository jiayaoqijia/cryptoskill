# Spectra REST API (fallback when the MCP server is not connected)

Base URL: `https://api.spectra.finance` · OpenAPI: `https://api.spectra.finance/api-docs` · No key required.

Network slugs: `mainnet, arbitrum, optimism, base, sonic, hemi, avalanche, bsc, katana, flare, hyperevm, monad, sei` (+ `stellar` via `/v1/stellar/...`).

| Need | Call |
| --- | --- |
| All PT markets on a network | `GET /v1/{network}/pools` |
| One market by pool | `GET /v1/{network}/pools/{pool}` |
| Implied APY history | `GET /v1/{network}/pools/{pool}/implied-apy` |
| Hourly chart: implied APY, IBT rate, volume | `GET /v1/{network}/pools/{pool}/chart` (Stellar: `/v1/stellar/pools/{pt}/chart`) |
| Volume windows | `GET /v1/{network}/pools/{pool}/stats` |
| MetaVaults (all chains) | `GET /v2/metavaults` |
| Wallet positions (EVM, all chains) | `GET /v1/portfolio/{address}` |
| A wallet's open limit orders | `GET /v1/{network}/limit-orders/orders?makerAddress={address}&orderStatus=open,partially_filled` |
| Entry APY and cost of PT and YT positions (EVM) | `GET /v1/{network}/portfolio/{address}/pnl` |
| MetaVault positions | `GET /v2/metavaults/portfolio/{address}` |
| Stellar markets | `GET /v1/stellar/pools` |

## Reading `/v1/{network}/pools`

The response is an array of PTs (futures). Per PT: `symbol`, `maturity` (unix seconds), `underlying`, `ibt` (with `apr.total` = variable APY in percent), `tvl.usd`, `tags` (`stable`, `eth`, `stock`…) and `pools[]`. Per pool: `address`, `ptApy` (fixed APY, percent), `impliedApy`, `lpApy.total`, `liquidity.usd`, `ytLeverage`, `ptPrice.underlying`.

Each PT also carries `figures`: `liquidityUsd` and `tvlUsd` as the app shows them, with their `parts` (`poolsUsd`, `ordersUsd`, `outsideUsd`). On networks with limit orders, `book` summarizes the open ones: `orders`, `liquidityUsd`, per-side `sides`, and `bestAskApy` (the best fixed APY for a PT buyer) and `bestBidApy` (the implied APY a PT seller gets). Prefer `figures` to the pool's `liquidity.usd`, which leaves out limit orders.

- APYs are percent. Treat values above ~200% or pools with under ~$10k liquidity as unreliable.
- Each pool carries `quality`: `{status: "ok" | "anomalous", reasons: [...]}` (`implausible_apy`, `pt_rate_impaired`, `ibt_depleted_pool`). Do not recommend anomalous pools; `GET /v1/{network}/pools?quality=ok` drops them (the `X-Spectra-Quality-Omitted` header counts them).
- Skip `tags` containing `stock` for persons in US, GB, CA, AU, SG.
- Check the `X-Spectra-Catalog-Status` header: `fresh`, `stale` or `partial`. `X-Spectra-Books-Status: unavailable` means the limit-order books could not be read: `book` is null and `figures` count the pools alone.

App link for a market: `https://app.spectra.finance/markets/{app-slug}:{pool}` where app-slug is the network slug except `mainnet→eth`, `arbitrum→arb`, `optimism→op`, `avalanche→avax`. Add `?s=yt` for its yield-trading tab or `?s=lp` for liquidity. The old `/fixed-rate/`, `/trade-yield/` and `/pools/` links redirect there.

```bash
curl -s https://api.spectra.finance/v1/base/pools | jq '[.[] | {pt: .symbol, maturity: (.maturity|todate), fixed: .pools[0].ptApy, liquidity: .pools[0].liquidity.usd}]'
```
