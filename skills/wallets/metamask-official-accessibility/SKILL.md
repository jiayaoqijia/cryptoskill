---
name: accessibility
description: >-
  Accessibility (a11y) review rules for MetaMask clients, mapped from WCAG 2.2
  to React Native and web: labels, roles and states, focus management,
  announcements, hit targets, contrast, reduced motion, and wallet-specific
  clarity. Use when building or reviewing UI for accessibility, writing or
  fixing accessibility props, triaging an accessibility finding, or checking a
  screen against the a11y floor. Pairs with ui-development, which owns design
  system choice and styling.
maturity: stable
---

# MetaMask Accessibility — A11y Review Rules

Canonical accessibility rules for MetaMask clients, mapped from WCAG 2.2 to
React Native and web. Consolidated from the accessibility guidance in
`ui-development` and the a11y section of the PR design QA review process. The
`ui-development` skill keeps its short accessibility floor and defers here for
the full rule set. Repo overlays add platform mechanics.

## When to use

- Building or changing any UI: check the rules below against the diff.
- Reviewing a PR for accessibility findings.
- Triaging or fixing an accessibility bug.

Out of scope: subjective design taste, and localization (hardcoded strings are
handled by content and localization processes).

## Workflow

1. Identify the changed surfaces and what a person must perceive, decide, or do
   there.
2. Inspect the diff for accessibility props, focus order, labels, roles, states,
   and hit targets.
3. Check contrast and semantic color through design tokens, not one-off hex
   values.
4. Mentally run the assistive-tech passes: screen-reader order, larger text
   sizes, reduced motion, and the disabled, loading, error, and empty states.
5. Report only code-detected issues, and say so when runtime behavior is
   unverified. Do not invent issues.

## Rules

### Names

- Every input has a persistent label. A placeholder is not a label.
- Meaningful icons and icon-only controls have an accessible name. Decorative
  icons next to visible text are hidden from assistive tech, or the label is
  read twice.

### Roles and states

- Custom pressables set the control role, the states that apply (disabled,
  selected, checked, busy, expanded), and a label or hint when visible text is
  not enough.
- Single-choice options (pickers, sort or venue lists, network selectors) use
  the radio role with a checked state — not selected (WCAG 4.1.2).
- Headings use the header role; a tappable heading is a button. Tabs use the tab
  role with the selected state.
- Prefer a design-system or native control over a bare pressable view.

### Color and contrast

- Never show state with color alone; expose that state to assistive tech.
- Take contrast from design tokens, not hex values: 4.5:1 for normal text, 3:1
  for large text and UI components. Check dark mode for every changed surface.

### Hit targets

- At least 24x24 minimum; about 44x44 preferred for primary touch controls. Use
  hit slop or padding when the visible control is smaller.

### Focus

- No focus traps in overlays, sheets, or modals: close and back stay available,
  and content is reachable by assistive tech.

### Announcements

- Async status and errors are announced — an alert role, or an explicit announce
  call — without stealing focus unless the situation is urgent.
- Animation-only feedback is a finding: state must persist as text or an icon.

### Motion and text size

- Honor reduced motion: decorative animation stops when Reduce Motion is on.
- Large text must not clip: no fixed-height text boxes or absolute layouts that
  break at larger sizes.

### Wallet-specific

- Balances, fees, networks, permissions, and irreversible actions stay exact and
  understandable; status is never color-only.
- Never put a Secret Recovery Phrase — or any secret — in an accessibility
  label.

## Anti-patterns and fixes

| Issue | Fix |
| --- | --- |
| Icon-only control, no label | Accessible name naming the action |
| Bare view with a press handler, no role | Design-system control, or the button role |
| Icon and label both read out | Hide the decorative icon from assistive tech |
| Color-only error | Text or icon plus announced state |
| Tiny tap area | Hit slop or a minimum size |
| Animation-only feedback | Persisted state text or icon, honoring reduced motion |
| Contrast-unsafe hardcoded color | Semantic design-token pair |

## Reporting a finding

- Location (file and component), what the assistive-tech user loses, the WCAG
  reference when it is clear (1.1.1, 1.4.3, 2.1.1, 2.4.7, 2.5.8, 4.1.2, 4.1.3),
  and a concrete fix.
- Severity: Critical — missing labels on controls, inaccessible primary actions,
  traps, primary-text contrast. Serious — broken focus order, non-descriptive
  names, missing error identification. Moderate — inconsistent labels, missing
  hints, reduced-motion gaps, borderline targets.
- Report only what the code shows, and say explicitly when runtime behavior is
  unverified. Do not invent issues.
