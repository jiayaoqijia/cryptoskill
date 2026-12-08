# Contributing

Thanks for helping keep this skill accurate. Agents follow these files literally, so precision matters more than volume.

## Ground rules

1. **One rule = one ID = one home.** Every rule lives in exactly one layer file (`references/01`–`08`) and appears 1:1 in `references/00-master-checklist.md` and `templates/coverage-matrix.md`.
2. **Use the rule format exactly** (the master checklist is built and checked from it):
   ```markdown
   #### <PREFIX>-<AREA>-<NN> · MUST|SHOULD|MAY[ · scope]
   **Rule:** one concrete, checkable requirement (no generic advice).
   **Why:** one line.
   **Verify:** a command, grep, test, or observable check.
   **Ref:** ASVS 5.0 / MASVS / CWE / API Top 10 2023 / CIS / NIST / RFC IDs.
   ```
   - Prefixes: `XC` (cross-cutting), `MOB`, `FE`, `API`, `SRV`, `DB`, `PQC`, `VER`.
   - `NN` is two digits. **Never reuse or renumber an existing ID.** Retire a rule by marking it `(RETIRED in vX.Y.Z)` in its rule text, and keep the ID.
   - Use RFC 2119 / RFC 8174 keywords.
3. **No deprecated advice:** no MD5 or SHA-1 for security, no RSA < 2048, no TLS 1.0 or 1.1, no ECB, and no pure PQ where hybrid is the norm (unless a mandate such as CNSA 2.0 is named).
4. **PQC claims need a source and a date.** Any statement about library, platform, cloud, or standard PQC support **must** include:
   - an **official source link** (NIST, IETF, vendor docs or release notes; not blogs, unless the blog is the vendor's official announcement),
   - the **date you checked it** (`YYYY-MM-DD`),
   - the **minimum version** it needs.
   If you can't confirm it from an official source, write **UNVERIFIED** and tell agents to check at run time.
5. **Snippets** state their minimum version, and never disable security checks.

## Workflow for adding or changing a rule

1. Edit the right layer file. Never delete a rule or reuse or renumber an ID: to replace a rule, keep it and start its **Rule:** with `DEPRECATED → see <new ID>`.
2. Regenerate the master checklist and the coverage-matrix rows, and run the self-audit:
   ```bash
   python scripts/build_checklist.py           # regenerates references/00-master-checklist.md + coverage-matrix rows, then audits
   python scripts/build_checklist.py --check   # audit only (what CI runs): fails if the generated files are stale
   ```
   The audit checks rule heading format, **Rule / Why / Verify / Ref** on every rule, ID prefix per file, no duplicate IDs, no reference to an undefined ID in any `.md`, `.py`, `.sh`, `.yml`, or `.json` file, and master checklist == layer files == coverage matrix in both directions.
3. If the rule changes when an agent should open a file, or adds a new scope tag, update the "When to open each reference file" table and the relevance shortcuts in `SKILL.md`.
4. If the rule is something `scripts/pqc_scan.py` can detect, add or update a scanner rule (with its `skill_rules` IDs) and a test in `tests/test_pqc_scan.py`. Run `python -m unittest discover -s tests -v`.
5. Add an entry to `CHANGELOG.md` under **Unreleased**.
6. Keep `SKILL.md` under about 500 lines. Put details in `references/`.

## Re-verifying PQC status

PQC support moves fast. When you re-check:
- update the "Last verified" line and the status tables in `references/07-pqc.md` and the PQC table in `README.md`,
- update the badge date in `README.md`, and the version facts the scanner prints (`DEPENDENCIES` notes in `scripts/pqc_scan.py`),
- note in `CHANGELOG.md` what changed (for example "Go 1.27: crypto/mldsa GA").

## Pull request checklist

- [ ] Rule format followed; IDs unique and not renumbered
- [ ] `python scripts/build_checklist.py --check` and `python -m unittest discover -s tests -v` pass
- [ ] Every PQC claim has an official source, a date, and a minimum version (or is marked UNVERIFIED)
- [ ] No deprecated or insecure advice; snippets don't disable security controls
- [ ] CHANGELOG updated

## Code of conduct

Be respectful and constructive. Security disagreements are settled with sources, not seniority.
