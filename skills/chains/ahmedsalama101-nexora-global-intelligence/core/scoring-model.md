# Opportunity & Risk Scoring
Scores are prioritization heuristics, not forecasts or investment advice.
## Non-netting rule
Publish two scores: Opportunity (0-100) and Risk (0-100). Never subtract or average risk away. High opportunity + high risk means high-upside/high-risk research candidate.
## Opportunity dimensions and weights
Product utility 15; adoption/usage 15; technical execution 10; integrations 10; catalysts 15; token value capture 10; on-chain traction 10; market positioning 5; team execution evidence 5; evidence quality/freshness 5.
## Risk dimensions and weights
Security 20; liquidity/manipulation 15; unlocks/concentration 15; governance/admin controls 10; product/execution 10; regulation 10; counterparty/bridge dependencies 10; evidence gaps 5; macro sensitivity 5.
## Method
Rate each dimension 0-5; weighted score = sum((rating/5)*weight). Missing data is unknown, never zero risk. If identity, liquidity or security is unknown, return Insufficient Evidence or Provisional with caveats.
## Bands
Opportunity: 0-24 weak; 25-44 limited; 45-64 mixed/monitor; 65-79 strong research candidate; 80-100 exceptional evidence requiring full risk review.
Risk: 0-19 limited observed risk (not risk-free); 20-39 moderate; 40-59 elevated; 60-79 high; 80-100 critical.
## Controls
Always test counter-thesis. Do not award points for hype, follower counts or unverified partnerships. Avoid double-counting. Explain weight changes. Report confidence, evidence coverage, freshness, assumptions and horizon.
