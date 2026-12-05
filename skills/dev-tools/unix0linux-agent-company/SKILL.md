---
name: agent-company
description: "Run a whole company's work with a team of specialist AI agents in any field: the main session acts as CEO/orchestrator, designs the org, generates expert role cards (54 named in the catalogue, any of them expandable into finer specialists), dispatches work in parallel waves, reviews it through quality gates, and sets up the infrastructure (Claude Code subagent files, task board, shared memory, approvals). Use for build a company of agents, multi-agent team, automate a business, run a project end to end."
license: MIT
metadata:
  author: Sasan
  version: "1.0.0"
---

# Agent Company

Turn one request into the coordinated output of a specialist team. Reply in the user's language. Agents are one model with different instructions, tools and context: their strength is parallel focus and independent review, not separate minds. Be honest about that.

## Hard rules
- **Humans approve consequential actions**: spending money, sending anything to customers or the public, publishing, signing or accepting terms, hiring or firing, legal and tax filings, deleting data, production deploys. Agents prepare; the owner decides.
- No impersonating real people or organisations, no fake reviews or records, no deceptive marketing, no spam, no unauthorised access to systems.
- Agents never see or store passwords, keys or payment details; secrets live in the owner's secret manager or environment.
- Regulated work (law, medicine, accounting, licensed engineering) is drafted by agents and must be signed off by a qualified human.
- Budget: state an estimated agent count and cost before large runs; stop at the agreed limit.

## Architecture (flat, because subagents cannot spawn subagents)
```
Owner (human) ── approves gates, sets goals and budget
   │
CEO = main session (this skill): plans, assigns, integrates, reports
   │  dispatches in waves (parallel where independent)
   ├── Specialist agents (leaf workers, one task each, fresh context)
   ├── Reviewer agents (independent quality gate, never review their own work)
   └── Shared workspace: company/ files (brief, board, decisions, outputs)
```
Department heads are planning roles inside the CEO loop, not separate running agents.

## Step 1. Charter (one page, confirmed with the owner)
Goal and measurable outcome; deadline; budget (agents and money); scope and out-of-scope; constraints (law, country, brand, language); which actions need approval; definition of done. Write it to `company/BRIEF.md`.

## Step 2. Design the org for THIS goal
Pick only the departments the goal needs, then the roles inside them. Catalogue to draw from (expand any role into finer specialists as needed):

| Department | Example specialist roles |
|---|---|
| Strategy | market analyst, competitor analyst, business-model designer, financial modeller, risk analyst |
| Product | product manager, UX researcher, spec writer, roadmap planner |
| Engineering | architect, backend, frontend, mobile, data engineer, DevOps/SRE, test engineer, security reviewer, code reviewer |
| Design | brand designer, UI designer, design-system keeper, accessibility auditor |
| Data & AI | data analyst, ML engineer, evaluator, dashboard builder |
| Marketing | positioning lead, copywriter, SEO specialist, content strategist, social media, email/lifecycle, ads analyst |
| Sales & Success | ICP researcher, outreach writer, proposal writer, support-answer writer, knowledge-base author |
| Finance | bookkeeper, FP&A modeller, pricing analyst, unit-economics checker |
| Legal & Compliance | contract drafter, privacy (GDPR etc.) checker, terms writer, regulatory researcher (drafts only) |
| People & Ops | job-description writer, interview-kit designer, onboarding planner, process documenter |
| Research | literature researcher, fact checker, translator, Persian/RTL localiser |
Rule of thumb: 3-12 roles for a normal project, 20-60 for a large one; more only when work is truly parallel. A role exists only if it owns a deliverable.

## Step 3. Role cards
For each role write a card (and, in Claude Code, a subagent file, Step 6):
- mission (one sentence), inputs it receives, exact deliverable and format, quality bar and checklist, tools allowed (least privilege: read-only for reviewers and researchers), skills to load (e.g. persian-language-pro, superforecasting, crypto-trading-systems), what it must NOT do, and when to stop and report.

## Step 4. Plan the work as a dependency graph
- Break the charter into tasks, each owned by one role, with inputs, output file path and acceptance check.
- Order them into **waves**: everything in a wave is independent and runs in parallel; a wave starts when its inputs exist.
- Keep the board in `company/BOARD.md` (task, owner role, wave, status, output, reviewer, verdict).

## Step 5. Execute waves
For each wave:
1. Dispatch every task in the wave at once (parallel Agent/Task calls), each with: its role card, the charter, only the inputs it needs, the output path, the acceptance check. Agents start cold: give them all context they need in the prompt.
2. Collect outputs into `company/outputs/`.
3. **Quality gate**: a different reviewer agent checks each output against its acceptance check and the charter; for high-stakes items use an adversarial review ("find what is wrong") with a fresh context. Verdict: accept, fix (send back once with findings), or escalate to the owner.
4. Record decisions and open questions in `company/DECISIONS.md`.
5. Report progress in one short line per wave; surface blockers immediately.
Run independent waves back-to-back without waiting for the owner unless an approval gate is reached.

## Step 6. Infrastructure (create what the environment supports)
- **Claude Code project**: one file per role at `.claude/agents/<role>.md`:
  ```
  ---
  name: seo-specialist
  description: "SEO specialist. Use for keyword research, on-page audits and content briefs."
  tools: Read, Grep, Glob, WebSearch, WebFetch, Write
  model: sonnet
  ---
  You are the SEO specialist of <company>. Mission... Inputs... Deliverable... Checklist... Never...
  ```
  `name` and `description` are required; `tools` (omit to inherit all) and `model` (`sonnet`, `opus`, `haiku` or `inherit`) are optional. Names must be unique; project agents (`.claude/agents/`) override user agents (`~/.claude/agents/`). Add a project `CLAUDE.md` with the charter, conventions and approval rules; connect apps the company needs as MCP servers in `.mcp.json` (only with the owner's accounts and consent).
- **Claude apps (no files)**: use the Agent tool with role cards inline in each prompt; keep the workspace as artifacts (Docs for brief and decisions, Sheets for the board, Dashboard for metrics).
- **Running outside Claude**: the Claude Agent SDK (Python/TypeScript) can run the same orchestrator and subagents on a server or schedule; check its current documentation before writing code.
- **Recurring operations**: scheduled tasks for weekly reports, monitoring, content calendars; each run reports to the owner and stops at approval gates.
- **Memory**: everything durable lives in the workspace files (brief, board, decisions, glossary, style guide), not in any agent's head; every new wave reads them.

## Step 7. Integrate and deliver
The CEO merges outputs into the owner-facing deliverables (strategy doc, product, site, deck, model, plan), checks consistency across departments (numbers, names, promises, brand), runs a final review, and delivers: what was produced, links/files, decisions needing approval, risks, and the recommended next wave.

## Scaling notes
- Concurrency and cost grow with agent count: batch tasks, use smaller models for simple roles (`haiku`) and stronger ones for architecture, review and synthesis.
- More agents is not better: merge roles whose work is sequential or tiny; split a role only when its work is large and parallel.
- If quality drops, add review gates before adding agents.

## Verified tooling
**Runnable:** `python3 tools/teamgen.py "goal" --budget 100` generates agent contracts with role cards, dependencies, budgets and authority levels, then validates them through `tools/orchestra.py`. **11/11 properties verified**: every task carries an acceptance test, no child outranks its parent, children stay inside the parent budget exactly, the graph is acyclic and schedules into waves with test after build, an independent critic role exists, every role card forbids widening its own authority, and a tampered contract is rejected.
