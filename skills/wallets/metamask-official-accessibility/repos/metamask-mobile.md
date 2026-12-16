---
repo: metamask-mobile
parent: accessibility
---

# MetaMask Mobile overlay

React Native mechanics for the rules in the base skill.

## Props and roles

- Custom pressables set `accessibilityRole`, `accessibilityState` (`disabled`,
  `selected`, `checked`, `busy`, `expanded`), and an `accessibilityLabel` or
  `accessibilityHint` when visible text is not enough.
- Single-choice options use `accessibilityRole="radio"` with
  `accessibilityState={{ checked }}` — not `selected` (WCAG 4.1.2).
- Headings pass `accessibilityRole="header"`; check the MMDS `Text` component's
  default role in its installed types instead of assuming one. A tappable
  heading is a button.
- Tabs use `accessibilityRole="tab"` with `accessibilityState={{ selected }}`.
- Inline error text gets `accessibilityRole="alert"`.
- Prefer design-system controls over a `View` with `onPress`.

## Announcements

- Announce async status and errors with
  `AccessibilityInfo.announceForAccessibility` — iOS VoiceOver ignores
  `accessibilityLiveRegion`.

## Targets, motion, and text

- Touch targets are about 44x44 (minimum 24x24); use `hitSlop` or padding when
  the visible control is smaller.
- Wire skeletons and motion to `useReducedMotion()` so they stop when Reduce
  Motion is on.
- Support Dynamic Type: no fixed-height text boxes or absolute layouts that clip
  or overlap as text grows.
