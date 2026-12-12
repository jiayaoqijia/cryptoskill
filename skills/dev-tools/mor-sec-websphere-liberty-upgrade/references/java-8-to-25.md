# Java 8 (IBM SDK) → Semeru 25

Bytecode compiled for Java 8 still loads on 25. What breaks is API use, reflection, JVM options and IBM-specific classes. Most application breakage landed by JDK 17, so code that runs on 21 rarely needs more for 25; the ecosystem (build tools, agents, libraries) is the 25-specific work.

## Breaking changes by release

- **JDK 9–11**
  - JDK internals encapsulated (JEP 260); `rt.jar`/`tools.jar` gone; the app class loader is no longer a `URLClassLoader`.
  - `lib/ext` and endorsed directories removed (`-Djava.ext.dirs`, `-Djava.endorsed.dirs`, `-Xbootclasspath/p` fail).
  - CLDR locale data is the default (JEP 252): date, number and currency formats can change.
  - Version string format changed (`1.8.0_x` → `25.0.x`): fix code that parses `java.version`.
  - **JDK 11 removed Java EE and CORBA modules** (JEP 320): JAXB, JAX-WS, JAF, Common Annotations, JTA subset, RMI-IIOP. Inside Liberty, features supply these; batch mains, tools and unit tests that run outside the server need explicit artifacts.
- **JDK 15–17**
  - Nashorn removed (JEP 372).
  - **Strong encapsulation is unconditional** (JEP 396/403): reflection into non-public `java.*` members throws `InaccessibleObjectException`; `--illegal-access` does nothing. Old cglib, Javassist, XStream, Groovy 2 and old Spring break here.
  - RMI Activation removed.
- **JDK 18–25**
  - **UTF-8 is the default charset** (JEP 400). Code that relied on Cp1252 (Windows) or EBCDIC (z/OS) defaults changes behaviour.
  - Finalization deprecated for removal (JEP 421).
  - **JDK 23 removed COMPAT locale data**: `-Djava.locale.providers=COMPAT` silently does nothing.
  - **JDK 24 permanently disables the Security Manager** (JEP 486): `-Djava.security.manager` fails startup, `System.setSecurityManager` throws. tWAS Java 2 security (`was.policy`) has no equivalent on 25.
  - JDK 24 warns on `sun.misc.Unsafe` memory access (JEP 498) and unflagged JNI (JEP 472; add `--enable-native-access` where native code is real).
  - 32-bit ports removed.
  - `Thread.stop/suspend/resume` throw `UnsupportedOperationException`.
- **javac 25** still accepts `--release 8` with a deprecation warning, so phase 1 can build on JDK 25 while deploying to tWAS. `-source 8 -target 8` without `--release` is deprecated too and doesn't check API use; prefer `--release`.

## Leaving the IBM SDK 8: security providers

Semeru 11+ uses OpenJDK class libraries. IBM: "applications that hardcode IBM provider names must be updated."

| IBM SDK 8 | Semeru |
|---|---|
| IBMJSSE2 | SunJSSE (TLS 1.3 on by default) |
| IBMJCE | Sun / SunJCE / SunEC / SunRsaSign |
| IBMJCEPlus | OpenJCEPlus (default) |
| IBMJGSS / IBMSASL / IBM JAAS | SunJGSS / SunSASL / `com.sun.security.auth` |
| IBMPKCS11Impl | SunPKCS11 |
| IBM CertPath | Sun CertPath |
| IBMXMLCrypto, JSR 106 XML Encryption | none (JSR 105 XMLDSig only) |
| IBMSecureRandom | none (use `SecureRandom.getInstanceStrong()` or default) |
| `IbmX509` / `IbmPKIX` algorithms | `KeyManagerFactory.getDefaultAlgorithm()`, `PKIX`, `SunX509` |

Also from IBM's Java 8 → 25 guide: `com.ibm.security.*` and `com.ibm.misc.*` classes are gone; `ikeyman` is gone (use `keytool`); stricter cipher-transformation parsing from Java 21; JAAS `Subject.doAs()` → `callAs()`; OpenJDK Kerberos login module; lower JAXP entity-expansion limits in 24; some IBM code pages dropped.

**FIPS:** Semeru's FIPS 140-3 module (OpenJCEPlusFIPS) is NIST-certified, but FIPS mode on Semeru "is not the same as FIPS support in IBM SDK 8". Treat FIPS as its own work item and confirm settings with IBM docs; don't port IBM SDK 8 FIPS properties as-is.

## OpenJ9 (Semeru) vs HotSpot

OpenJ9 continues the IBM J9 lineage, so `-Xgcpolicy:gencon` (default), `-Xshareclasses`, javacores, PHD heap dumps and system dumps all carry over from IBM SDK 8.

- **Unrecognised `-XX` options are silently ignored.** HotSpot tuning advice (G1, ZGC, compact object headers JEP 519, AOT cache) does nothing on Semeru. Add `-XX:-IgnoreUnrecognizedXXColonOptions` in CI.
- GC: `gencon` (default) for most apps; `balanced` is the nearest to G1 for large heaps.
- Default max heap: 25% of RAM (capped at 25 GB). Set `-Xmx` in containers.
- **Health Center is deprecated in favour of JFR.** OpenJ9 JFR is "limited": about 35 events, no `jdk.jfr` API, no streaming, no `jfr` CLI; view in JDK Mission Control. async-profiler on OpenJ9 is experimental. OpenTelemetry JFR-based features have broken startup on Semeru.
- CRIU/InstantOn uses OpenJ9's own API (not CRaC), Linux and UBI images only.
- Footprint: OpenJ9 project measured Liberty + DayTrader at ~52% of HotSpot's footprint with similar throughput; independent tests find throughput within ~2–5%. Vendor/project numbers: load-test your own app.

## Finding the issues

- `jdeps --jdk-internals --multi-release 25 -cp 'lib/*' app.jar` on the app and every third-party jar.
- `jdeprscan --release 25 app.jar` for deprecated-for-removal APIs.
- `inventory.py` patterns in the `java` phase.
- OpenRewrite (`rewrite-migrate-java` 3.42.1): `org.openrewrite.java.migrate.UpgradeToJava25` (also `UpgradeToJava21`/`17`), `org.openrewrite.java.migrate.IBMSemeru` (IBM JDK → Semeru fixes).
- SAP's common runtime errors on the 8 → 25 path make a triage list: `ClassNotFoundException` for `javax.annotation.PostConstruct`, `javax.xml.bind.JAXBException`, `sun.reflect.Reflection`; "Unable to create SAAJ meta-factory"; agent self-attach failures; `InaccessibleObjectException`.

Sources: Oracle JDK 25 migration guide https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html ; IBM Java 8 → 25 guide https://www.ibm.com/support/pages/java-8-java-25-migration-guide ; IBM security compatibility https://www.ibm.com/docs/en/SSA3RN_11.0/com.ibm.java.11.doc/user/compatibility_security.html ; FIPS https://www.ibm.com/support/pages/node/7113528 ; OpenJ9 https://eclipse.dev/openj9/docs/openj9_newuser/ ; JEP 486 https://openjdk.org/jeps/486 ; JEP 403 https://openjdk.org/jeps/403
