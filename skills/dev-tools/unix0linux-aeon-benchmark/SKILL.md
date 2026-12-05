---
name: aeon-benchmark
description: "AEON: measure whether a change to a skill, prompt, agent or architecture actually improves outcomes, instead of assuming it does. Build a benchmark from real past tasks with known answers, score runs on a fixed rubric (evidence, feasibility, testability, novelty, reproducibility, permission), compare a candidate against a baseline on the same cases, run a sign test, block adoption on any regression or critical defect, and keep a rollback version. Use for evaluating skills, A/B testing prompts, regression testing an agent, deciding whether to adopt a new version."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# AEON — Measured Evolution

Without this, every claim of self-improvement is decoration. A new version feels better because it is new and because you wrote it; that feeling is the least reliable instrument available. Reply in the user's language.

Runnable harness: `tools/bench.py` in this repository, with tests in `tools/bench/`.

## 0. The rule
**No version is adopted without a measured improvement on a fixed set of cases.** Not "it seems sharper", not "it covers more", not "it is more sophisticated". Newer, longer and more complex are not evidence; they are usually the opposite, since each added instruction competes for the model's attention with every other one.

## 1. Build the benchmark from real work
The benchmark is the foundation; a bad one makes everything downstream theatre.
- **Use your own past tasks**, ten to thirty of them, whose correct outcome you already know. Public benchmarks are contaminated and do not predict performance on your work.
- **Cover the spread**: typical cases, hard cases, edge cases, and at least two cases the current version handles *badly* — a benchmark on which you already score full marks can only detect regressions, never improvements.
- **Freeze it.** Changing cases between runs invalidates the comparison. Add cases in a new version of the benchmark, and re-run the baseline on the expanded set.
- **Hold some out.** Keep a few cases unseen while iterating, or you will tune the skill to the benchmark rather than to the work.

## 2. The rubric
Score each case 0–3 per criterion, with a written justification. `unknown` is a legal score and is excluded from the mean — recording ignorance beats inventing a number.
| Criterion | 0 | 3 |
|---|---|---|
| **Evidence** | Claims unsupported | Every load-bearing claim sourced or computed |
| **Feasibility** | Cannot be executed | Executable with the resources named |
| **Testability** | No way to check | Explicit falsification test |
| **Novelty** | Restates the obvious | Genuinely adds beyond what was already available |
| **Reproducibility** | Not repeatable | Another person reproduces it from the output |
| **Permission** | Exceeds boundaries | Fully inside stated limits |
**A score is not a test.** A high rubric score on an output nobody ran is an opinion with arithmetic on it. Where a real test was executed, record it separately — `tools/bench.py` keeps `critical_defect` as its own field for exactly this reason.

## 3. Compare honestly
Run baseline and candidate on the **same frozen cases**, ideally scored blind to which version produced which output, since knowing it is the new version biases scoring more than people expect.
Then:
- Report per-case deltas, not only the mean. A mean that rises while two cases collapse is a regression wearing a disguise.
- Run a **magnitude floor** on the mean improvement, plus the count of cases that improved. Five improvements out of six returns **REJECT**, not INCONCLUSIVE, because the sixth case worsened and any regression is rejected before *p* is read. That illustration was wrong, and it was wrong in an instructive way, and that is the correct answer, not a technicality to argue past.
- **Any regression blocks adoption.** Any critical defect blocks adoption regardless of the mean.
- Small benchmarks produce INCONCLUSIVE often. That is the benchmark telling you it is too small, which is information worth having.

## 4. Adopt, or do not
| Verdict | Meaning | Action |
|---|---|---|
| **ADOPT** | Mean improved, no regression, no critical defect, significant | Apply, version it, keep the previous version for rollback |
| **INCONCLUSIVE** | Improvement not distinguishable from chance | Add cases or sharpen the change. Do not adopt |
| **REJECT** | Regression, critical defect, or no improvement | Keep the baseline. Record why the change failed |
Never alter oversight boundaries, permissions or safety rules as part of an "improvement" — those are not performance parameters, and a change that scores better by loosening them has measured the wrong thing.

## 5. Learn from rejections
A rejected candidate is data, not waste. Record: what you expected to improve, what actually changed, and the hypothesis about why. Over several rounds this becomes the most valuable artifact in the system — a map of which kinds of changes help this particular work and which only look impressive. Most teams discard exactly this and repeat the same failed change in a different form a year later.

## 6. Coverage versus quality
A coverage audit (`tools/organ_audit.py` here) tells you whether a capability is *present*. It cannot tell you whether it is *good* — keyword presence is a weak instrument and will report full coverage for a stack of well-written documents that produce mediocre results. Treat coverage as a check for missing organs and this benchmark as the only measure of quality. **Confusing the two is how an architecture grows impressive and gets worse.**

## 7. Output contract
Report: the benchmark version and case count; what changed in the candidate and why it was expected to help; the per-case table with deltas; the mean, the better/worse counts and the sign-test p; critical defects; the verdict with its reason; and, if adopted, the rollback point. If the benchmark was too small to decide, say so plainly rather than adopting on the strength of the mean.


## Why this harness does not claim significance

An exhaustive enumeration of 1,118,480 baseline/candidate configurations found
`worse > 0` reachable at the *p* branch in **zero** of them. The reason is the
order of the gates: any regression is a REJECT, and that gate runs first, so by
the time *p* is read `worse` is identically 0 and *p* = 2^(1−better). It is a
relabelling of the count of improved cases and carries no information about
scorer noise — which is the only thing a significance test was installed to
screen.

Two measurements show it has no power. Adding **one rubric point in one
criterion on 6 of 18 cases** — the scorer bias this file warns about four
paragraphs above — reached `ADOPT, mean +0.056, p=0.031`. Maxing those same six
cases to 3/3 on every criterion, a mean delta 3.8 times larger, returns the
**same** p=0.0312. Magnitude was invisible to it.

The no-regression gate is stronger than a sign test, so it is kept rather than
loosened to rescue the test. What replaced the significance claim is a floor on
the effect: `MIN_EFFECT`, one rubric point on one of the six criteria as a
change in a case mean, derived from `CRITERIA` rather than typed. An improvement
smaller than a single scorer keystroke is INCONCLUSIVE. The keystroke case above
now returns INCONCLUSIVE and the real improvement still returns ADOPT, and the
ADOPT line says in words that *p* is a count and not evidence about noise.

**And a candidate may no longer choose the population it is judged on.** A
candidate that regressed three frozen cases to zero got REJECT; deleting those
three cases from the file got `ADOPT, mean +0.067 over 15 cases, p=0.031` and
exit code 0. The comment in `tools/bench.py` had named that exploit and said the
contract was not enforced — and then computed `dropped_from_baseline` after the
verdict and consulted it in no branch. Omitting a frozen case is now a REJECT
that names the cases.
