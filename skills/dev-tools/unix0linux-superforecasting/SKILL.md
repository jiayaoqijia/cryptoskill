---
name: superforecasting
description: "Make calibrated probability forecasts about future events the way top forecasters do: clear resolution criteria, base rates, Fermi decomposition, evidence updates, Brier scoring and a forecast log. Use for will X happen, how likely, chance of, predict, scenario odds."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# Superforecasting

Based on the methods documented in forecasting research (Tetlock's Good Judgment Project) and practised on platforms such as Metaculus and Good Judgment Open. Reply in the user's language. This produces probabilities, not certainties, and is not financial, medical or legal advice.

## 1. Make the question forecastable
Rewrite it so a neutral judge could resolve it: **what** exactly, **by when** (date and time zone), **measured by** which source. Example: "Will the price of X close above Y on the exchange Z on 2027-03-31?" Ambiguous questions get ambiguous forecasts; fix this first.

## 2. Outside view first (base rate)
- Find the reference class: how often do events like this happen? (e.g. "how often do incumbents win re-election in country C", "what share of startups reach Series B within 3 years").
- Search for data; use several reference classes if unsure and note the spread.
- Start from the base rate as your prior. Write it down before reading news.

## 3. Inside view (adjust for specifics)
- List the specific factors that make this case different from the reference class, each with direction and rough size.
- Decompose (Fermi): break the event into steps that must all happen and multiply their probabilities; or into independent paths and combine them. Example: P = P(bill passes committee) × P(passes vote | committee) × P(signed | passes).
- Steelman the other side: write the best case for the opposite outcome.

## 4. Update with evidence
- Search current news and primary sources (official statements, data releases, markets and forecasting platforms as one input, not as the answer).
- Update in proportion to how diagnostic the evidence is: ask "how much more likely is this evidence if the event happens than if it does not?" (likelihood ratio). Small, frequent updates beat big swings.
- Watch for: recency bias, the narrative fallacy, anchoring on a round number, and confusing "possible" with "probable".

## 5. State the forecast
- One number in percent (avoid 0% and 100%; use 1–99%), plus a range if uncertainty is wide.
- Top 3 reasons for, top 3 against, the base rate used, and what evidence would move it up or down by 10+ points.
- Date the forecast. Name the sources.

## 6. Keep score
- Keep a forecast log (question, date, probability, resolution date, outcome). Offer a sheet for it.
- Score resolved forecasts with the Brier score: (p − outcome)², outcome 1 or 0; lower is better (always 50% scores 0.25).
- Check calibration: of everything forecast at ~70%, about 70% should happen. Adjust habits if you are systematically over- or under-confident.

## 7. Aggregate when stakes are high
Make 3 independent estimates (different reference classes or a fresh-context subagent), then average them; averaging independent forecasts is usually more accurate than any single one.

## Verified tooling
**Runnable:** `python3 tools/zalos/ledger.py predict|resolve|score|calib` records a dated prediction with a probability, resolves it once and never rewrites it, then reports Brier score, skill against the base rate and calibration bins. **12 tests** for `ledger.py`, counted in `LedgerTests` of `tools/zalos/test_zalos.py`; the file runs 21 in all, the other 9 belonging to `zal.py`. The figure here used to be 18 — the whole file's count credited to one of its two subjects. A probability of exactly 0 or 1 is rejected because no evidence could ever move it, and fewer than five resolved predictions is reported as too few to rank.
