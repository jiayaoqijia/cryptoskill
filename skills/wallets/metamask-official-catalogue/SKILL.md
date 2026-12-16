---
name: catalogue
description: >-
  Routes a task to installed MetaMask skills by checking the full catalogue.
  Use when the engineer or another skill explicitly asks for mms-catalogue,
  optionally requiring named skills.
maturity: stable
base: true
disable-model-invocation: true
---

# MetaMask skill catalogue

## When to use

Run this workflow only when the engineer or a caller skill explicitly asks for `mms-catalogue`. Use the task scope at the point of the call. The caller owns when to route and what to do next.

## Workflow

1. Enumerate the installed `mms-*` skills available to this task. Use the runner's skill listing, and check the runner's installed skill locations when the listing is incomplete, including explicit-only skills that the runner hides. Use installed names and descriptions, resolving duplicate names as the runner does. Do not use a fixed list or fetch uninstalled skills.
2. Select which skill bodies to read:
   - **Default — assess every installed description.** Read each skill whose area the task touches, including partial or uncertain matches. Skip a skill only when the task has no surface for it. Do not read the body of an explicit-only (`disable-model-invocation: true`) skill that the engineer or caller did not name. When its area fits, name it as available on explicit request instead.
   - **Always include named skills.** Read the named bodies regardless of relevance or explicit-only policy, in addition to the default selection. Treat the names as a minimum, not a filter.
3. Read each selected body once per call. Reuse bodies already read and still in context, including this skill and the caller. Use the runner's skill loader when available; otherwise read the installed skill file directly. Do not restart the caller or run a nested catalogue call from a skill body read during routing.
4. Follow the selected guidance that applies to the current task. Prefer installed `mms-*` guidance over equivalent guidance outside the catalogue. Exception: when the engineer explicitly named the other skill, follow it for that job. Reading a body does not authorize its workflow or satisfy a trigger that requires an explicit request for that workflow.
5. Return control to the caller. In the caller's normal output, name each relevant explicit-only skill left unread as available on explicit request, and name any known relevant or explicitly required skill that is unavailable or cannot be read. Do not claim it was applied, and do not block solely because it is missing. If you could not inspect the full installed catalogue, say so in that output.
