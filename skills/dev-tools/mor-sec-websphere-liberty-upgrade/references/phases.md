# Upgrade phases

Three risks move independently: **runtime** (tWAS → Liberty), **JDK** (8 → 25) and **namespace** (javax → jakarta). Each phase changes one of them, so a regression points at one cause. A user may choose a range ("phases 1–2"), but the exit gate between phases still applies. Simple apps (inventory shows no blockers and few changes) can combine phases 2–4 into one pass if the user agrees; say what that costs in diagnosability.

## Menu to present to the user

| Phase | Changes | Requires first | Main risk | Exit criterion |
|---|---|---|---|---|
| **0: Discover** | Nothing in the app. Inventory, IBM tool scan if available, `jdeps`/`jdeprscan`, APM/JDBC/commercial-library check | — | Missing a blocker | Blocker list, Simple/Moderate/Complex rating, phase plan |
| **1: Toolchain and blockers, still on tWAS** | Build tools to Java-25-aware versions; build on JDK 25 with `--release 8`; characterization tests; remove Liberty blockers on tWAS (entity beans → JPA, JAX-RPC → JAX-WS, async beans → managed executors, `com.ibm.websphere.*`) | 0 | Behaviour change hidden in blocker rewrites | App still on tWAS, built with modern tools, `liberty`-phase blockers gone, tests green |
| **2: Replatform to Liberty, javax** | Liberty quarterly fix pack with `javaee-8.0` (or individual javax features) on **Semeru 21** (or 25 if phase 3 has no gate); server.xml; `MigrateFromWebSphereToLiberty`; IBM bindings, JNDI, security; ND → Operator/collectives; SIBus → MQ; DRS → `sessionCache` | 1 (or no `liberty` blockers) | Silent runtime differences (classloading, JNDI, transactions, LTPA, sessions, logging) | Tests green on the Liberty image; each silent-difference area checked |
| **3: JDK to Semeru 25** | `UpgradeToJava25` + `IBMSemeru` recipes; IBM security providers → Sun/OpenJCEPlus; Security Manager removed; HotSpot flags purged; APM agent validated | 2 | Ecosystem gates (see below) | Production on Semeru 25, or a written reason to hold on 21 |
| **4: Jakarta EE 10/11 and frameworks** | `JavaxMigrationToJakarta` → `JakartaEE10`/`JakartaEE11`; Eclipse Transformer for jars with no jakarta release; Spring 7, Hibernate 7.1+, CXF 4.x; server features to `jakartaee-11.0` | 3 (or 2 when holding on 21); `jakarta`-phase blockers removed | Framework upgrades bundled with the namespace change | Server runs only jakarta features; tests green |
| **5: Optimize** | `-Xmx`/`-Xshareclasses` tuning, container images, yearly quarterly-fix-pack upgrades, InstantOn later | 4 | — | Steady state |

## Recommending a phase

- Recommend the lowest phase not yet done. Phase 0 is always cheap and always first.
- Recommend **Semeru 21 for phase 2** when any phase-3 gate applies; otherwise Semeru 25 is fine there.
- **Phase-3 gates** (hold the app on Semeru 21, which Liberty supports until Oct 2029):
  - Spring below 7 (Spring 5.3 tops out at Java 21; 6.x on 25 is unverified);
  - AppDynamics (its agent supports J9/Semeru only up to Java 21);
  - a commercial library, JDBC driver or agent without a Java 25 statement.
- Say plainly that stopping at Liberty on Java 8 or 17 only buys time to 2030 or 2027.

## Prerequisites and checks per phase

**Phase 1**
- Compile with `--release 8` on JDK 25 while still deploying to tWAS (JDK 25's javac still accepts it with a deprecation warning).
- Gradle 9.1.0+, JaCoCo 0.8.14+, Byte Buddy 1.17+, Lombok 1.18.40+, AspectJ 1.9.25+, ASM 9.8+ (see `dependencies-and-apm.md`).
- Capture characterization tests on tWAS *before* rewriting blockers (see "Safety net" in SKILL.md).

**Phase 2**
- Whole servers move together: Liberty cannot mix javax (EE 8) and jakarta (EE 10+) features in one server.xml. Apps sharing a tWAS cluster either move together or get split into separate Liberty servers.
- Use the binary scanner's `--generateConfig --configLocation=<tWAS profile>` when the user has the tool and the profile config; otherwise hand-write server.xml from `twas-to-liberty.md`.
- Keep passwords out of server.xml: use variables and a separate `configDropins`/environment file, `{aes}`/`{xor}` encoding at minimum. `{xor}` is reversible, so passwords found in a tWAS export should be rotated. Non-secret values (hosts, ports, database names) can stay as variables, but give each its tWAS value as the default or list it in the report, so nothing from the old config is lost.
- **Compile level vs runtime:** run on the phase's JDK (Semeru 21 or 25 image). Compiling with `--release 8` keeps the same WAR deployable back on tWAS during cut-over; compiling at 21 lets the code use newer APIs but ends the rollback path. Pick one deliberately and say which in the report.
- Coexistence with remaining tWAS cells: LTPA keys, `ssoCookieName`, clocks and user registry must match for SSO.

**Phase 3**
- Add `-XX:-IgnoreUnrecognizedXXColonOptions` to CI JVM options so leftover HotSpot flags fail startup instead of being silently ignored.
- Set `-Xmx` explicitly in containers (Semeru defaults to 25% of RAM).
- On hosts with ≤2 CPUs, `CompletableFuture`/`SubmissionPublisher` without an explicit executor can misbehave on Liberty + Java 25; use Jakarta Concurrency or an explicit executor.

**Phase 4**
- Run `JavaxMigrationToJakarta` then `JakartaEE10` or `JakartaEE11`, then override any library versions the recipes pin (check PrimeFaces, CXF, Hibernate).
- Review OpenRewrite's diff: it misses strings (JNDI names, `javax.` in XML, properties, reflection) and third-party jars.
- Read Open Liberty's EE 10 and EE 11 diff guides for behaviour changes a rename does not fix.

## Exit criteria for every phase

1. The project builds and existing tests pass, on the phase's JDK.
2. `inventory.py` shows no remaining hits for the phase's own category (`liberty`, `java` or `jakarta`), or every remaining hit is explained in the report.
3. Characterization/integration tests ran against the target runtime, or the report says **UNVERIFIED** and gives the exact commands.
4. `upgrade-reports/LIBERTY-UPGRADE-REPORT.md` is written.
