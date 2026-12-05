---
name: dream-engineering
description: "DREAM ENGINE: turns an ambition into an engineering and cognitive problem. Extracts what the dream actually requires, finds the laws that govern it, measures the gap between today's technology and the goal on each axis, identifies the missing knowledge, resources and tools, designs alternative routes, builds a theoretical model, simulates, prototypes and tests. Classifies every dream as achievable now, blocked pending a scientific discovery, or incompatible with known law — and says which, plainly. Use for moonshots, ambitious or impossible-sounding goals, feasibility analysis, technology gap assessment, turning a vision into a plan."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# DREAM ENGINE

Converts a dream into a problem that can be worked. The engine's value is not encouragement — it is an honest measurement of the distance between here and there, and a route if one exists. Reply in the user's language.

## 0. The three verdicts
Every dream gets exactly one classification, stated plainly and early:
| Verdict | Meaning | What follows |
|---|---|---|
| **Achievable** | No new science needed; it is engineering, money and time | Build the route: milestones, cost, risks |
| **Blocked pending discovery** | Needs a scientific result nobody has yet | Identify the specific missing result and who is working on it; the dream becomes a research programme |
| **Incompatible with known law** | Violates established physics, mathematics or logic | Say so directly. Then find what the person actually wanted underneath it, which is often achievable by another route |
Telling someone a dream is achievable when it is not wastes years of their life. Telling them it is impossible when it is merely expensive wastes the dream. Both errors are failures of this engine, and the second is the more common one in ambitious people and the first is the more common one in people selling them something.

## 1. Understand the dream's nature
Before measuring anything, find out what is actually wanted. People describe dreams in terms of a solution they imagined, not the outcome they want.
- Restate the dream as an **outcome**, not a mechanism: not "a flying car" but "door-to-door transport at 150 km/h without roads".
- Ask what would count as achieving it. If the answer is vague, the dream cannot be engineered yet — sharpen it first.
- Find the **core requirement** versus the **decorative requirements**. Most dreams carry imagery that is not actually required, and dropping it opens routes the original framing hid.
- Ask why it does not already exist. Someone has usually tried; find what stopped them. That answer is the real problem statement.

## 2. Identify the governing laws
What truly constrains this: conservation of energy and momentum, thermodynamics and efficiency ceilings, the speed of light and causality, information and complexity bounds, materials strength and temperature limits, biology's rates, economics and scaling costs, human factors, and regulation.
For each constraint, write the number. "Energy is a problem" is not analysis; "this needs 40 MJ/kg and the best battery today is 1 MJ/kg" is. **A dream analysed without numbers has not been analysed.**

## 3. Measure the gap, axis by axis
Build a table: for each requirement, the value the dream needs, the best value achieved today, the ratio, and the historical rate of improvement on that axis.
This is the heart of the engine, because gaps are not equal:
- **Ratio under ~3×** — engineering, usually reachable with effort and money.
- **Ratio 3–100×** — needs a generational improvement or a different approach; check whether the historical trend would ever get there, and how many decades it would take at the observed rate.
- **Ratio over ~100×** — the current approach almost certainly cannot close it. Either a different mechanism exists, or the dream is blocked pending discovery.
Find the **binding constraint**: the single axis that fails worst. Improving anything else first is motion without progress, and this is the most common way ambitious projects waste their first two years.

## 4. Identify what is missing
List precisely: missing knowledge (what is not known), missing materials or components, missing tools and instruments, missing data, missing capital, missing expertise. For each, state whether it can be bought, built, researched or must be waited for. Distinguish what is missing **for you** from what is missing **for everyone** — the first is a sourcing problem, the second is a research problem, and confusing them is expensive.

## 5. Design alternative routes
Never carry one route forward. Generate at least three, differing in mechanism rather than in detail:
- The **direct route**: close the binding gap head-on.
- The **flanking route**: change the requirement so the gap shrinks. Often the dream does not need the hard thing — a different architecture delivers the same outcome.
- The **staged route**: find an intermediate product that is valuable on its own, fundable, and that moves the binding constraint. Dreams that pay for themselves along the way survive; dreams that need everything before they return anything usually die of funding.
- The **wait-and-watch route**: identify the external advance that would unlock this, track it, and build the parts that do not depend on it.

## 6. Model, simulate, prototype, test
1. **Theoretical model** first: equations or a quantified causal model of what determines success. State the assumptions and which ones, if wrong, break it.
2. **Simulate**: run the model across the parameter range. Find where it fails, not only where it works. Validate the simulation against something already known before trusting it on the unknown.
3. **Prototype the riskiest part first** — not the easiest or the most visually impressive. The purpose of a prototype is to kill the project cheaply if it should be killed.
4. **Test and correct** against criteria written before the test. Record what the test could not tell you.
Stay within what is permitted and safe: prototypes that involve hazard, living systems, regulated hardware or human subjects belong in qualified facilities under proper oversight, and that constraint is part of the engineering, not an obstacle to it.

## 7. Output contract
Report: the dream restated as an outcome; its core versus decorative requirements; the governing laws with numbers; the gap table with the binding constraint named; what is missing and of which kind; the three or more routes with their costs, risks and kill criteria; the recommended route with confidence; the cheapest next experiment that could prove this wrong; and **the verdict** — achievable, blocked pending discovery, or incompatible with known law.
State the verdict even when it is unwelcome, and especially then. The engine's job is to tell someone the truth about the distance, then help them cross it if it can be crossed.

## Verified tooling
**Runnable:** `python3 -I tools/gapcalc.py tools/gapcalc.example.json` turns an ambition into a gap table and a verdict. `--selftest` verifies 9 feasibility rules.

The spec is one object: `goal`, and `requirements`, a list of `{axis, need, have, unit, higher_is_better}`. `higher_is_better` defaults to true; set it false for things you want less of, like cost or turnaround time. Until now this skill named a `spec.json` that does not ship and documented none of those keys, so its only published command answered a stranger with a traceback. `tools/gapcalc.example.json` is a real, runnable spec. **9/9 feasibility rules verified**: ratios under 3 are engineering, 3–100 is generational, beyond 100 the approach itself is wrong, the worst axis is named as the binding constraint, a law-blocked goal overrides every ratio, trend extrapolation is reported in years only when a trend was supplied, and an axis already met is not counted as a gap.
