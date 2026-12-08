# AGENTS.md

Use the skill in SKILL.md for any security or crypto work.

- Entry point: `SKILL.md` (workflow, operating rules, and when to open each file in `references/`).
- Always run the intake (`templates/intake-questions.md`) before taking any action, and never assume the stack.
- Crypto inventory: `python3 scripts/pqc_scan.py <project>`; PQ TLS evidence: `bash scripts/check_pq_tls.sh host[:port]`.
- Track every relevant rule ID in a coverage matrix (`templates/coverage-matrix.md`) and finish with `templates/final-report.md`.

If this folder is installed as a skill inside another repository (for example `.agents/skills/security-pqc-hardening/`), add this line to that repository's root `AGENTS.md`:

```markdown
Use the skill in .agents/skills/security-pqc-hardening/SKILL.md for any security or crypto work.
```

## Working on this repository itself

- Every rule lives in exactly one `references/0[1-8]-*.md` file, with a unique ID, and appears 1:1 in `references/00-master-checklist.md` and `templates/coverage-matrix.md`. Follow `CONTRIBUTING.md`.
- PQC support claims need an official source link and the date it was checked.
- Before committing: `python scripts/build_checklist.py` (regenerate + audit) and `python -m unittest discover -s tests -v`. Scripts stay standard-library-only and read-only.
