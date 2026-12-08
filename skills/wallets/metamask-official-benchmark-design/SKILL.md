---
maturity: experimental
name: benchmark-design
description: Design, run and read one E2E performance benchmark comparison — reference benchmarks before the treatment runs, per-round statistics before pooling, artifacts grouped by timestamp rather than filename order
---

# Benchmark Design

The full statement of the analysis and sort-order rules this skill applies, with worked examples: installed `knowledge/benchmark-statistical-hygiene.md`.

## When To Use

- Writing a new E2E benchmark flow
- Interpreting or presenting benchmark results
- Adding new metrics to existing benchmarks
- Diagnosing unexpected benchmark results

## Do Not Use When

- Adding unit, integration, or correctness E2E tests
- Profiling a single user-reported slowdown: use `extension-profiling`, `selector-antipattern-scan` or `effect-antipattern-scan`
- Writing micro-benchmarks outside the E2E harness
- Deciding whether a benchmark series may raise CI regression alerts: use `benchmark-admission`

## Workflow

1. **Design the flow** — exercise ONE code path the optimization changes per benchmark. Maximize ratio of optimization-affected time to total measured time.
2. **Run reference benchmarks first** in any session — background load and memory pressure inflate variance over a long session and can **invert** treatment effects. If a late round contradicts clean earlier rounds, suspect session degradation before re-running the full suite.
3. **Compute per-round statistics** before pooling, and check each round for stability; set the coefficient-of-variation threshold for a series (one metric of one flow on one browser) from that series' own repeated runs.
4. **Group artifacts by timestamp**, not filename sort order.
5. **Report the primary analysis** fixed before the runs. Show per-round results as sensitivity, with explicit round attribution.

## Flow Design by Optimization Type

Flow shapes and transition counts below are starting points, not measured values.

| Optimization | Code path it changes | Recommended flow |
|---|---|---|
| Selector memoization | State mutations | Multi-confirmation queue |
| Context memoization | Any state update | Account switching cycle |
| HOC stabilization | Route changes | Rapid route cycling (8+ transitions) |
| Dead code removal | Navigation | Return-to-home timer |

## Common Pitfalls

| Mistake | Correct Approach |
|---------|-----------------|
| Benchmark flow that exercises several changed code paths | One changed code path per flow — mixed flows produce ambiguous signal |
