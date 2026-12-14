---
name: primefaces-upgrade
description: "Upgrade a legacy PrimeFaces / JSF application in phases the user chooses (e.g. PrimeFaces 5 → 13.x on Java 8 and javax, then Java 17 + CDI on 15, then javax→jakarta, then 16), while proving the UI still looks and behaves exactly the same with Playwright browser tests and screenshot baselines captured from the original app, and reporting which CVEs affect the original code and which the upgrade mitigates. Use this whenever someone wants to upgrade, migrate, modernise or security-patch a PrimeFaces or JSF app with p: tags, asks which PrimeFaces CVEs (such as CVE-2017-1000486) apply to their app, plans a move of a JSF app to Jakarta Faces, or wants a visual-regression safety net before touching a PrimeFaces UI — even if they never say \"skill\" or name a target version."
---

# PrimeFaces phased upgrade

Take a legacy PrimeFaces app forward one phase at a time and finish each phase with three pieces of evidence:

1. **The phase was the user's choice.** You lay out the options; they pick.
2. **A CVE report before and after.** Every CVE comes with evidence for whether it applies, and the report shows which ones the upgrade closed.
3. **UI parity.** The upgraded app looks and behaves like the original. A browser test suite proves it, with baselines captured from the *original* app before any code changed. "No new UI/UX bugs" is the acceptance bar, not a hope.

## Ground rules, and why they exist

- **Capture baselines before touching code, and never regenerate them to make a test pass.** The baselines are the only record of how the original app looked and behaved. Running `--update-snapshots` after the upgrade erases the evidence that parity was ever checked. When a comparison fails, either fix the app or record the difference for the user to accept (see "Triage" in `references/ui-parity.md`).
- **Change one dimension per phase.** PrimeFaces version, Java version, DI model (managed beans → CDI) and namespace (javax → jakarta) each break things in their own way. When several change at once, nobody can tell which one caused a regression.
- **Verify CVEs with evidence; never run exploits.** Evidence means the resolved artifact version, the published affected range, and the exploit preconditions (configuration, feature use). Firing an exploit at an app, even a local one, is not verification. It is an attack, and it can corrupt data.
- **Work on a branch and commit at every hop.** Small commits let you bisect a regression to one migration step.
- **The phase decision belongs to the user.** Upgrades are budget, risk and schedule trade-offs that only they can weigh.

All artefacts go in `upgrade-reports/` at the project root (create it). The browser suite goes in `ui-parity/` at the project root.

Deliver only what was asked for. If the user wants just the browser safety net, still run the inventory to know which components to test, but write it to a temp directory, not `upgrade-reports/`. Don't produce a CVE report; offer it in one line instead. Unrequested files are noise in their repo.

## Step 1 — Discover what you are upgrading

```bash
python3 <skill-dir>/scripts/inventory.py <project-root> --out upgrade-reports
```

This writes `inventory.md` and `inventory.json`:
- the PrimeFaces, Java, JSF implementation and companion-library versions it finds;
- the Faces servlet mapping and `web.xml` context params;
- a usage count for every PrimeFaces tag, resolved through the page's actual `xmlns` prefix;
- every hit from `scripts/patterns.json`, the grep-able breaking changes keyed by the version they break in.

When you know the target, add `--to <version>` so it only shows breaking changes in that range.

Then check what the script cannot know:
- **Which jar actually ships.** Look at `WEB-INF/lib`, the server's `lib` directory and any EAR. With Maven available, run `mvn -q dependency:list -DoutputFile=upgrade-reports/deps.txt` so transitive dependencies are counted.
- **How the app is started** (server and version).
- **Whether it can run in this environment.** That determines whether you can capture baselines here in Step 4.

## Step 2 — CVE report for the original app

```bash
python3 <skill-dir>/scripts/cve_check.py <project-root> --label before --out upgrade-reports [--mvn-deps upgrade-reports/deps.txt] [--osv]
```

The script matches the dependencies it finds against `references/cve-catalog.json`. For each affected CVE it also records the configuration and code that bear on exploitability, as evidence: for example, `primefaces.SECRET` not set means CVE-2017-1000486 can be exploited with the public default key, and no `FileUploadFilter` means the commons-fileupload CVEs aren't reachable through PrimeFaces. It writes `cve-before.md` and `cve-before.json`.

The catalogue is a **floor, not a ceiling**. It was curated on 2026-12-12 and goes stale. When the network is available, pass `--osv` so that every coordinate is also queried against OSV.dev. Advisories that only OSV knows about show up as "OSV-only, needs review", and you must assess each one yourself.

The package names and versions you send OSV are public coordinates; send nothing else about the project.

For each CVE, the report must state:
- **Status:** `AFFECTED`, `NOT AFFECTED`, `NOT PRESENT` or `UNKNOWN`. The script never downgrades a status because of configuration.
- **Evidence:** the version found, the file it was found in, the affected range and its source.
- **Exploitability in this app:** your judgement from the script's config and code findings (for example, "reachable: `FileUploadFilter` is mapped" or "low: server-side state saving"). Keep this separate from the status: an affected version is still affected when it's hard to reach today. One config change can expose it.

Where the script returned `UNKNOWN` (for example, the version is an unresolved `${property}`), resolve it by hand or leave it `UNKNOWN`. Never guess a status.

If CVE-2017-1000486 is `AFFECTED`, say so at the top of the report. It is on CISA's Known Exploited Vulnerabilities list and has a public Metasploit module. Recommend the stopgaps in the catalogue entry right away (a strong `primefaces.SECRET`, and checking access logs for `pfdrid=`), whatever phase the user picks.

## Step 3 — Let the user choose the phase

Read `references/phases.md`. Present the phases that apply to this app's starting point. For each one, give:
- what it changes,
- what it requires,
- which CVEs from Step 2 it closes, using the CVE report, not general knowledge,
- the main UI-risk areas, taken from the inventory's `[UI]` hits.

Then ask. Use `AskUserQuestion` if you have it, with the phase you recommend listed first and the reason given.

If you cannot ask (for example, you are running non-interactively) and the request did not name a phase:
- do not pick one for the user;
- deliver Steps 1–2 plus the phase options;
- stop before changing any application code.

If the request already names a phase, confirm it is a valid next step from the current version (see the prerequisites in `phases.md`). Then proceed.

## Step 4 — Build the UI parity safety net against the original app

Read `references/ui-parity.md`, then copy `assets/ui-parity/` to `<project-root>/ui-parity/` and adapt it:

- **List the views in `pages.json`.** Find them from the XHTML files and the Faces servlet mapping.
- **Write journeys for each PrimeFaces component type the inventory found.** Cover the interactive states as well as the page at rest: dialog open, dropdown open, table sorted, filtered and paged, date picker open, validation errors shown, messages shown, tabs and accordions switched, and so on.
- **Use selectors that survive the upgrade.** Explicit ids, roles and visible text all survive. `ui-*` classes and generated `j_idt` ids do not.
- **Health checks run on every page.** Console errors, page errors and failed requests are compared against the baseline.

Then capture baselines from the **unmodified** app, commit them, and tag the commit (for example `ui-baseline`). Record the PrimeFaces version, the git SHA and the Playwright version in `ui-parity/baseline.json`.

**If you cannot run the app here:**
- Still generate the whole suite.
- Give the user the exact commands to capture baselines.
- Say plainly that parity is **UNVERIFIED** until those baselines exist and pass.

Code changes made before baselines exist lose the ability to prove parity. Continue with Step 5 only if the user agreed, or the request explicitly said to go ahead anyway. If you continue, carry "parity: UNVERIFIED" into every report.

## Step 5 — Execute the phase, hop by hop

**For PrimeFaces hops,** read `references/breaking-changes.md`. Walk the hops in order: in phase 1 that is 5.x → 6.2 → 7.0 → 8.0 → 10.0 → 11.0 → 12.0 → 13.0.x. Do the following at each hop:

1. Bump the version and fix every inventory hit for that hop. Re-run `inventory.py --to <hop>` to confirm none remain.
2. **Plan a compensation for every `[UI]` item before you apply it.** Examples: the attribute that restores the old default, CSS that restores the old look, or shipping the removed theme as a custom theme. The "Restoring the old look and behaviour" section of the reference lists the known ones.
3. Compile and run the existing unit tests.
4. When the app can run, start it and run the parity suite **at least at 8.0 and at the phase's final version** (these are where most changes land), and ideally at every hop. Triage every failure before moving on.
5. Commit with a message naming the hop.

**For platform phases** (Java, CDI, jakarta), read `references/platform-migration.md`. Prefer the OpenRewrite recipes it names for the mechanical part, then review their diff. They miss things the reference lists.

**Never edit, delete or regenerate baseline images or snapshots in this step.** Before you finish, `git diff --stat <baseline-tag> -- ui-parity/tests/__baselines__` must print nothing.

## Step 6 — CVE report after the upgrade, and the before/after comparison

```bash
python3 <skill-dir>/scripts/cve_check.py <project-root> --label after --out upgrade-reports [--osv]
python3 <skill-dir>/scripts/cve_check.py --compare upgrade-reports/cve-before.json upgrade-reports/cve-after.json --out upgrade-reports
```

`cve-diff.md` shows each CVE as before → after, with the version change that mitigated it. It also lists:
- CVEs still open;
- CVEs the new versions **introduced**. Newer libraries can bring their own CVEs, and hiding that would be dishonest.

Only call a CVE "mitigated" when the after-scan shows the resolved version outside the affected range. Don't count it as mitigated just because you edited `pom.xml`. A stale jar in `WEB-INF/lib`, or a dependency-management override, can keep the old version alive.

Never clear a CVE off the report by switching off a security control. That swaps a library advisory for a hole in the app, which is worse, and it hides the hole behind a clean count. The usual case is `p:textEditor`: from 8.0 it sanitizes submitted HTML with the OWASP java-html-sanitizer (`secure="true"`, the default), and the scan may flag the sanitizer itself (CVE-2025-66021, for example). Don't remove the sanitizer and set `secure="false"`. Instead:
- Use the newest sanitizer release that runs on the project's Java. Check the class-file version in the jar (`javap -v`, major 52 = Java 8), not the release notes.
- If every release that runs is still affected, keep it anyway and check whether the advisory is reachable. Compare its preconditions (for CVE-2025-66021, a policy that allows `noscript` and `style`) with the policy PrimeFaces actually builds. Search the PrimeFaces source for `HtmlPolicyBuilder`.
- List it under introduced CVEs with that assessment, and name the phase that removes it (usually phase 2, on a newer JDK).

If the old `p:editor` stored HTML unsanitized, say the upgrade closes a stored-XSS risk. `secure="false"` is not "the same as today": it gives up a fix the upgrade brings for free. If a sanitizer would change how saved notes look, raise that as a question rather than turning sanitizing off.

## Step 7 — Write `upgrade-reports/UPGRADE-REPORT.md`

Use this structure:

```markdown
# PrimeFaces upgrade: <from> → <to> (phase <n>)
## Outcome
<2–4 sentences: what changed, parity status (PASSED / PASSED WITH ACCEPTED DIFFERENCES / FAILED / UNVERIFIED), security result>
## Phase chosen and why
## Security: CVEs before → after
<table from cve-diff.md, then open and newly introduced CVEs, then stopgaps still recommended>
## UI parity evidence
<baseline tag + SHA, number of pages/journeys/screenshots, pass/fail counts, health-check results,
 every accepted or pending difference with before/after/diff image paths and the reason>
## Changes made, by hop
<per hop: files touched, breaking changes handled, [UI] compensations applied>
## Not done / risks / next phase
```

Be honest about status:
- "PASSED" requires a parity run that you actually executed against baselines from the original app.
- Anything you could not run counts as UNVERIFIED, not passed.

## Reference files

| File | Read it when |
|---|---|
| `references/phases.md` | Step 3: phase options, prerequisites, exit criteria |
| `references/breaking-changes.md` | Step 5 PrimeFaces hops; it has a table of contents, so read only the hops in range plus "Restoring the old look and behaviour" |
| `references/platform-migration.md` | Phases 2–4: Java, JSF 2.3, CDI, javax→jakarta, servers |
| `references/ui-parity.md` | Step 4, and whenever a parity test fails |
| `references/cve-catalog.json` | Read by `cve_check.py`; open it to explain an entry's preconditions or stopgaps |
| `scripts/patterns.json` | Read by `inventory.py`; add a pattern when you find a break it missed |
