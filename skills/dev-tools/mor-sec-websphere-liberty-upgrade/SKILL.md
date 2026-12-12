---
name: websphere-liberty-upgrade
description: "Move a legacy Java 8 application off IBM WebSphere Application Server traditional (tWAS 8.5.5/9.0.5) onto IBM WebSphere Liberty / Open Liberty running IBM Semeru Runtime 25 (OpenJ9), in phases the user chooses: discovery, toolchain and blocker removal on tWAS, replatform to Liberty on javax, JDK to Semeru 25, then javax→jakarta (Jakarta EE 10/11). Scans the code for WebSphere-only APIs (asynchbeans, Scheduler, EJB 2 entity beans, JAX-RPC, com.ibm.websphere.*), IBM SDK security providers, Java 9–25 breaking changes and library/APM versions that block Java 25, writes the Liberty server.xml, makes the code changes and reports what is verified. Use it whenever someone wants to migrate, modernise or replatform a WebSphere/tWAS app, move to Liberty or Open Liberty, upgrade an IBM Java 8 app to Java 17/21/25 or Semeru, asks which Liberty version or fix pack to target or what Liberty 'LTS' means, or plans javax→jakarta for an app that ran on WebSphere — even if they don't say 'skill' or name a version."
---

# WebSphere traditional → Liberty on Semeru 25

Take a tWAS / IBM Java 8 application to **Liberty on Semeru 25**, one phase at a time, and end each phase with evidence:

1. **The phase was the user's choice.** You lay out the options with the app's own blockers; they pick.
2. **An inventory before and after.** What blocked Liberty, Java 25 and jakarta, and what is left.
3. **Honest verification.** Tests that ran against the target runtime, or a clear UNVERIFIED with the commands to run.

Target versions, support dates and the meaning of Liberty "LTS" are in `references/versions.md` (facts dated 2026-12-12; releases move every 4 weeks, so re-check before pinning). In short: newest *quarterly* Liberty fix pack (.3/.6/.9/.12), Semeru 25, Jakarta EE 11 as the end state.

## Ground rules, and why

- **Change one dimension per phase: runtime, JDK or namespace.** Each breaks things differently. When two move at once, nobody can tell which caused a regression, and rollback gets harder.
- **Never mix javax (EE 8) and jakarta (EE 10+) features in one Liberty server.** Liberty refuses the combination, so each server crosses the namespace line as a whole.
- **Capture behaviour before changing it.** Characterization tests recorded against the running tWAS app are the only proof that Liberty behaves the same. Silent differences (classloading, JNDI, transactions, LTPA, session security, logging) pass unit tests and fail in production.
- **No secrets in server.xml or the repo.** Use `${variables}` fed from the environment or `configDropins`; never copy passwords from tWAS config into committed files, and never print them in reports.
- **Don't download IBM licensed tools (binary scanner, AMA) yourself.** Ask the user to supply them. Public build-plugin and OpenRewrite artifacts from Maven Central are fine when the network is available.
- **Work on a branch and commit at each step** so a regression can be bisected to one change.
- **The phase decision belongs to the user.** It trades budget, risk and schedule that only they can weigh.

All artefacts go in `upgrade-reports/` at the project root.

## Step 1 — Discover

```bash
python3 <skill-dir>/scripts/inventory.py <project-root> --out upgrade-reports
```

This writes `liberty-inventory.md` and `.json`: Java level, javax/jakarta usage, dependency versions checked against Java 25 / jakarta minimums, every code/config line matching `scripts/rules.json` (grouped by phase `liberty` / `java` / `jakarta` and severity `blocker` / `change` / `review`), the Liberty features the code needs (javax and jakarta names), and any existing Liberty server.xml or tWAS profile config.

The script is a floor, not a ceiling. Then check what it can't know:
- **Transitive dependencies and bundled jars:** with Maven, `mvn -q dependency:list -DoutputFile=upgrade-reports/deps.txt`; look in `WEB-INF/lib`, EAR `lib/`, and tWAS shared libraries.
- **JDK internals in third-party jars:** with a JDK 17+, `jdeps --jdk-internals` and `jdeprscan --release 25` (see `references/java-8-to-25.md`).
- **IBM tools:** if the user has AMA or the binary scanner, run it (`references/twas-to-liberty.md` §1). Its findings outrank the script's.
- **Operational dependencies no file shows:** APM agent and version, JDBC drivers, MQ, LDAP/SSO, clustering, session replication, z/OS. Ask if the repo doesn't say. **AppDynamics blocks Semeru 25** (see `references/dependencies-and-apm.md`).
- **Whether you can build and run here** (JDK, Maven/Gradle, Liberty, Docker). That decides what you can verify.

Read every `blocker` hit yourself; a regex hit is a lead, not a verdict (e.g. `.stop()` may not be a `Thread`).

## Step 2 — Let the user choose the phase

Read `references/phases.md`. Present the phases that fit this app, each with:
- what it changes, using this app's inventory hits (not generic lists);
- what it needs first and the gates that apply (Spring < 7, AppDynamics, commercial libraries → hold on Semeru 21);
- the effort drivers (blockers that need redesign vs mechanical changes).

Recommend one, with the reason, and ask (with `AskUserQuestion` if available, recommended option first).

If you cannot ask (non-interactive) and the request names no phase: deliver Step 1 plus the phase options and **stop before changing application code**. If the request names a phase, check its prerequisites in `phases.md`; if they aren't met, say so and propose the missing phase first rather than silently doing both.

## Step 3 — Safety net before code changes

Before the first change to application code:
- **Characterization tests against tWAS:** HTTP-level tests of the app's main flows (status, key response content, headers, cookies), plus any batch/MQ paths. Record their output as the baseline. Prefer the project's existing test stack; otherwise JUnit 5 + REST-assured or plain `HttpClient`.
- **The same tests against Liberty:** run them via `liberty:dev`/`liberty:devc`, or MicroShed Testing / Testcontainers with the target Liberty image (`icr.io/appcafe/websphere-liberty:<fixpack>-kernel-java25-openj9-ubi-minimal`, or `java21` when holding on 21).
- Add checks for the silent-difference areas this app touches (`references/twas-to-liberty.md` §5).

If you cannot run the app here: still write the tests, give the exact commands to capture baselines on tWAS and run them on Liberty, and carry **"verification: UNVERIFIED"** into the report. Don't call anything verified that you didn't run.

## Step 4 — Execute the phase

Use the reference for the phase:

| Phase | Read |
|---|---|
| 1 Toolchain + blockers | `dependencies-and-apm.md`, `twas-to-liberty.md` §4 |
| 2 Replatform (javax) | `twas-to-liberty.md` (all), `versions.md` for the fix pack and image tag |
| 3 JDK → Semeru 25 | `java-8-to-25.md`, `dependencies-and-apm.md` |
| 4 Jakarta + frameworks | `phases.md` (phase 4), `dependencies-and-apm.md` |

Working rules:
- Prefer the OpenRewrite recipes named in the references for mechanical changes, then review the diff; they miss strings in XML, properties, JNDI names and reflection. Without network/Maven here, make the edits by hand and give the recipe command as a cross-check.
- **server.xml:** start from the inventory's feature list (javax column in phase 2, jakarta in phase 4), keep tWAS JNDI names so code doesn't change, put credentials in variables. Record every tWAS setting you couldn't map.
- **Build:** set the Liberty runtime version and Java level explicitly (`liberty-maven-plugin`, `maven.compiler.release`), never "latest". Choose the compile level on purpose: `--release 8` keeps a tWAS rollback path, the runtime JDK's level ends it (see `phases.md`, phase 2).
- **Redesigns** (entity beans, JAX-RPC, async beans, SIBus clusters, DRS sessions): implement only what the user chose; for the rest, write the design note and the replacement in the report.
- Re-run `inventory.py` after the phase; every remaining hit in the phase's category is either fixed or explained.
- Commit with messages naming the phase and step.

## Step 5 — Write `upgrade-reports/LIBERTY-UPGRADE-REPORT.md`

```markdown
# WebSphere → Liberty upgrade: phase <n> (<name>)
## Outcome
<2–4 sentences: what changed, target Liberty fix pack + Semeru version, verification status
 (VERIFIED / PARTIAL / UNVERIFIED), blockers left>
## Target and support horizon
<fix pack (quarterly?), Semeru version, iFix/support window, Java end dates that apply; facts re-checked or not>
## Phase chosen and why
## Inventory before → after
<counts per phase/severity before and after; each blocker: fixed / deferred (why) / needs redesign (plan)>
## Changes made
<per step: files, recipes run or edits made by hand, server.xml features and resources, config not migrated>
## Verification
<tests written, which ran where and their results; silent-difference areas checked; commands for anything not run>
## Gates and risks for the next phase
<APM, Spring/Hibernate, JDBC, commercial libs, javax features on Java 25 uncertainty, InstantOn>
## Next phase
```

Status words must match what happened. "VERIFIED" means tests ran on the target Liberty + Semeru runtime. Built-but-not-run is "PARTIAL". Nothing run is "UNVERIFIED".

## Reference files

| File | Read it when |
|---|---|
| `references/versions.md` | Choosing the fix pack, JDK, image tag; any question about support dates or Liberty "LTS" |
| `references/phases.md` | Step 2 (menu, gates, prerequisites) and each phase's exit criteria |
| `references/twas-to-liberty.md` | IBM tools, server config conversion, server.xml, redesign table, silent differences |
| `references/java-8-to-25.md` | JDK breaking changes, IBM security providers, OpenJ9 vs HotSpot, jdeps |
| `references/dependencies-and-apm.md` | Library/tool/JDBC/APM minimums and blockers for Java 25 and jakarta |
| `scripts/rules.json` | Read by `inventory.py`; add a pattern or dependency rule when you find a break it missed |
