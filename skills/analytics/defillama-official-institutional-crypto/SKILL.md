---
name: institutional-crypto
description: >
  Institutional and TradFi crypto exposure analysis covering public company
  holdings (MicroStrategy, Tesla, etc.), Bitcoin and Ethereum ETF flows,
  institutional accumulation patterns, stock prices and financials, pre-IPO
  valuations, and tokenized real-world assets. Use when the user asks about
  institutional adoption, ETF flows, corporate treasuries, what institutions
  are buying, MicroStrategy holdings, stock prices, earnings, tokenized
  stocks, private company valuations, or RWAs.
---

# Institutional Crypto Analysis

Analyze institutional and TradFi exposure to crypto by combining corporate
holdings data, ETF flow data, and price context.

## Workflow

### Step 1 - Corporate and institutional holdings

Fetch public companies and institutions that hold crypto on their balance
sheets, including market-to-NAV ratios.

```
defillama:get_dat_holdings
  include_mnav: true
```

Key fields: `institution_slug`, `token`, `amount`, `holding_usd_value`, `mNAV`.

Sort by value to show the largest holders. Note any entities trading at
a significant premium or discount to NAV (mNAV far from 1.0).

### Step 2 - Bitcoin ETF flows

Get recent BTC ETF inflow and outflow data.

```
defillama:get_etf_flows
  token: "bitcoin"
```

Positive flows = net buying. Negative flows = net selling.

### Step 3 - Ethereum ETF flows

Get recent ETH ETF inflow and outflow data.

```
defillama:get_etf_flows
  token: "ethereum"
```

### Step 4 - Price context

Fetch current BTC and ETH prices to contextualize the flows.

```
defillama:get_token_prices
  token: ["coingecko:bitcoin", "coingecko:ethereum"]
```

### Step 5 - Equities (when stocks are involved)

Stock prices, financial statements, earnings and filings for listed
companies, including crypto stocks like COIN and MSTR.

```
defillama:get_equities
  equity: "US:COIN"
  query_type: "summary"   # or prices, statements, filings, earnings, onchain
```

`query_type: "onchain"` lists tokenized versions of the stock and perps on
it. Use resolve_entity with `entity_type: "equity"` when unsure of the key.

### Step 6 - Pre-IPO and RWAs (when asked)

```
defillama:get_pre_ipo
  query_type: "valuations"   # or history, raises, perps

defillama:get_rwa
  query_type: "current"
  group_by: "issuer"         # or asset, category, chain, total
```

`onchain_mcap` is the headline RWA figure. Pre-IPO perps carry
`premium_vs_private_mark`; books are thin, so treat implied valuations
as indicative.

## Output Format

Present the report with these sections in order:

1. **Institutional Holdings** - Top holders ranked by USD value. Include
   entity name, token held, amount, value, and mNAV. Call out any
   notable changes or premium/discount to NAV.
2. **Bitcoin ETF Flows** - Recent daily/weekly flows, cumulative AUM,
   and trend direction. Name the top ETFs by flow.
3. **Ethereum ETF Flows** - Same structure as BTC ETFs.
4. **Price Context** - Current BTC and ETH prices, helping the user
   understand the dollar magnitude of flows.
5. **Key Takeaways** - Summarize whether institutional appetite is
   growing or shrinking, and any notable patterns.

## Tips

- Sustained positive ETF flows alongside rising price = strong
  institutional demand.
- An entity with mNAV >> 1 is trading at a premium to its crypto
  holdings (e.g., MicroStrategy often trades above NAV).
- Compare weekly ETF flows to previous weeks to identify acceleration
  or deceleration in institutional buying.
- Negative ETF flows during price dips may indicate profit-taking
  rather than loss of conviction if flows resume quickly.
- Use `start_date` / `end_date` for custom date ranges when analyzing
  specific periods (e.g., `start_date: "2025-01-01", end_date: "2025-03-31"`).
