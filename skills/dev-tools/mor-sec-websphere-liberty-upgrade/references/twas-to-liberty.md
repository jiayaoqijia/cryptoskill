# tWAS → Liberty: tools, config, replacements, silent differences

## Contents
1. IBM tooling (late 2026)
2. Server configuration
3. server.xml starting point (javax / EE 8)
4. tWAS technologies that need redesign
5. Silent runtime differences
6. Open-source recipes

## 1. IBM tooling (late 2026)

- **Application Modernization Accelerator (AMA)** succeeds Transformation Advisor (TA). It is a separate install: TA keys don't work in AMA; rescan data older than TA 4.3. AMA 5.0.0 (Jul 2026) added Java SE 25 analysis; **5.1.0 (Sep 2026) added Jakarta EE 11** and bundles binary scanner v26.3.1.0. TA 4.6.3 (Jun 2026) still ships.
- **Binary scanner** (Migration Toolkit for Application Binaries, `binaryAppScanner.jar`): `--inventory`, `--evaluate`, `--analyze`, `--generateConfig`. Public docs list `--targetJava` only up to `java21` and `--targetJakartaEE` up to `ee10`; Maven Central's newest is 25.0.0.2.1 (Sep 2025). **For Java 25 / EE 11, use the scanner bundled in AMA 5.1 and run `--help` to see which target values it accepts.** The scanner is licensed IBM software: never download it on the user's behalf; ask them to supply it.
  ```bash
  java -jar binaryAppScanner.jar app.ear --analyze --sourceAppServer=was90 --targetAppServer=liberty \
       --targetJava=java21 --output=upgrade-reports/scanner-analyze.html
  java -jar binaryAppScanner.jar app.ear --generateConfig --configLocation=<WAS_PROFILE>/config \
       --output=upgrade-reports/server.xml
  ```
- **AMA Developer Tools** (Eclipse, VS Code, IntelliJ): apply AMA plans with OpenRewrite-based fixes, including a JAX-RPC → JAX-WS helper. Needs Java 21+, Maven, and an AMA key.
- **IBM Bob, Premium Package for Java Modernization** (successor to watsonx Code Assistant for Enterprise Java): Java 8/11 → 17/21/25 and tWAS → Liberty using AMA plans. Price not published. IBM's "70% cost reduction" / "80% auto-transformed" figures are vendor claims.
- Deprecated/retired: the Eclipse source-scanner Migration Toolkit; the standalone JAX-RPC conversion tool.
- **Effort ratings:** AMA/TA rate apps Simple (no code change) / Moderate / Complex with a "cost in days" that **excludes testing and production config**. Use as relative sizing, not a budget. IBM customers report 3–10 days per app for the Liberty move, plus testing, for javax-era apps.

## 2. Server configuration

`--generateConfig` migrates: JDBC providers and data sources, JMS resources, SIBus messaging engines (as file stores), JCA auth aliases, JNDI string bindings, JVM options, sessions, LDAP (federated and standalone), role bindings, LTPA, TLS and transaction settings. It writes passwords to a separate sensitive-data file as variables.

It does **not** migrate: JMS provider endpoint settings, auth aliases defined in security domains, keystores (TA bundles skip them too). IBM's KB still lists SIBus migration, DatabaseServerLoginModule, SPNEGO, SAML, OIDC and cluster failover as open. Plan hand work for custom TAIs, JAAS login modules, keystores and MQ endpoints.

Without the scanner, read these from the tWAS side when available: `resources.xml` (data sources, JMS, URL/string bindings), `security.xml` (registry, LTPA, auth aliases), `server.xml` (XMI, JVM args, session manager, transaction service), `variables.xml`, deployment `ibm-*-bnd.xml/.xmi`. If none are in the repo, ask the user for them or for the values; don't invent JNDI names.

## 3. server.xml starting point (javax / EE 8)

Start from the features `inventory.py` lists, not from `javaee-8.0` wholesale, unless the user prefers simplicity (`javaee-8.0` pulls in everything and slows startup).

```xml
<server description="orders">
  <featureManager>
    <!-- From inventory "Liberty features this code needs" (javax column). Never mix with jakarta features. -->
    <feature>servlet-4.0</feature>
    <feature>jpa-2.2</feature>
    <feature>ejbLite-3.2</feature>
    <feature>jndi-1.0</feature>
    <feature>appSecurity-3.0</feature>
  </featureManager>

  <variable name="db.password" defaultValue=""/>  <!-- set via env/configDropins, never commit real values -->

  <httpEndpoint id="defaultHttpEndpoint" host="*" httpPort="9080" httpsPort="9443"/>

  <library id="db2Lib"><fileset dir="${shared.resource.dir}/db2" includes="*.jar"/></library>
  <dataSource id="ordersDS" jndiName="jdbc/OrdersDS">        <!-- keep the tWAS JNDI name -->
    <jdbcDriver libraryRef="db2Lib"/>
    <properties.db2.jcc serverName="${db.host}" portNumber="${db.port}" databaseName="ORDERS"
                        user="${db.user}" password="${db.password}"/>
  </dataSource>

  <transaction transactionLogDirectory="${server.output.dir}/tranlog" recoverOnStartup="true"/>

  <enterpriseApplication id="orders" location="orders.ear" name="orders">
    <!-- Reproduce tWAS loading of web-module manifest Class-Path jars (Liberty 25.0.0.1+) if needed -->
    <!-- <classloader delegation="parentLast"/> only if tWAS used PARENT_LAST -->
  </enterpriseApplication>
</server>
```

Map tWAS class-loader settings: tWAS `PARENT_LAST` → `<classloader delegation="parentLast"/>`; shared libraries → `<library>` plus `commonLibraryRef`/`privateLibraryRef`; WAR class-loader policy "single" has no direct equivalent.

## 4. tWAS technologies that need redesign

| tWAS technology | Liberty replacement |
|---|---|
| EJB 2.x CMP/BMP entity beans | JPA (do it on tWAS in phase 1) |
| JAX-RPC (incl. Axis 1) | JAX-WS (`jaxws-2.2` / `xmlWS-4.0`) |
| Async Beans, CommonJ WorkManager/Timer | Jakarta Concurrency managed executors (`concurrencyPolicy`) |
| WebSphere Scheduler | `persistentExecutor`, persistent EJB timers, or an external scheduler |
| Startup Beans | `@Singleton @Startup` |
| WAS Batch / Compute Grid | Jakarta Batch |
| Clustered SIBus messaging engine | IBM MQ (`wmqJmsClient-2.0` / `wmqMessagingClient-3.0`); Liberty's embedded engine is single-server |
| DRS memory-to-memory sessions | `sessionCache` with JCache (Hazelcast, Infinispan) or database persistence |
| Dynacache | `distributedMap` / `webCache`, local per server unless a distributed cache is added |
| ND cell, DMgr, WLM | Liberty collectives, or Kubernetes/OpenShift with the WebSphere Liberty Operator |
| Remote EJB WLM/failover; topology JNDI names | `corbaname::host:port#ejb/global/...`; Liberty has no remote-EJB failover |
| SCA, SDO, WS-BA, WS-RM, WSIF, WorkArea, Activity Sessions, JAXR | Rewrite on standard APIs or package an open implementation |
| Portlets | Liberty is not a portlet container: WebSphere Portal/HCL DX or a rewrite |
| Struts 1, Apache SOAP, IBM JSF widgets | Run bundled on javax features, but they block phase 4 (standard practice, not IBM-sourced: verify) |

IBM's three options for each: stay on tWAS, bundle an open implementation, or convert to the standard API.

**MoRE** (Liberty inside a tWAS ND cell) supports only Java 17 and the Jakarta EE 10 Core Profile, so it cannot host a Java 25 end state.

## 5. Silent runtime differences

These compile and pass unit tests, then fail in integration or production. Check each one in phase 2 and record the result.

- **Classloading:** tWAS loads web-module manifest `Class-Path` jars in the EAR loader, Liberty in the web-module loader. Liberty 25.0.0.1+ has `webModuleClassPathLoader` on `enterpriseApplication` to reproduce tWAS. Watch duplicate classes from bundled jars that Liberty features also provide (JAXB, JAX-WS, JPA providers, logging).
- **JNDI and EJB:** WebSphere proprietary names work only for local lookups. tWAS "resolve EJB references automatically" has no equivalent: add `lookup`/binding names. Liberty's Yoko ORB runs co-located remote calls on another thread, so ThreadLocal and security context are not visible to the callee. `ejblocal:` is fully supported only from 25.0.0.5.
- **Transactions:** recovery runs on first use unless `recoverOnStartup="true"`. In containers, `transactionLogDirectory` must be on persistent storage.
- **Security:** LTPA SSO across servers needs identical keys, `ssoCookieName`, synchronized clocks and a shared registry. **Session security is on by default**, which breaks flows where an unauthenticated user touches an authenticated session. Custom TAIs and JAAS modules need Liberty user features.
- **Logging:** SystemOut/SystemErr merge into `messages.log`, which rolls on every start by default (`newLogsOnStart`). Log scraping and alert rules need rework.
- **JPA provider:** OpenJPA (tWAS) → EclipseLink (Liberty `jpa-2.2`+): fetch behaviour, query translation and caching differ. EclipseLink's shared (L2) cache is on by default; OpenJPA's was off.
- **Transaction isolation:** tWAS applies its own default isolation for resource references (REPEATABLE_READ for Db2); Liberty uses the JDBC driver's default unless `isolationLevel` is set on the `dataSource`. Set it explicitly to what tWAS used, or locking and read behaviour change.
- **JSON:** tWAS 9 JAX-RS 2.0 serialized with Jackson; Liberty `jaxrs-2.1` uses JSON-B (`jsonb-1.0`, Yasson). Property order, null handling, dates and `@JsonIgnore`-style annotations differ. Compare payloads in the characterization tests.
- **z/OS:** Liberty classifies only HTTP and MDB work with WLM.

## 6. Open-source recipes

- `org.openrewrite.java.liberty.MigrateFromWebSphereToLiberty` (rewrite-liberty 1.26.1): non-portable JNDI lookups, `WSPrincipal.getCredential`, `ServerName.getDisplayName()`, deployment-descriptor namespaces.
- `org.openrewrite.java.migrate.javax.openJPAToEclipseLink`.
- Konveyor has IBM-contributed tWAS → Open Liberty rules.
- Dev loop: `liberty-maven-plugin` 3.12.5 / `liberty-gradle-plugin` 4.0.3 (`liberty:dev`, `liberty:devc`), Liberty Tools for VS Code/Eclipse/IntelliJ.

Running a recipe needs Maven or Gradle plus network access to fetch the recipe artifacts:

```bash
mvn -U org.openrewrite.maven:rewrite-maven-plugin:run \
  -Drewrite.recipeArtifactCoordinates=org.openrewrite.recipe:rewrite-liberty:RELEASE \
  -Drewrite.activeRecipes=org.openrewrite.java.liberty.MigrateFromWebSphereToLiberty
```

When you can't run it here, make the equivalent edits by hand and give the user the command to run as a cross-check.

Sources: IBM Docs generateConfig https://www.ibm.com/docs/en/SSRQNQ/applicationBinaryMigration/generateConfig.html ; AMA what's new https://www.ibm.com/docs/en/SSB4J4/whatsnewAMA.html ; IBM "Choosing between traditional WAS and Liberty" https://public.dhe.ibm.com/ibmdl/export/pub/software/websphere/wasdev/documentation/ChoosingTraditionalWASorLiberty-16.0.0.4.pdf ; EJB migration https://community.ibm.com/community/user/blogs/kumaran-ayyakutti-nathan/2026/08/19/migrating-ejb-applications ; transactions https://community.ibm.com/community/user/blogs/jhansi-kolla/2026/07/30/transactions-migration-from-twas-to-liberty ; rewrite-liberty https://github.com/openrewrite/rewrite-liberty
