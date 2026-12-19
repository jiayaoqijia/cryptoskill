---
name: polybot-review
description: Review PolyBot shadow (paper) results, strategy performance, AI trade proposals or pending live approvals for credibility and risk before anyone acts on them. Use when asked whether a PolyBot strategy works, whether to promote it from shadow to live, whether to approve a pending AI trade, or before presenting your own PolyBot results.
---

# Review PolyBot results and proposals

A paper PnL is easy to overstate and a live order is hard to undo. Check these in order, say which checks you could not do, and end with a plain recommendation. You review; the user decides and runs any command that moves money.

## 1. What mode produced the numbers?

- `get_config` (MCP) or `polybot config`: `ai_trading_mode`, `require_approval`, risk limits. `get_strategies`: each strategy's `enabled` and `shadow` flags.
- Label every number as **shadow (paper)** or **live**. Do not mix them in one figure.
- `get_shadow_performance` and `db_stats` both sum the `strategy_stats` table in DuckDB over all strategies; despite its name, `get_shadow_performance` does not filter to shadow trades. For one strategy, pass `strategy` to `get_orders` and check its shadow flag.
- `get_strategy_performance`, `compare_strategies`, `analyze_strategy` and `suggest_strategy_improvements` read the same `strategy_stats` table, so they do not separate shadow from live either. `get_strategy_logs` and `get_strategy_signals` read the strategy logs service; when it is not running they return an empty list with an `error` field. Say the logs were unavailable, not that there were none, and list what you could not check.

## 2. How were paper fills simulated?

- The shadow tracker (`src/polybot/core/shadow_tracker.py`) fills at the **signal price** by default (`ShadowFillAssumption.IMMEDIATE`), with no slippage unless `slippage_bps` is set. Real orders cross the spread and may not fill at all on thin books.
- Compare entry prices with the bid/ask at the time (signals carry `bid`/`ask` when the strategy set them). If most fills sit at the mid or better, the paper PnL is optimistic by about half the spread per trade.
- Check fees: Polymarket charges taker fees on some markets (`src/polybot/strategies/fees.py`). A paper edge smaller than spread plus fees is not an edge.

## 3. Is the sample big enough, and was it searched?

- Count trades and distinct markets (`get_positions`, `get_orders`). A handful of trades, or one event's markets, is anecdote.
- Prediction markets resolve to 0 or 1. Open positions marked to the mid say little about the outcome; separate realized PnL on resolved markets from unrealized PnL.
- Ask how many configurations were tried before this one. Parameters tuned on the same period they are reported on overstate the result.
- Look at the strategy's logs (dashboard, or `get_strategy_logs`) for errors and gaps: a strategy that was down half the period did not "avoid losses".

## 4. For a pending live approval or an AI trade proposal

- `polybot mcp pending`: for each item check market, side (`YES`/`NO`), action, size and price against `get_market` and the current book.
- Is the size inside `MCP_MAX_POSITION_USD` and the user's own risk limits (`get_risk_status`)? The daily trade count and daily loss limits are not enforced in code yet ([#36](https://github.com/cryptuon/polybot/issues/36), [#11](https://github.com/cryptuon/polybot/issues/11)), so add them up yourself.
- Is the `reason` specific and checkable (a price discrepancy, a dated poll), or generic? Is the market close to resolution or illiquid?
- Read `polybot mcp audit --tail 50`: what else has this agent done today?
- Recommend approve or reject with reasons. **Never run `polybot mcp approve` yourself**; the user runs it.

## 5. Before promoting a strategy from shadow to live

Recommend promotion only if all hold, and say so explicitly if any does not:

- Enough resolved paper trades across several unrelated markets, with a positive result after spread and fees.
- No unexplained errors in the logs over the period.
- The user has set risk limits for it and knows that promotion is their command: `polybot strategy shadow <name> --disable`. Do not run it for them.

## Write the review

```text
Scope:       <strategy / approval id / proposal>, mode: shadow | live
Data:        <period>, <n> trades on <m> markets, <k> resolved
Result:      realized PnL <x>, unrealized <y>; fill assumption <immediate|midpoint|aggressive>
Costs:       spread and fees considered: <yes/no, estimate>
Risks:       <limits, liquidity, resolution timing, unenforced limits>
Not checked: <what you could not verify>
Verdict:     <keep in shadow | reject | user may consider approving/promoting>, because <reason>
```

This is not financial advice; say so when the user is deciding whether to commit money.
