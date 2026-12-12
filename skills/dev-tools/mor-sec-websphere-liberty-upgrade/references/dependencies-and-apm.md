# Libraries, build tools and APM on Java 25 / Jakarta EE 11

Third-party libraries, not the JDK, usually set the pace. SAP's Java 8 → 25 move (10M+ lines, 800+ third-party jars) named libraries the "top effort" and lost about six months waiting on Gradle 9 / ASM. `inventory.py` checks the versions below automatically from `rules.json`; this file explains them.

## Build and test toolchain (upgrade first, in phase 1)

Anything bundling an old ASM or Byte Buddy fails with "Unsupported class file major version 69" before the app runs.

| Tool | Minimum for Java 25 |
|---|---|
| Gradle | 9.1.0 |
| JaCoCo | 0.8.14 |
| Byte Buddy | 1.17.0 (ASM 9.8 from 1.17.5) |
| ASM | 9.8 |
| Lombok | 1.18.40 |
| AspectJ | 1.9.25 |
| Groovy | org.apache.groovy 5.0 (JDK 11–25) |
| Mockito | 5.x, loaded via `-javaagent` (its inline mock maker self-attaches; JEP 451 warnings on 21+) |
| PowerMock, JMock, cglib | dead: replace (Mockito 5 `mockStatic`/`mockConstruction`; Byte Buddy or JDK proxies) |

Not verified in research: exact Maven compiler/surefire plugin minimums. Use current releases and check they build on JDK 25.

## Frameworks and libraries

| Library | javax (EE 8) line | Java 25 / jakarta line |
|---|---|---|
| Spring Framework | 5.3: Java 8–21, OSS support ended 31 Aug 2024 | **7.x / Boot 4** (Java 17 baseline, EE 11, Jackson 3). 6.x on 25: unverified |
| Hibernate ORM | 5.x | **7.1+** for Java 25 (7.x = Jakarta Persistence 3.2, Java 17+; "fairly disruptive") |
| Apache CXF | 3.6.x | 4.1 = EE 10, 4.2 = EE 11 |
| Apache Axis2 | — | 2.0.1 (Java 17+, supports 21/25) |
| Axis 1 | JAX-RPC: dead | JAX-WS |
| Struts | Struts 1: dead | Struts 7 (Java 17, Servlet 6, `xwork2` → `org.apache.struts2`); 2026 advisories point to 7.4.0+ |
| RichFaces | EOL 2016 | UI rewrite |
| PrimeFaces | 13.x (Java 8), 15.x javax jar | 15.x `jakarta` classifier or 16.x. Use the `primefaces-upgrade` skill if installed |
| Log4j 1.x | EOL, CVEs | Log4j 2 or reload4j |

Not verified in research: EclipseLink, Jackson 2.x, Apache Commons, POI, iText, MyFaces/Mojarra minimums for Java 25. Check their release notes; don't assume.

## JDBC drivers and messaging

| Driver | Java 25 |
|---|---|
| Db2 JCC | 4.36 (Db2 12.1.3), cited by a conference deck only: confirm with IBM |
| SQL Server mssql-jdbc | 13.4.0 |
| Oracle ojdbc | ojdbc17; Oracle's docs disagree on JDK 25 certification: get a statement from Oracle support |
| IBM MQ | Jakarta Messaging 3.0 resource adapter (MQ 9.3.0+) via `wmqMessagingClient-3.0` on jakarta Liberty; `wmqJmsClient-2.0` on javax |

## APM agents on Semeru 25 (the outright blocker)

| Agent | Semeru / OpenJ9 on Java 25 |
|---|---|
| **AppDynamics** (26.9.0) | **J9/Semeru supported only for Java 8–21** (HotSpot 8–25). Some features (object instance tracking) never work on J9 |
| Dynatrace OneAgent | Semeru 25 from 1.321 (1.345+ on z/OS) |
| IBM Instana | OpenJ9/Semeru up to Java 26 |
| New Relic | Java 25 from 8.25.0; no OpenJ9 statement: verify |

Attaching any Java agent on Liberty: add `-javaagent:...` to `jvm.options`. AppDynamics on Liberty's OSGi runtime also needs `-Dorg.osgi.framework.bootdelegation=com.singularity.*`, or classes fail with `NoClassDefFoundError` (from AppDynamics' OSGi guidance; confirm against the agent's docs). Move dashboards and alerts to the new process names.

An AppDynamics shop on Semeru 25 is unsupported today. Options: deploy on Semeru 21; run Liberty on a HotSpot JDK (losing OpenJ9 footprint and InstantOn); or change APM vendor. Put this choice in front of the user; don't pick for them.

Sources: SAP JCP deck https://jcp.org/aboutJava/communityprocess/ec-public/materials/2026-03-20/2026-03-20_SAP-SFSF-Java-Upgrade-Journey.pdf ; Spring versions https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions ; Hibernate 7.1 https://hibernate.org/orm/releases/7.1/ ; Gradle 9.1 https://docs.gradle.org/9.1.0/release-notes.html ; AppDynamics JVMs https://help.splunk.com/en/appdynamics-saas/application-performance-monitoring/26.9.0/install-app-server-agents/java-agent/supported-jvms ; Dynatrace https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/java/support-for-jvms ; IBM MQ RA https://www.ibm.com/docs/en/SSFKSJ_9.4.0/develop/mqra_install.html
