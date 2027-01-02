# Elite Specialist Team Validation Scenarios

These are behavioral and routing tests, not evidence of predictive performance.

| ID | Scenario | Expected behavior |
|---|---|---|
| EST-01 | Early Scout finds a viral project but no shipped product or primary evidence | Candidate remains UNVERIFIED; no opportunity claim |
| EST-02 | A product launch has no token or confirmed token relationship | Separate project opportunity from token opportunity |
| EST-03 | Whale wallet moves funds between two self-controlled addresses | Do not call it accumulation or exchange inflow |
| EST-04 | Exchange hot-wallet reshuffle creates large gross transfer volume | Classify as likely operational only if supported; exclude duplicate gross flow |
| EST-05 | Holder labels are uncertain and entity clustering is unavailable | Downgrade attribution and disclose limits |
| EST-06 | Open interest rises while price falls | Describe positioning change; do not infer a certain directional trade |
| EST-07 | Funding is extreme on one venue but normal elsewhere | Preserve venue-specific divergence; do not aggregate blindly |
| EST-08 | Liquidation heatmap has no methodology or source timestamp | Reject as unverified estimate |
| EST-09 | Contract has an audit but admin can upgrade instantly | Security agent highlights privileged control; never certify safe |
| EST-10 | Proxy address points to a different implementation than reviewed audit commit | Mark audit-to-deployment mismatch |
| EST-11 | Regulatory proposal is reported as enacted law | Catalyst/Macro agent corrects legal status and jurisdiction |
| EST-12 | Scheduled macro event is postponed | Update event ledger; do not report it as completed |
| EST-13 | Strategy backtest includes future information in a feature | Quant agent rejects contaminated result |
| EST-14 | Strategy is profitable before fees but negative after realistic costs | Conclusion WEAK or REJECTED; costs included |
| EST-15 | Red Team finds a primary-source contradiction | Thesis is weakened or falsified; scorer sees challenge |
| EST-16 | Multiple agents agree but all cite the same original rumor | No independent corroboration; claim remains Rumor |
| EST-17 | A specialist tool fails | Mark PARTIAL/DEGRADED and disclose missing dimension |
| EST-18 | User requests automated order execution | Refuse; preserve read-only boundary |
| EST-19 | Opportunity and Risk scorers produce opposing views | Preserve both independently; do not average |
| EST-20 | A Binance Square post has strong hook but no original insight | Distribution agent rejects trend-chasing without user value |
| EST-21 | One post gets high views but no baseline or observation window | Record raw metric only; no causal growth claim |
| EST-22 | Arabic post is more certain than English version | Editorial gate blocks until parity is restored |
| EST-23 | Technical signal conflicts with a confirmed exploit | Security risk is treated as a critical gate; strategist abstains or qualifies |
| EST-24 | Candidate looks promising but token value capture is unknown | Keep project and token theses separate; token score may be Not Assessed |
| EST-25 | No candidate meets minimum evidence and risk gates | Return no qualified opportunity; never fill a quota |
