# Evidence & Confidence Standard
## Evidence hierarchy
1. Primary on-chain data, verified transactions and contract state.
2. Official docs, repositories, governance, status pages, filings and incident reports.
3. Independent specialist research, analytics, auditors and reputable reporting.
4. Community/social sources: discovery leads only, not final proof.
5. Unattributed claims: unverified until corroborated.
## Verification states
VERIFIED; PARTIALLY_VERIFIED; UNVERIFIED; DISPUTED; FALSE; STALE.
## Time fields
published_at, event_at, observed_at and updated_at are distinct. A recent repost of an old event is not a new catalyst.
## Confidence
High: direct primary evidence and corroboration. Medium: credible evidence but a material check missing. Low: indirect, incomplete, conflicting or weak evidence. Confidence is evidence quality, not probability of price movement.
## Rules
Split compound claims into atomic claims. Resolve contract addresses before linking market data. Cite source beside claim. Record contradictions. Never infer causation from correlation. Exchange inflows do not prove a sale; TVL does not prove revenue; partnership announcements do not prove integration.
## Provider payload integrity
- Verify an aggregate against its own components before using it. A total market cap, dominance figure, index level or protocol total must be reproducible from the components the same provider returns. If it is not, treat the payload as STALE or DISPUTED, re-fetch once, and record the rejection.
- Read the provider's own timestamp on every payload, not only the retrieval time. If that timestamp is older than the freshness class the claim requires, re-fetch. If it stays old, label the data STALE wherever it appears, including in headlines.
- Reconcile a provider aggregate against the sum of its own component rows whenever both are available, for volume, liquidity and TVL. Report both numbers, name the likely cause of a material gap, and never let a reconciled figure be the sole driver of a conclusion.
- Keep the rejected payload in the record. A stale snapshot that was refused is evidence about the source, and it stops the same trap being re-entered on the next run.

## Minimum bar
Exploit impact, funding, supply, unlock, partnership, listing, governance and launch claims require primary evidence or explicit caveat.
