---
name: ac-writing-standards
description: "Writing-standards reference: which standard, style guide or reporting guideline exists, which edition is current, and what each governs - ISO 24495-1 and 24495-2, CMOS, AP Stylebook, APA, MLA, CSE, the Microsoft guide, the Plain Writing Act, WCAG text criteria, PRISMA and the EQUATOR reporting-guideline family - plus done criteria for each stage of the editorial sequence, and the lifecycle frame itself: which editorial pass is allowed to change meaning. Use when asking \"which style guide exists for this\", \"what does ISO 24495-1 / CMOS / AP say\", \"what makes a document done\", \"which editorial pass changes meaning\", \"the editorial sequence\". Not for doing the work itself: writing the brief, drafting, revising, editing or publishing. Those are craft tasks outside this skill."
license: MIT
metadata:
  domain: writing
  status: seedling
---

# Writing Standards

## Overview

The reference layer, not the desk. One leaf maps the domain's standards, style guides and reporting guidelines: names, editions, dates, what each governs. One leaf holds the lifecycle frame — the editorial sequence, and which passes may change meaning — with done criteria per stage. This skill names authorities and finish lines; it never says how to do the writing.

## When to use

- "Which style guide exists for this" and "which edition is current" questions.
- "What does standard X say" questions about the mapped standards.
- Setting done criteria for a document stage or a Definition of Done for a pipeline.
- Lifecycle questions: where a pass sits, which passes may change meaning.

## When not to use

- Performing the brief, the outline, the draft, any revision pass, the copyedit, the proofread or the publish — those are craft tasks outside this skill.
- Choosing between craft procedures for a specific document — outside this skill.

## Precedence

> The deepest loaded instruction governs its uniquely-claimed scope; every `scope:` string is claimed by exactly one file in this tree; no leaf may widen a prohibition declared by an ancestor — leaves narrow, never override upward.

## Subskill index

| Leaf | Task | Trigger |
|---|---|---|
| `subskills/standards-map.md` | Standards, guides, editions, dates | "which style guide exists for this" |
| `subskills/definition-of-done.md` | Editorial sequence; done criteria per pass | "which editorial pass changes meaning" |

## See also

- `subskills/standards-map.md` — the authorities.
- `subskills/definition-of-done.md` — the frame and the finish lines.
