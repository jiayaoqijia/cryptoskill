# Tokenomics Specification

> Metric specification and red-flag set. Version is tracked in [CHANGELOG.md](../CHANGELOG.md), not in this file.
> Companion: [engines/tokenomics-intelligence.md](tokenomics-intelligence.md) is the operating procedure that applies these metrics to a live assessment.
> Scope: token supply, emissions, unlocks, vesting, allocations, utility, value capture, fees/revenue, dilution, float, liquidity, FDV/market cap, scenario analysis and red flags.

## 1. Purpose

The Tokenomics Engine evaluates how a token is issued, distributed, unlocked and consumed, and whether protocol activity translates into value for token holders. It produces tokenomic assessments that feed the scoring model and downstream research.

Two questions are answered separately and never conflated:

1. Protocol usage - is the product actually used? (TVL, fees, volume, users, transactions, retention.)
2. Token value accrual - does that usage accrue value to the token? (fee capture, buybacks/burns, staking yield, treasury capture, governance rights.)

A heavily used protocol can still issue a token that captures little or no value, and a token can show accrual mechanics without real demand. The engine keeps these axes independent.

The engine performs analysis only. It never predicts price, never gives investment advice, and never executes transactions.

## 2. Core Invariant: Usage vs. Value Accrual

The single most important rule of this engine:

- Usage metrics measure demand for the protocol.
- Value-accrual metrics measure whether holders benefit from that demand.
- Record both axes independently; never infer accrual from usage alone, and never infer usage from accrual alone.
- High usage + low accrual = value leaks to non-token parties (red flag).
- Low usage + high accrual = accrual without demand (fragile).
- A token with no utility and no accrual mechanism is a governance/rights-only token; label it as such rather than implying cash-flow value.

Every tokenomic report MUST present a Usage section and a Value Accrual section, side by side, with an explicit divergence note.

## 3. Inputs

### 3.1 Supply and issuance

- Maximum supply, total supply, circulating supply, and circulating/max ratio.
- Emission schedule and inflation rate (annualised), emission curve shape, tail emissions.
- Source of truth: on-chain state + official tokenomics docs (Tier 1), cross-checked against analytics/indexers (Tier 2). Discrepancies recorded.

### 3.2 Allocations and distribution

- Allocation buckets: team, investors, treasury/DAO, ecosystem/grants, airdrop/community, public sale, liquidity, advisors.
- Per-bucket vesting schedule, cliffs, and unlock cadence.
- Insider vs. public-float split; concentration (e.g., top-10 holder share).

### 3.3 Unlocks and vesting

- Unlock calendar: date, absolute amount, percent of circulating supply, percent of total supply, recipient category, and whether already claimed.
- Cliff vs. linear vesting; locked vs. unlocked state; next N unlocks (e.g., 12-month horizon).
- Unlock cliffs are treated as supply-shock risk inputs, not price forecasts.

### 3.4 Utility and value capture

- Utility: governance, staking, fee payment, collateral, gas, access, burn.
- Fee/revenue model: protocol fees, revenue share, buyback-and-burn, treasury allocation, dividend-like distributions.
- Whether each mechanism is ACTIVE (live, on-chain verifiable) or PROMISED (roadmap only).

### 3.5 Market structure

- Market cap, FDV, and FDV/market-cap ratio.
- Liquidity: DEX/CEX depth, major pools, liquidity locked/burned status.
- Float quality: low-float/high-FDV flags; wash-trading suspicion.

### 3.6 Source tiers (per core/evidence-standard.md)

- Tier 1: on-chain supply/lock data, official tokenomics docs, contracts, governance.
- Tier 2: analytics/indexers, auditors, reputable research.
- Tier 3: community/social - leads only, never final proof.

## 4. Workflow

1. Identify token and resolve contract address before any market data (per evidence standard).
2. Ingest supply, emission, allocation, unlock and utility data (Tier 1 primary).
3. Cross-check against Tier 2 analytics; record discrepancies.
4. Compute Usage axis (TVL, fees, volume, users, activity, retention).
5. Compute Value Accrual axis (fee capture, buybacks/burns, staking yield, treasury capture).
6. Build unlock/vesting calendar and dilution schedule.
7. Assess market structure (float, liquidity, FDV/market cap).
8. Run scenario analysis on supply and accrual (Section 7).
9. Flag red flags (Section 8).
10. Emit Tokenomics Report and scoring inputs (Section 6).
11. Record evidence, contradictions and gaps.

## 5. Analysis Dimensions

### 5.1 Supply

Max/total/circulating supply; circulating/max ratio; inflation rate; emission curve; tail emissions. Note whether supply is fixed, inflationary, or deflationary (burns).

### 5.2 Emissions

Annualised emission rate and schedule; whether emissions fund security (staking), incentives (liquidity mining), or teams/treasury. Emissions without corresponding demand are dilution.

### 5.3 Unlocks and vesting

Upcoming unlock calendar with size relative to float; cliff dates; recipient categories. Large upcoming unlocks to insiders are dilution/supply-shock risk inputs.

### 5.4 Allocations and concentration

Allocation breakdown; insider vs. public split; top-holder concentration. High insider allocation with long vesting is lower near-term risk but higher long-term dilution.

### 5.5 Utility

Concrete token utilities and whether they require holding/spending the token. Distinguish utility marketing claims from on-chain-verifiable utility.

### 5.6 Value capture and fees/revenue

Whether protocol fees/revenue accrue to the token (buybacks, burns, dividends, staking yield). Quantify capture rate where possible. Record ACTIVE vs. PROMISED.

### 5.7 Dilution and float

Circulating vs. total supply gap; future dilution from emissions/unlocks; float quality. Low float + high FDV = fragile pricing.

### 5.8 Liquidity and market structure

Depth, pool concentration, liquidity lock/burn status; FDV/market-cap ratio; wash-trading suspicion.

### 5.9 FDV / market cap

Market cap = price x circulating supply. FDV = price x max (or total) supply. FDV/market-cap ratio signals future dilution overhang. Always report both with the ratio.

## 6. Outputs

### 6.1 Tokenomics Report

A structured report containing:

- Supply snapshot (max/total/circulating, inflation, ratio).
- Usage axis (independent).
- Value accrual axis (independent) + divergence note.
- Allocation and concentration table.
- Unlock/vesting calendar with dilution impact.
- Market structure (float, liquidity, FDV/market cap, ratio).
- Scenario analysis (Section 7).
- Red flags (Section 8).
- Evidence, sources, verification states, contradictions, and gaps.

### 6.2 Scoring inputs

Feeds core/scoring-model.md:

- Token value capture (opportunity dimension, weight 10).
- Unlocks/concentration (risk dimension, weight 15).
- Liquidity/manipulation (risk dimension, weight 15).
- Governance/admin controls (risk dimension, weight 10).

Missing supply/unlock data is treated as unknown, never zero risk.

## 7. Scenario Analysis

Scenario analysis stress-tests supply and accrual; it is NOT a price forecast.

- Unlock scenarios: model float impact of upcoming unlocks at various participation/claim rates.
- Emission scenarios: model dilution under current vs. reduced emission schedules.
- Accrual scenarios: model value capture if fees rise/fall or buybacks pause.
- Demand scenarios: model accrual sensitivity to usage changes.
- Each scenario states assumptions, inputs and the direction/magnitude of supply or accrual change - never a price target.

## 8. Red Flags

| Red flag | Why it matters |
| --- | --- |
| High insider allocation + near-term unlocks | Dilution/supply-shock risk to public holders |
| Low float + very high FDV | Fragile pricing; large dilution overhang |
| Emissions without demand | Pure dilution; value accrues to recipients, not holders |
| Usage high but no token accrual | Value leaks to non-token parties |
| Utility claims not verifiable on-chain | Marketing vs. substance gap |
| Liquidity unlocked or concentrated | Exit/manipulation risk |
| Team/treasury control without timelock | Governance/admin risk |
| Supply data discrepancies across sources | Data integrity risk; lower confidence |

## 9. Failure Modes

| Failure mode | Symptom | Mitigation |
| --- | --- | --- |
| Unresolved contract address | Wrong token analysed | Resolve address before any market data; provisional flag if unresolved |
| Stale supply/unlock data | Outdated float/dilution | Timestamp all supply data; refresh per cadence; mark STALE |
| Conflating usage with accrual | Assuming fees = token value | Keep axes separate; require explicit accrual evidence |
| Promised accrual treated as active | Roadmap feature scored as live | Label ACTIVE vs. PROMISED; only ACTIVE counts fully |
| Low-float manipulation | Misleading market cap | Flag low float/high FDV; assess liquidity depth |
| Missing unlock schedule | Hidden dilution | Mark as unknown, never zero; source from Tier 1 |
| Wash-traded volume/fees | Inflated usage axis | Cross-check usage across sources; flag anomalies |

## 10. Verification Rules (engine invariants)

- Resolve the token contract address before linking any market data.
- Cite the source beside every supply, unlock, allocation and accrual claim.
- Keep published_at / event_at / observed_at / updated_at distinct (per core/evidence-standard.md).
- Record ACTIVE vs. PROMISED value-capture mechanisms; never treat promises as live.
- Never infer token value accrual from protocol usage alone.
- Treat missing supply/unlock/accrual data as unknown, never zero.
- Record contradictions across sources rather than discarding them.
- Scenario analysis states assumptions and never outputs price targets.
- Correlation is never reported as causation.

## 11. Related Specifications

- Evidence and confidence standard: core/evidence-standard.md
- Opportunity and risk scoring: core/scoring-model.md
- Discovery engine: engines/discovery.md
- On-chain intelligence: engines/onchain-intelligence.md
- Tokenomics intelligence (existing): engines/tokenomics-intelligence.md
- Security and threat intelligence: engines/security-threat-intelligence.md
- Catalyst and scenario engine: engines/catalyst-scenario.md
