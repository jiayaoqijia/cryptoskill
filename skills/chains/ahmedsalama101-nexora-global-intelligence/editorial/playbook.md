# NEXORA Editorial Playbook

**Purpose.** Turn verified NEXORA findings into short-form, copy-ready publishing output for Binance
Square and general social channels, in Arabic and English, without hype and without breaking the
evidence contract.

**Inputs.** A verified claim set from `core/evidence-standard.md` and `core/operating-protocol.md`,
independent opportunity and risk scores from `core/scoring-model.md`, a counter-thesis, timestamps,
source URLs, and the target audience and language.

**Outputs.** A short-form post (Arabic and/or English), an optional long-form expansion, and a
publish-readiness record showing which gates passed.

**Owner.** Editorial role under the orchestrator (`agents/orchestrator.md`). Editorial may restate
verified findings; it may not create, upgrade or soften them.

**Hard rule.** Editorial is a formatting and compression layer, not an analysis layer. If a fact is
not in the verified claim set, it does not appear in the post.

---

## 1. Short-form first

Short-form is the default output, not a summary of a longer piece.

**Structure (in this order):**

1. **Hook line** — the material change, stated as fact, with no adjectives.
2. **What happened** — one or two sentences, with the event timestamp.
3. **Why it matters** — the mechanism, explicitly labeled as interpretation.
4. **Evidence** — source and timestamp.
5. **Scores** — Opportunity and Risk, or `Not Assessed`.
6. **Counter-thesis** — one line, mandatory.
7. **What to watch** — the next observable trigger and its date.
8. **Disclosure and disclaimer** — one line.

**Length discipline.** Short-form target is 120-250 words per language. If the material cannot be
stated in that space, the finding is not ready for short-form; escalate to long-form and say so.

**Mobile formatting.**
- One idea per line. No paragraph longer than three lines.
- Numbers formatted identically in both languages, using Latin digits.
- Tickers in the form `$TOKEN`, contract addresses in code formatting and never split across lines.
- Maximum two emojis per post, never inside a factual sentence, never as a substitute for a number.
- No wall-of-hashtag endings. Zero to three hashtags maximum.

---

## 2. Arabic and English parity

Arabic and English are **separate editions**, not a translation of one another.

### 2.1 Parity rules

| Rule | Requirement |
| --- | --- |
| Fact parity | Identical set of verified facts. No fact may appear in one edition only. |
| Number parity | Identical values, units and bases. Same rounding, same snapshot time. |
| Score parity | Identical Opportunity and Risk values, or `Not Assessed` in both. |
| Caveat parity | Every limitation, gap and confidence downgrade appears in both editions. |
| Counter-thesis parity | The same objection, at the same strength, in both editions. |
| Disclosure parity | Same disclosure statement, translated, not abbreviated. |
| Timestamp parity | Same UTC instant. If a local time is shown, it is labeled with its timezone. |

### 2.2 Arabic edition specifics

- Standard Modern Arabic (MSA), clear and contemporary. No regional dialect unless the audience
  explicitly requires it.
- Do not transliterate English idioms. Render the meaning. "Moon" is not a term; state the claim or
  omit it.
- Keep Latin script for tickers, contract addresses, protocol names, chain names and product names
  that have no established Arabic form. Introduce an Arabic rendering once, with the Latin name in
  parentheses on first use.
- Numbers use Latin digits with Arabic text; percentage signs and decimal separators follow the
  surrounding convention consistently within the post.
- Right-to-left layout: never place a contract address or ticker inside RTL text without code
  formatting, or it will render reversed.
- Avoid gendered or plural ambiguity in financial terms; prefer precise constructions.

### 2.3 Parity check before publishing

Run this diff mentally for every pair:

1. Count the facts in each edition. They must match.
2. Extract every number. They must match exactly.
3. Extract every score. They must match.
4. Extract every caveat and hedge. The weaker hedged statement must not be dropped.
5. Read the Arabic edition alone and ask: does it imply more certainty than the English? If yes,
   weaken the Arabic.

An edition that fails parity is not published. Fix the stronger edition instead of weakening the
weaker one only in appearance.

---

## 3. Copy-ready formatting

Output must be paste-ready with no editing.

- Provide the post body as a single block, with no editorial commentary mixed in.
- Put metadata (language, as-of timestamp, scores, sources) in a clearly separated block below.
- Never embed a claim inside a hashtag, an image alt text, or a link preview title.
- Links: one canonical source link per claim, placed adjacent to the claim, not clustered at the end.
- No placeholder text, no `[insert]`, no `TODO`, no unfinished sentences.
- If a required field is unknown, write `Not Assessed` or `Unknown` explicitly. Never leave blank.

**Standard metadata block:**

```
language: ar | en
as_of: YYYY-MM-DD HH:MM UTC
opportunity_score: NN | Not Assessed
risk_score: NN | Not Assessed
confidence: low | medium | high
sources:
  - URL (tier, event_time)
disclaimer: Informational research only. Not investment, legal, tax or security advice.
```

---

## 4. Visuals and chart verification

Visuals are claims. They are verified like claims.

1. **Every chart states its source, its metric definition, and its as-of timestamp.** A chart without
   an as-of timestamp is rejected.
2. **Axis honesty.** No truncated y-axis on a level series unless the truncation is labeled. No
   logarithmic scale on a series where linear is the norm, unless labeled.
3. **No stacked-decoration.** No candlestick images with motivational overlays, no "breakout"
   arrows implying prediction, no red/green coloring that encodes sentiment rather than direction.
4. **Supply charts must state basis.** A pie of allocation is meaningless without labeling
   circulating, locked, team, investor and treasury segments, and the total-supply denominator.
5. **Unlock charts must show** the unlocked amount, percent of circulating supply, percent of total
   supply, recipient class, and the date. See `engines/catalyst-scenario.md`.
6. **Screenshots of dashboards** must show the provider name and the retrieval time.
7. **Never fabricate or illustratively "mock up" a chart.** If data is unavailable, publish the
   numbers as text or publish no chart.
8. **Alt text** carries the same factual content as the chart, so the claim survives when the image
   fails to load.
9. **Copyright and licensing.** Do not republish a provider's chart without checking reuse terms.
   Prefer reproducing the underlying numbers in your own format.

---

## 5. Policy, monetization and disclosure

These are three different things and must never be conflated.

| Concept | Definition | Required treatment |
| --- | --- | --- |
| **Platform policy** | Rules of the publishing surface (Binance Square, X, etc.) | Comply. Policy limits are not editorial choices |
| **Monetization** | Rewards, tips, affiliate revenue, sponsorship tied to the content | Disclose in the same block as the claim it affects |
| **Position disclosure** | NEXORA, the author, or an affiliated party holds the asset discussed | Disclose plainly, including size band if material |

**Rules:**

1. Sponsored, affiliate or reward-linked content must carry the disclosure **before** the claim, not
   in a footer.
2. A held position does not disqualify coverage, but it changes the required framing: the
   counter-thesis must be at least as strong as the thesis when a position is held.
3. Platform monetization programs may restrict certain content classes. Check the current program
   terms; do not assume.
4. Never state or imply that a post is endorsed by, or affiliated with, a project, an exchange or a
   platform unless there is a written agreement.
5. Never present promotional content as research. Research and promotion are separate artifacts.
6. Engagement-bait constructions (" RT if you agree", "follow for more alpha") are prohibited in
   research output.

---

## 6. Anti-hype rules

**Prohibited constructions:**

- Price targets, price predictions, or implied return expectations of any form.
- "Guaranteed", "risk-free", "can't miss", "next 100x", "to the moon", "sure bet".
- Urgency manufactured by countdown language without a real dated catalyst.
- Superlatives without a comparison basis: "best", "largest", "fastest" require a stated metric,
  source and date.
- Presenting an incentive-driven metric as organic demand.
- Presenting a narrative as a catalyst. See `core/operating-protocol.md` §7.
- Citing a single anonymous social source for a consequential claim.
- Omitting the risk score while publishing the opportunity score.

**Required substitutions:**

| Instead of | Write |
| --- | --- |
| "Huge breakout incoming" | "TVL rose from A to B between X and Y (source, timestamp). Mechanism: ..." |
| "Big unlock tomorrow — bullish" | "N tokens unlock on DATE, P% of circulating supply. Supply event; demand offset: [named mechanism or none]" |
| "Huge volume surge" | "24h volume rose X% versus the 30-day mean (source, timestamp)" |
| "Team delivered again" | "Commit merged on DATE implementing X (link)" |

---

## 7. Quality rubric

Score the draft before publishing. Any gate failure blocks publication.

| # | Gate | Pass condition |
| --- | --- | --- |
| 1 | Fact integrity | Every factual sentence traces to a labeled claim in the verified set |
| 2 | Labeling | Facts, estimates, interpretations and rumors are distinguishable in the text |
| 3 | Timestamps | Every number and every event carries a UTC as-of time |
| 4 | Score integrity | Opportunity and Risk both present, both independent, neither netted |
| 5 | Counter-thesis | Present, specific, and at least as strong as the thesis |
| 6 | Invalidations | At least one observable trigger with a date |
| 7 | Parity | Arabic and English editions pass the §2.3 diff |
| 8 | Visual integrity | Every chart passes §4 |
| 9 | Disclosure | Monetization and position status correctly handled per §5 |
| 10 | Anti-hype | No prohibited construction from §6 |
| 11 | Copy-ready | No placeholders, no blanks, no unresolved brackets |
| 12 | Disclaimer | Standard disclaimer present in both editions |

**Rubric scoring for quality tier:**

- **A — publish.** All twelve gates pass.
- **B — publish with edit.** One non-factual gate fails (formatting, length, emoji count).
- **C — hold.** Any of gates 1-9 fails. Return to the orchestrator.
- **D — reject.** Fabrication, undisclosed position, or a prediction presented as expectation.

---

## 8. Failure modes

| Failure | Detection | Required behavior |
| --- | --- | --- |
| Hype creep during compression | Rubric gate 10 fails | Rewrite from the verified claim set, not from the draft |
| Arabic edition sounds more certain | Parity diff §2.3 step 5 | Weaken the Arabic to match the English certainty level |
| Score published without risk | Gate 5 | Block publication |
| Chart without timestamp | Gate 8 | Remove chart or add the timestamp from source data |
| Placeholder left in copy | Gate 11 | Replace with `Unknown` or remove the sentence |
| Undisclosed affiliation | Gate 9 | Add disclosure before the affected claim, or withdraw |
| Narrative published as catalyst | `core/operating-protocol.md` §7 | Relabel as narrative and remove date language |

---

## 9. Handoffs

- **From** orchestrator and verification (`agents/verification-agent.md`): the verified claim set,
  scores, counter-thesis and timestamps.
- **To** the human owner: the final copy-ready editions plus the metadata block. Publication requires
  human approval.
- **To** `evaluation/quality-gates.md`: the completed rubric record.
- **To** `editorial/output-standard.md`: any new formatting convention discovered during production,
  proposed as a change rather than applied silently.
