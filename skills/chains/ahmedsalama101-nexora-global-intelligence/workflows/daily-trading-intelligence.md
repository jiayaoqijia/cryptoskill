# Daily Trading Intelligence Workflow

## Objective
Perform a fresh, broad-market search every day to find the strongest evidence-supported, risk-defined setups and maintain a watchlist of emerging assets. The workflow is research-only: it never executes orders and does not promise a trade every day.

## Daily sequence
1. **Refresh the universe:** scan CEX spot/derivatives and DEX pools across supported chains; include large, mid, small and emerging tokens, not just trending/top-cap assets.
2. **Discover independently:** combine broad market indexes, exchange feeds, on-chain pool/trade data, protocol/sector dashboards, project release/governance channels, unlock calendars, security feeds and macro/regulatory sources. Treat social buzz, boosts and influencer calls as leads only.
3. **Normalize and deduplicate:** resolve canonical asset, chain, contract, pair and venue; merge duplicate signals and preserve original event timestamps.
4. **Apply hard filters:** identity, data freshness, liquidity/depth, spread, slippage, manipulation signals, contract permissions, holder concentration, token supply/unlocks and known security issues.
5. **Dispatch specialist analysis in parallel:** assign the Technical Analysis Agent to validate multi-timeframe structure, volume, volatility, liquidity, triggers and invalidation; assign the Fundamental Analysis Agent to assess product/adoption, protocol economics, token value capture, supply/dilution, governance, security and catalysts. Add on-chain, quantitative, macro and security specialists where material.
6. **Verify and challenge:** independently verify consequential claims, preserve source labels, and require a counter-thesis. Do not resolve specialist disagreement by averaging or majority vote.
7. **Strategist synthesis:** pass the completed reports to the Crypto Trading Strategist. It must reconcile technical/fundamental conflicts, assess costs and liquidity, and return LONG, SHORT, WATCH — WAIT FOR TRIGGER or NO TRADE. Missing critical inputs force WATCH/NO TRADE.
8. **Build conditional plans:** only for qualified candidates, define entry zone, observable trigger, stop, targets, R:R, sizing formula, management and invalidation. Reject plans that cannot be calculated from current verified data.
9. **Select:** publish at most three qualified plans. Keep WATCH candidates separate. If no candidate qualifies, publish NO TRADE TODAY with reasons and next triggers.
10. **Monitor:** re-check open thesis conditions and watchlist triggers using fresh data; explicitly mark stale, triggered, invalidated or expired ideas.
11. **Audit:** append all calls and outcomes to the validation log. Do not erase losing calls or count untriggered ideas as wins.

## Daily report
- Scan coverage: venues, chains, sectors, sources and retrieval time; disclose what could not be scanned.
- Best qualified setups (0–3), with complete trade plan and evidence.
- Watchlist (candidates that need a trigger or more evidence).
- Rejected candidates and the material reason (e.g. liquidity, contract risk, stale data, poor R:R).
- Market regime and correlated exposure warning.
- Next review time and specific trigger conditions.

## Quality rule
The goal is not to fill a daily quota. It is to find the best setup in the available scanned universe while protecting against false discovery, thin liquidity, scams, manipulation and poor execution. If coverage is incomplete, label the scan DEGRADED and do not claim to have searched the entire market.
