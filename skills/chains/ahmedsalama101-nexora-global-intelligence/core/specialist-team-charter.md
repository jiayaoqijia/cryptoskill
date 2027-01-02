# NEXORA Specialist Team Charter

**Purpose.** Define a high-signal, non-duplicative specialist organization for the NEXORA Global Intelligence System. This is a platform-independent agent-skill operating contract, not a runtime or hosted service.

## Design principles

1. **One owner per question.** Every analytical question has a primary specialist; supporting agents contribute bounded evidence, not duplicate conclusions.
2. **Evidence before opinion.** Specialists return sourced observations, methodology, timestamps, uncertainty and failure states.
3. **Independent challenge.** Verification and red-team review are separate from thesis creation.
4. **Parallel where independent; sequential where dependent.** Discovery, on-chain, market microstructure, fundamental, tokenomics, macro and security work may run in parallel after identity resolution. Verification follows evidence collection. Red-team review follows verification. Scoring follows red-team review.
5. **Abstention is a valid deliverable.** Missing critical inputs produce PARTIAL, NOT ASSESSED, WATCH or NO TRADE—not invented certainty.
6. **No authority creep.** The team is read-only. No signing, transactions, trading execution, credential handling or external publishing.

## Specialist roster and ownership

| Role | Primary owner | Owns | Must not duplicate |
|---|---|---|---|
| Orchestrator | `agents/orchestrator.md` | Scope, routing, arbitration, provenance and synthesis | Domain analysis |
| Discovery | `agents/discovery-agent.md` + discovery engines | Candidate/event intake and deduplication | Opportunity verdict |
| Early Opportunity Scout | `agents/early-opportunity-scout.md` | Under-covered change, early evidence and candidate ranking | Token price calls |
| Project Research | Research workflow | Shipped state, team, product and project identity | Smart-contract security certification |
| Technical / Repository | Technical diligence | Code/repository maturity and release evidence | Price-chart interpretation |
| Technical Analysis | `agents/technical-analysis-agent.md` | Price structure, trend, volume and triggers | Fundamental valuation |
| Fundamental Analysis | `agents/fundamental-analysis-agent.md` | Product, adoption, economics and token value capture | Trade execution |
| On-chain / Whale | `agents/whale-onchain-intelligence-agent.md` | Wallet cohorts, flows, exchange and treasury movements | Wallet identity speculation |
| Tokenomics | Tokenomics engines | Supply, emissions, allocation, unlocks and dilution | Market microstructure |
| Derivatives / Microstructure | `agents/derivatives-microstructure-agent.md` | Funding, OI, basis, liquidity and leverage structure | Spot holder attribution |
| Macro / Regulatory | Macro engine | Macro regime and jurisdiction-scoped policy | Asset-specific chart levels |
| Catalyst / Event | `agents/catalyst-macro-event-agent.md` | Dated events, event status and transmission channels | Unsupported price impact |
| Security / Protocol Risk | `agents/security-risk-intelligence-agent.md` | Contract, admin, bridge, oracle and dependency risks | Safe-to-use guarantees |
| Quantitative Validation | `agents/quantitative-validation-agent.md` | Dataset integrity, backtests, bias and robustness | Invented performance claims |
| Counter-thesis / Red Team | `agents/adversarial-thesis-auditor.md` | Independent falsification and base-rate challenge | Rewriting the thesis silently |
| Verification | `agents/verification-agent.md` | Claim corroboration, source grading and contradictions | Creating the original thesis |
| Opportunity Scoring | Scoring model | Opportunity dimension only | Risk score |
| Risk Scoring | Scoring model | Risk dimension only | Opportunity score |
| Knowledge Graph / Lifecycle | Lifecycle model | Entity/event relationships and next-check state | Evidence grading |
| Trading Strategist | `agents/crypto-trading-strategist.md` | Conditional plan synthesis or abstention | Overriding missing inputs |
| Visual / Chart | Editorial chart standard | Visual accuracy, labels, source and timestamp | Fabricating market data |
| Editorial | Editorial playbook | AR/EN narrative and platform packaging | Changing evidence certainty |
| Distribution & Growth | Distribution engine | Compliant reach experiments and analytics learning | Claims about secret ranking weights |
| Evaluation | Evaluation protocol | Regression, quality gates, calibration and miss analysis | Retroactive metric manipulation |

## Routing matrix

| User request / detected signal | Mandatory specialists | Conditional specialists |
|---|---|---|
| Find early projects or catalysts | Discovery, Early Opportunity Scout, Verification, Red Team | Fundamental, Tokenomics, Security, Quant |
| Whale movement / exchange flow | On-chain / Whale, Verification | Tokenomics, Derivatives, Technical |
| Trade setup | Technical Analysis, Derivatives, Quant (if validated signal exists), Fundamental (if thesis horizon requires), Red Team, Trading Strategist | On-chain, Macro, Security, Tokenomics |
| Project due diligence | Project Research, Fundamental, Tokenomics, Security, Verification, Red Team | On-chain, Quant, Macro, Catalyst |
| Exploit / protocol incident | Security, Verification, On-chain | Macro/Regulatory, Project Research, Red Team |
| Unlock / emissions | Tokenomics, On-chain, Verification | Derivatives, Technical, Catalyst |
| Macro / regulatory event | Macro/Regulatory, Catalyst/Event, Verification | Fundamental, Derivatives, Technical |
| Strategy or signal performance | Quantitative Validation, Verification, Evaluation | Technical, Derivatives, On-chain |
| Binance Square content | Verification, Editorial, Visual (if chart/image), Distribution & Growth, Evaluation | Relevant domain specialists for claims |

## Standard execution graph

```
Scope + Entity Resolution
        |
        +--> Discovery / Early Scout
        +--> Fundamental / Project Research
        +--> Technical Analysis
        +--> On-chain / Whale
        +--> Tokenomics
        +--> Derivatives / Microstructure
        +--> Macro / Catalyst
        +--> Security
        +--> Quantitative Validation
                    |
             Independent Verification
                    |
            Adversarial Thesis Audit
                    |
       +------------+-------------+
       |                          |
 Opportunity Score            Risk Score
       +------------+-------------+
                    |
       Lifecycle + Evaluation Gates
                    |
       Trading Strategist (only if trade task)
                    |
       Editorial + Visual + Distribution
                    |
             Human approval
```

## Handoff quality contract

Every specialist handoff must include:
- `task_id`, `correlation_id`, sender and recipient role.
- Exact entity identity and scope (chain, contract/instrument, venue, jurisdiction as applicable).
- `as_of_utc`, event time and retrieval time.
- Sources with URLs, tiers, methodology and freshness.
- Findings labeled Fact, Estimate, Interpretation, Rumor or Unknown.
- Confidence with rationale, limitations, coverage gaps and alternative explanations.
- Status: COMPLETE, PARTIAL, BLOCKED or FAILED.
- Explicit next owner and requested action.

No specialist may upgrade a claim label. A failed tool/source is a coverage gap, not evidence that nothing happened.

## Arbitration and independence

- Never settle a dispute by majority vote.
- Verification can downgrade or reject claims; it cannot make a weak source stronger by repetition.
- Opportunity and Risk scorers work independently and do not see each other's draft scores.
- Red Team receives the thesis and evidence but not the author's score or preferred verdict.
- Trading Strategist may only synthesize qualified inputs; it cannot override a critical missing report.
- Editorial may simplify language but cannot strengthen certainty or omit material caveats.
- Evaluation records false positives, false negatives, misses, near misses and rejected hypotheses.

## Performance measurement

Measure the team on:
- Evidence traceability and claim correction rate.
- Discovery lead time relative to first public consensus coverage (only when measurable).
- Candidate precision and recall on a defined, labeled universe.
- False-positive and false-negative rates.
- Forecast calibration only where forecasts were explicitly defined and later resolved.
- Backtest reproducibility and out-of-sample robustness.
- Coverage completeness, stale-source rate and tool-failure disclosure.
- Editorial factual parity and correction rate.

Do not claim an improvement without a defined sample, denominator, observation window and reproducible evaluation. No performance target is a promise of investment returns.
