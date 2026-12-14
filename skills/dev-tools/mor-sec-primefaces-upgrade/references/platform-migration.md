# Platform migration reference (phases 1–4)

For the agent running the Java, JSF/CDI, javax→jakarta and server changes. PrimeFaces component changes are covered elsewhere. Versions were read from Maven Central metadata on 2026-12-11/12. Lines tagged **[inferred]** are reasoning or general knowledge, not quoted from a source. Verify those before relying on them.

## Contents
1. [Java upgrade](#1-java-upgrade)
2. [JSF 2.0/2.1 → 2.3 on javax](#2-jsf-2021--23-on-javax)
3. [@ManagedBean → CDI](#3-managedbean--cdi)
4. [javax → jakarta with OpenRewrite](#4-javax--jakarta-with-openrewrite)
5. [Server/runtime matrix and companion libraries](#5-serverruntime-matrix-and-companion-libraries)
6. [Pitfalls](#6-pitfalls)

Phase map:

| Phase | Java | JSF/Faces | PrimeFaces |
|---|---|---|---|
| 1 | 6/7 → 8 | unchanged (2.0/2.1 javax) | up to 13.0.x |
| 2 | 8 → 17/21 | 2.3 javax + CDI | 15.0.x default jar |
| 3 | 17/21 | Faces 4.0/4.1 jakarta | 15.0.x `jakarta` classifier |
| 4 | 17/21 | Faces 4.x | 16.0.x (no classifier) |

Why these stops: 13.x is the last line with Java 8 and JSF 2.0–2.2; 15.x is the last javax line and still ships a `jakarta` classifier; 16 is jakarta-only ([13.0.30 dir](https://repo1.maven.org/maven2/org/primefaces/primefaces/13.0.30/), [15.0.21 dir](https://repo1.maven.org/maven2/org/primefaces/primefaces/15.0.21/), [16.0.0 guide](https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/16_0_0.md)).

---

## 1. Java upgrade

### 1a. Phase 1: Java 6/7 → 8
- PrimeFaces 8.0+ needs Java 8, and 13.x is the last Java 8 line ([8.0 guide](https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/8_0.md), [14.0 guide](https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/14_0_0.md)).
- The source change is small. The runtime change is bigger: the servlet container or app server must run on Java 8. Check the vendor's support statement for the exact server version **[inferred]**.
- OpenRewrite recipe: `org.openrewrite.java.migrate.UpgradeToJava8`. It chains `UpgradeToJava7` and sets the Java version to 8 ([java-version-8.yml @ v3.42.1](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/java-version-8.yml)).

### 1b. Phase 2: Java 8 → 17/21
Target 17 at minimum and 21 by preference. Mojarra 4.1, OmniFaces 5 and PrimeFaces 17 need Java 17, and Faces 5.0 will need Java 21 ([Mojarra README](https://github.com/eclipse-ee4j/mojarra), [Faces 5.0](https://jakarta.ee/specifications/faces/5.0), [PF 17 parent POM](https://repo1.maven.org/maven2/org/primefaces/primefaces-parent/17.0.0-M1/primefaces-parent-17.0.0-M1.pom)).

**Modules removed from the JDK in 11 ([JEP 320](https://openjdk.org/jeps/320)).** Add them back as libraries. During phase 2, use javax-namespace versions:

| Removed module | Typical symptom | Replacement (javax namespace, phase 2) | After phase 3 (jakarta) |
|---|---|---|---|
| `java.xml.bind` (JAXB) | `NoClassDefFoundError: javax/xml/bind/...` | `jakarta.xml.bind:jakarta.xml.bind-api:2.3.3` + `org.glassfish.jaxb:jaxb-runtime:2.3.9` | `jakarta.xml.bind-api` 4.0.x + `jaxb-runtime` 4.0.x (PF 16 depends on bind-api 4.0.2) |
| `java.xml.ws.annotation` (`@PostConstruct`, `@PreDestroy`, `@Resource`) | annotations silently ignored, or compile errors | `jakarta.annotation:jakarta.annotation-api:1.3.5` (still `javax.annotation`), scope `provided` on EE servers | `jakarta.annotation-api` 2.x/3.x |
| `java.activation` | `javax/activation/DataSource` missing | `jakarta.activation:jakarta.activation-api:1.2.2` | 2.x |
| `java.xml.ws` (JAX-WS, SAAJ) | SOAP clients fail | `com.sun.xml.ws:jaxws-rt:2.3.7` (+ `jakarta.xml.ws:jakarta.xml.ws-api:2.3.3`) | 4.x |
| `java.transaction` (subset) | `javax.transaction` missing outside EE servers | `javax.transaction:javax.transaction-api:1.3` | `jakarta.transaction-api` 2.x |
| `java.corba` | CORBA/RMI-IIOP code | GlassFish CORBA ORB, or remove the code **[inferred]** | — |

Versions are the latest 2.3.x/1.x on Central, 2026-12-11. On a full EE server, mark the EE APIs `provided` and do not package them. `AddCommonAnnotationsDependencies` itself uses `provided` scope and pins 1.3.x "as this version still kept the old javax namespace" ([add-common-annotations-dependencies.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/add-common-annotations-dependencies.yml)).

**Strong encapsulation.** In Java 17, `--illegal-access` is gone and JDK internals are closed ([JEP 403](https://openjdk.org/jeps/403)). Reflective access into `java.*` now fails with `InaccessibleObjectException`. Typical offenders are old cglib/javassist proxies, Hibernate 3/4, XStream, Kryo, old Lombok and AspectJ, and `sun.misc.BASE64Encoder` (use `java.util.Base64`) **[inferred]**. Fix by upgrading the library first. As a stop-gap, add targeted flags to the server JVM options, for example `--add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.util=ALL-UNNAMED`, one package per error message. Never use a blanket list. Tomcat 9+ startup scripts already add a few `--add-opens` for their own leak detection **[inferred]**. The Security Manager is permanently disabled from JDK 24 ([JEP 486](https://openjdk.org/jeps/486)), so remove any `-Djava.security.manager` setups.

Libraries that commonly break on 17+ and need upgrades: Hibernate 3/4, cglib, javassist, Jackson 1.x, Commons BeanUtils, iText 2.1.7, POI 3.x, old Lombok/AspectJ **[inferred, general knowledge — see platform notes Q3]**.

### 1c. OpenRewrite commands (Java)
`rewrite-migrate-java` **3.42.1** is the newest on Maven Central (metadata updated 2026-08-19). GitHub tags reach v3.86.1 (2026-12-11), but `3.86.1` returns 404 on Central, so pin 3.42.1. The plugin version is `rewrite-maven-plugin` 6.46.1 ([metadata](https://repo1.maven.org/maven2/org/openrewrite/recipe/rewrite-migrate-java/maven-metadata.xml), [plugin metadata](https://repo1.maven.org/maven2/org/openrewrite/maven/rewrite-maven-plugin/maven-metadata.xml)).

```bash
# Preview first: dryRun writes target/rewrite/rewrite.patch and changes no files
mvn -U org.openrewrite.maven:rewrite-maven-plugin:6.46.1:dryRun \
  -Drewrite.recipeArtifactCoordinates=org.openrewrite.recipe:rewrite-migrate-java:3.42.1 \
  -Drewrite.activeRecipes=org.openrewrite.java.migrate.UpgradeToJava17

# Apply (swap in UpgradeToJava21 for 21, UpgradeToJava8 for phase 1)
mvn -U org.openrewrite.maven:rewrite-maven-plugin:6.46.1:run \
  -Drewrite.recipeArtifactCoordinates=org.openrewrite.recipe:rewrite-migrate-java:3.42.1 \
  -Drewrite.activeRecipes=org.openrewrite.java.migrate.UpgradeToJava17
```
What the composites contain ([java-version-11.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/java-version-11.yml), [-17](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/java-version-17.yml), [-21](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/java-version-21.yml)):
- `UpgradeToJava21` contains `UpgradeToJava17`, which contains `Java8toJava11`, which contains `UpgradeToJava8`.
- `Java8toJava11` adds `AddJaxbDependenciesWithRuntime` (Jakarta EE 8 / 2.x JAXB, still javax), `AddJaxwsDependencies`, `AddInjectDependencies` and `AddCommonAnnotationsDependencies`. It also applies `UseJavaUtilBase64` and `UpgradeBuildToJava11`.
- `UpgradeToJava17` adds `UpgradeBuildToJava17` and `UpgradePluginsForJava17`, plus API removals.
- `UpgradeToJava21` adds switch/pattern-matching modernisations, such as `IfElseIfConstructToSwitch`. These are cosmetic, so review them or exclude them if you want a minimal diff.

Run the plugin on a project that compiles, because recipes need type attribution. Run Maven itself on JDK 17+ **[inferred]**. Commit the Java bump separately from the JSF/CDI change.

---

## 2. JSF 2.0/2.1 → 2.3 on javax

JSF 2.3 (Java EE 8) is the **deprecation** step. It needs Java 8, deprecates `javax.faces.bean` in favour of CDI, and makes `FacesContext`, `ExternalContext`, `Flash` and similar injectable with `@Inject`. Converters and validators can be injected only with `managed = true` ([Arjan Tijms, JSF 2.3](https://arjan-tijms.omnifaces.org/p/jsf-23.html)).

Behaviour changes to test ([Arjan Tijms](https://arjan-tijms.omnifaces.org/p/jsf-23.html)):
- `Converter`/`Validator` are generic (raw-type warnings only).
- `<f:convertDateTime type="localDate|...">` uses `DateTimeFormatter`.
- `ExternalContext.getInitParameterMap()` is `Map<String,String>`.
- `<f:websocket>` needs `javax.faces.ENABLE_WEBSOCKET_ENDPOINT=true`.
- `<f:validateWholeBean>` needs `javax.faces.validator.ENABLE_VALIDATE_WHOLE_BEAN`.
- Facelets refresh is off by default in Production.
- JSF 2.2 introduced the `http://xmlns.jcp.org/jsf/*` namespaces; `http://java.sun.com/jsf/*` keeps working until Faces 5.0 ([Faces 5.0 plan](https://jakarta.ee/specifications/faces/5.0)). Do **not** switch XHTML to URNs in phase 2; that is Faces 4.0 syntax.
- **2.3 mode must be switched on:** add one class annotated `@javax.faces.annotation.FacesConfig(version = FacesConfig.Version.JSF_2_3)`, usually `@ApplicationScoped`. Without it, Mojarra 2.3 runs in 2.2-compatible mode, and `@Inject FacesContext` / CDI EL resolution fail **[inferred; the Mojarra README notes that from 4.0 `@FacesConfig` is no longer needed to activate CDI, which implies it was needed before — [README](https://github.com/eclipse-ee4j/mojarra)]**.

Faces/JSF 2.3 implementations and servers (javax):

| Option | Version (Central, Dec 2026) | Notes |
|---|---|---|
| Mojarra 2.3 | `org.glassfish:jakarta.faces:2.3.21` | Despite the groupId/artifactId, 2.3.x still uses `javax.faces` packages. JoinFaces 4.7.18 manages this exact artifact on Spring Boot 2.7.18 ([JoinFaces 4.7.18 POM](https://repo1.maven.org/maven2/org/joinfaces/joinfaces-dependencies/4.7.18/joinfaces-dependencies-4.7.18.pom)). Must be ≥ 2.3.10 (CVE-2019-17091). |
| MyFaces 2.3 | `org.apache.myfaces.core:myfaces-impl:2.3.12` (+ `myfaces-api`) | Must be ≥ 2.3.8 (CVE-2021-26296). |
| Tomcat 9 | 9.0.125 | Servlet 4.0. Bundle Faces + Weld 3.1 yourself (§3). |
| WildFly 26.1.3.Final | last Java EE 8 WildFly (27+ is jakarta) | Mojarra 2.3 + Weld built in **[inferred: version from metadata, EE 8 status from general knowledge]**. |
| Payara 5.2022.5 | last Payara 5 community build | EE 8, Mojarra 2.3 + Weld **[inferred]**. A committer called Payara upgrades a "nightmare" ([discussion #43](https://github.com/orgs/primefaces/discussions/43)). |
| TomEE 8.0.16 | EE 8 Web Profile | MyFaces 2.3 + OpenWebBeans **[inferred]**. |
| Open Liberty | `jsf-2.3` + `cdi-2.0` features | **[inferred, feature names not re-verified]** |
| JoinFaces 4.7.18 | Spring Boot 2.7.18, Mojarra 2.3.21, Weld 3.1.9, PF 11.0.0 | Override PrimeFaces to 15.0.21. |

PrimeFaces 15.x supports Faces 2.3 with Servlet 3.0+ / EL 2.2+ ([15 deps](https://github.com/primefaces/primefaces/blob/master/docs/15_0_0/gettingstarted/dependencies.md)).

---

## 3. @ManagedBean → CDI

Do this in **phase 2, still on javax**, so scope bugs stay separate from namespace bugs. CDI's `javax.faces.view.ViewScoped` needs JSF 2.2+.

| JSF managed-bean construct | CDI replacement (phase 2, javax) | After phase 3 | Notes |
|---|---|---|---|
| `@javax.faces.bean.ManagedBean` | `@javax.inject.Named` | `jakarta.inject.Named` | `name="x"` becomes `@Named("x")`. The default name (class name with first letter lowercased) is the same. |
| `@ManagedBean` with **no scope annotation** | `@Named @javax.enterprise.context.RequestScoped` | jakarta equivalents | A JSF managed bean without a scope is request-scoped; `@Named` alone is `@Dependent` **[inferred: JSF 2.x javadoc / CDI spec]**. Add the scope explicitly. |
| `javax.faces.bean.RequestScoped` / `SessionScoped` / `ApplicationScoped` | `javax.enterprise.context.*` of the same name | `jakarta.enterprise.context.*` | Mapping per OpenRewrite `FacesManagedBeansRemoved` ([jakarta-faces-4.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml)). |
| `javax.faces.bean.NoneScoped` | `javax.enterprise.context.Dependent` | `jakarta.enterprise.context.Dependent` | same source |
| `javax.faces.bean.ViewScoped` | **`javax.faces.view.ViewScoped`** | `jakarta.faces.view.ViewScoped` | Import trap: `@Named` + `javax.faces.bean.ViewScoped` compiles but gives the wrong lifecycle (one reported case behaved as application scope) ([OmniFaces fans](https://omnifaces-fans.blogspot.com/2015/11/jsf-scopes-tutorial-jsfcdi-view-scope.html)). Grep for it after conversion. |
| `@ManagedProperty("#{x}")` (bean injection) | `@Inject X x;` | same | Simplest when the EL names a bean. |
| `@ManagedProperty("#{param.id}")` (non-bean EL) | `@Inject @javax.faces.annotation.ManagedProperty("#{param.id}") private String id;` | `jakarta.faces.annotation.ManagedProperty` | The JSF 2.3 version is a CDI qualifier with a runtime type check ([Arjan Tijms](https://arjan-tijms.omnifaces.org/p/jsf-23.html)). It **needs `@Inject`**, which OpenRewrite does not add **[inferred from recipe content]**. It is evaluated at injection time, not per request. |
| `@ManagedBean(eager = true)` + `@ApplicationScoped` | `@ApplicationScoped` + `public void init(@Observes @Initialized(ApplicationScoped.class) Object ctx)`, or OmniFaces `@Eager` | same | Not automated by OpenRewrite ([jakarta-faces-4.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml) has no rule for it). `UpdateManagedBeanToNamed` only carries over `name`, so `eager` is lost **[inferred from [recipe source](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/java/org/openrewrite/java/migrate/jakarta/UpdateManagedBeanToNamed.java)]**. |
| `@CustomScoped("#{...}")` | Custom CDI scope (`Context` implementation) or a redesign onto view/conversation/session scope | same | OpenRewrite TODO: "not straightforward ChangeType" ([issue #1023](https://github.com/openrewrite/rewrite-migrate-java/issues/1023)). |
| `@ReferencedBean` | remove | — | "has no replacement" (recipe comment) |
| `faces-config.xml` `<managed-bean>` / `<managed-property>` | Annotate the class (`@Named` + scope, `@Inject`), or write a CDI `@Produces` method for third-party classes; delete the XML | same | Not automated. Faces 4.0 removed managed beans entirely ([BalusC Faces 4.0](https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html)). |
| `FacesContext.getCurrentInstance().getApplication().evaluateExpressionGet(...)` lookups of other beans | `@Inject` | same | Optional cleanup. |

**Do not run `FacesManagedBeansRemoved` or `UpdateManagedBeanToNamed` in phase 2.** They always emit **jakarta** types (`jakarta.enterprise.context.*`, `jakarta.inject.Named`) ([recipe YAML](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml), [Java source](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/java/org/openrewrite/java/migrate/jakarta/UpdateManagedBeanToNamed.java)), which breaks a javax build. For javax, put a project-local `rewrite.yml` at the project root:

```yaml
# shortcut: untested composite of core recipes; compile and grep afterwards. Scope-less @ManagedBean, eager, @CustomScoped, @Inject for @ManagedProperty stay manual.
type: specs.openrewrite.org/v1beta/recipe
name: local.ManagedBeanToCdiJavax
recipeList:
  - org.openrewrite.java.ChangeAnnotationAttributeName: {annotationType: javax.faces.bean.ManagedBean, oldAttributeName: name, newAttributeName: value}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.ManagedBean, newFullyQualifiedTypeName: javax.inject.Named}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.RequestScoped, newFullyQualifiedTypeName: javax.enterprise.context.RequestScoped}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.SessionScoped, newFullyQualifiedTypeName: javax.enterprise.context.SessionScoped}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.ApplicationScoped, newFullyQualifiedTypeName: javax.enterprise.context.ApplicationScoped}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.NoneScoped, newFullyQualifiedTypeName: javax.enterprise.context.Dependent}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.ViewScoped, newFullyQualifiedTypeName: javax.faces.view.ViewScoped}
  - org.openrewrite.java.ChangeType: {oldFullyQualifiedTypeName: javax.faces.bean.ManagedProperty, newFullyQualifiedTypeName: javax.faces.annotation.ManagedProperty}
  - org.openrewrite.java.RemoveAnnotationAttribute: {annotationType: javax.faces.annotation.ManagedProperty, attributeName: name}
```
Before running it, list the manual cases: `grep -rnE 'eager\s*=\s*true|@CustomScoped|@ReferencedBean|<managed-bean>' src/`, plus every `@ManagedBean` class with no scope annotation. Then run `mvn org.openrewrite.maven:rewrite-maven-plugin:6.46.1:run -Drewrite.activeRecipes=local.ManagedBeanToCdiJavax`. Core recipes need no `recipeArtifactCoordinates`.

**CDI correctness checks after conversion [inferred, general CDI rules; see platform notes Q1]:**
- `@ViewScoped`, `@SessionScoped` and `@ConversationScoped` beans, and everything they hold, must be `Serializable`.
- Normal-scoped beans must be proxyable: no `final` class or public methods, and a non-private no-arg constructor.
- `@PostConstruct` runs on the first proxied call, not at page build. Never read fields directly from another bean's proxy.
- `grep -rn 'javax.faces.bean' src/` must return nothing.

**CDI on Tomcat (no built-in CDI):**
- Tomcat 9 (javax): `org.jboss.weld.servlet:weld-servlet-shaded:3.1.9.Final` (CDI 2.0) in `WEB-INF/lib`. Its ServletContainerInitializer registers the listener.
- Tomcat 10.1 (Faces 4.0): Weld 5.1.x (CDI 4.0) **[inferred from version numbering]**. Tomcat 11 (Faces 4.1): `weld-servlet-shaded` 6.0.x, as the Mojarra 4.1 README specifies ([README](https://github.com/eclipse-ee4j/mojarra)). Do not use Weld 7 (CDI 5.0 / EE 12) **[inferred]**.
- `WEB-INF/beans.xml` is required ([Mojarra README](https://github.com/eclipse-ee4j/mojarra)). On a migrated legacy app, start with `bean-discovery-mode="all"` because many classes lack bean-defining annotations, and tighten to `annotated` later. In CDI 4.0 an *empty* `beans.xml` means `annotated`, not `all` **[inferred, CDI 4.0 spec change]**. OpenRewrite `BeanDiscovery` (in `JakartaEE10`) handles the jakarta `beans.xml` in phase 3 ([jakarta-ee-10.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-ee-10.yml)).
  - javax (CDI 2.0): `<beans xmlns="http://xmlns.jcp.org/xml/ns/javaee" version="2.0" bean-discovery-mode="all">`
  - jakarta (CDI 4.x): `<beans xmlns="https://jakarta.ee/xml/ns/jakartaee" version="4.0" bean-discovery-mode="all">` (`beans_4_0.xsd`)
- Code that looks up the `BeanManager` through JNDI also needs `META-INF/context.xml` with `<Resource name="BeanManager" auth="Container" type="javax.enterprise.inject.spi.BeanManager" factory="org.jboss.weld.resources.ManagerObjectFactory"/>` (use the `jakarta.` type after phase 3) **[inferred, Weld docs not fetched]**.
- Add a Bean Validation implementation if `<f:validateBean>` is used. For `<f:websocket>`, add JSON-P (Mojarra README).

---

## 4. javax → jakarta with OpenRewrite

Phase 3 changes the namespace and the server, but **not** PrimeFaces behaviour: you stay on PF 15.0.21 and switch to `<classifier>jakarta</classifier>`.

### Recipe IDs (rewrite-migrate-java 3.42.1)
| Recipe ID | What it is |
|---|---|
| `org.openrewrite.java.migrate.jakarta.JakartaEE10` | Full EE 9+10 migration: all `javax.*` EE packages, Faces 2→3→4, Servlet 6 removals, CDI 4 (`DeprecatedCDIAPIsRemoved40`, `BeanDiscovery`), FileUpload2, Jersey/EclipseLink/Shiro/Yasson upgrades, `UpdateJakartaPlatform10`. **Use for Faces 4.0 / Tomcat 10.1 / EE 10 servers.** |
| `org.openrewrite.java.migrate.jakarta.JakartaEE11` | `JakartaEE10` + `Faces4xMigrationToFaces41x` + `UpdateJakartaPlatform11`. **Use for Faces 4.1 / Tomcat 11 / EE 11 servers.** |
| `org.openrewrite.java.migrate.jakarta.Faces2xMigrationToJakartaFaces3x` | Faces-only step: `javax.faces`→`jakarta.faces` in Java/XHTML/JS/TS/properties; `faces-config` 3.0, taglib 3.0, `web.xml` 5.0, `web-fragment.xml`; JNDI `ClientSideSecretKey`/`FlashSecretKey`; removed EL classes, `ResourceResolver`, `StateManager` methods, `UIComponent` constants; `UpgradeFaces3OpenSourceLibraries`. |
| `org.openrewrite.java.migrate.jakarta.Faces3xMigrationToFaces4x` | Above + Faces API 4.0, XHTML URNs (`JakartaFacesXhtmlEE10`), `faces-config`/taglib 4.0, `web.xml`/`web-fragment.xml` 6.0, `FacesManagedBeansRemoved`, `UpgradeFaces4OpenSourceLibraries`. |
| `org.openrewrite.java.migrate.jakarta.Faces4xMigrationToFaces41x` | Above + Faces API 4.1, `OmniFacesNamespaceMigration` (`http://omnifaces.org/ui` and `/functions` → `omnifaces`), `UpgradeFaces41OpenSourceLibraries` (OmniFaces 5.x, MyFaces 4.1.x, Mojarra 4.1.x). |

Sources: [jakarta-ee-10.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-ee-10.yml), [jakarta-ee-11.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-ee-11.yml), [jakarta-faces-3.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-3.yml), [jakarta-faces-4.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml), [jakarta-faces-41.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-41.yml). There is no recipe called `JakartaFaces3xMigrationToJakartaFaces4x`.

```bash
mvn -U org.openrewrite.maven:rewrite-maven-plugin:6.46.1:dryRun \
  -Drewrite.recipeArtifactCoordinates=org.openrewrite.recipe:rewrite-migrate-java:3.42.1 \
  -Drewrite.activeRecipes=org.openrewrite.java.migrate.jakarta.JakartaEE10   # or ...JakartaEE11
# review target/rewrite/rewrite.patch, then the same command with :run
```

### What the recipes do to XHTML/JS (all plain-text `FindAndReplace`)
- Faces 4 URNs ([jakarta-faces-4.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml)):
  - `http://java.sun.com/jsf/html` and `http://xmlns.jcp.org/jsf/html` → `jakarta.faces.html`; likewise `core`, `facelets`, `composite` and `passthrough`.
  - `.../jsp/jstl/core` → `jakarta.tags.core`; `.../jstl/functions` → `jakarta.tags.functions`.
  - A catch-all `http://java.sun.com/jsf` → `jakarta.faces`.
  - `http://primefaces.org/ui/extensions` → `primefaces.extensions`; `http://primefaces.org/ui` → `primefaces`.
- The PF 15/16 docs use `xmlns:p="primefaces"` with the jakarta URNs ([15 helloworld](https://github.com/primefaces/primefaces/blob/master/docs/15_0_0/gettingstarted/helloworld.md)). The javax 15 jar's taglib declares only `http://primefaces.org/ui` ([taglib @ v15.0.21](https://github.com/primefaces/primefaces/blob/v15.0.21/primefaces/src/main/resources/META-INF/primefaces.taglib.xml)), so never apply these rewrites in phase 2.
- `*.js;*.ts;*.properties`: `javax.` → `jakarta.`, `window.jsf` → `window.faces`, `jsf.ajax` → `faces.ajax` ([jakarta-faces-3.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-3.yml)). Inline `<script>` in XHTML is **not** in that file pattern **[inferred]**. Grep it: `grep -rnE 'jsf\.(ajax|util|push)|window\.jsf|javax\.faces\.ViewState' --include=*.xhtml .`

### What the recipes miss: fix by hand
1. **PrimeFaces pinned to 14.** `UpgradeFaces3/4OpenSourceLibraries` sets `primefaces` and `primefaces-extensions` to `14.0.x` with classifier `jakarta`, and OmniFaces to `4.x` ([jakarta-faces-3.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-3.yml)).
   - Phase 3: set PrimeFaces and Extensions to **15.0.21** and keep `<classifier>jakarta</classifier>`. Both have `-jakarta.jar` ([PFE 15.0.21 dir](https://repo1.maven.org/maven2/org/primefaces/extensions/primefaces-extensions/15.0.21/)). `primefaces-themes` has no classifier and needs none.
   - Phase 4: set **16.0.4** and **delete the classifier**. 16+ publishes none, so resolution fails if it is left in ([16.0.4 dir](https://repo1.maven.org/maven2/org/primefaces/primefaces/16.0.4/)).
2. **JNDI `jsf/ProjectStage` → `faces/ProjectStage`** is not renamed. `FacesJNDINamesChanged` covers only `ClientSideSecretKey`/`FlashSecretKey` ([jakarta-faces-3.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-3.yml), [BalusC Faces 4.0](https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html)). Check `web.xml` `<env-entry>` and the server JNDI config.
3. **Composite components:** `id="#{cc.clientId}"` throws `IllegalArgumentException` on Faces 4 ([Melloware](https://melloware.com/blog/jakarta-ee-upgrade/)). Also, `@this` in `<f:ajax>` inside a composite now means the whole composite ([BalusC Faces 4.0](https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html)).
4. **Implementation-specific params:** `com.sun.faces.*` / `org.apache.myfaces.*` context params, server-level config and `@WebInitParam` are outside `web.xml` value rewriting. Grep for them.
5. Leftover `javax` imports from libraries with no Jakarta release, reflection or string-built class names, `faces-config` `<managed-bean>` (§3), and RichFaces pages (no Jakarta release; [metadata](https://repo1.maven.org/maven2/org/richfaces/richfaces/maven-metadata.xml)).
6. **Commons FileUpload:** remove `FileUploadFilter` and the dependency; PF 15 removed support ([15.0 guide](https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/15_0_0.md); maintainer: "Just dont use commons-fileupload on jakarta", [discussion #43](https://github.com/orgs/primefaces/discussions/43)). `FileuploadToFileUpload2` only rewrites *your* code that uses it.
7. Faces 4.0 removed APIs that the recipes only partly cover: JSP views, `javax.faces.el.*` (MethodBinding/ValueBinding), `ResourceResolver`, `StateManager` deprecated methods, `CURRENT_COMPONENT` ([BalusC Faces 4.0](https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html)). Compile errors list what is left.

Binary converters (the Tomcat `jakartaee-migration` tool, Eclipse Transformer) only rename packages. Use them for third-party jars that have no Jakarta release, never for the app source, because they cannot fix removed Faces 4 APIs ([tomcat-jakartaee-migration](https://github.com/apache/tomcat-jakartaee-migration), [Eclipse Transformer](https://github.com/eclipse-transformer/transformer)).

---

## 5. Server/runtime matrix and companion libraries

### Faces 4.0 / 4.1 runtimes (Dec 2026)
| Runtime | Faces | CDI | What you add to the WAR | Source |
|---|---|---|---|---|
| Tomcat **10.1** (10.1.63, Servlet 6.0) | 4.0 only | none built in | Mojarra `org.glassfish:jakarta.faces:4.0.31` or MyFaces 4.0.x + Weld 5.1.x (`weld-servlet-shaded`) + `beans.xml` | [tomcat metadata](https://repo1.maven.org/maven2/org/apache/tomcat/tomcat-catalina/maven-metadata.xml); Weld line **[inferred]** |
| Tomcat **11** (11.0.30, Servlet 6.1) | 4.0 or 4.1 | none built in | Mojarra `4.1.22` or MyFaces `4.1.4` + `weld-servlet-shaded` 6.0.x + `beans.xml` | [Mojarra README](https://github.com/eclipse-ee4j/mojarra) (Mojarra 4.1 needs Java 17, Servlet 6.1, EL 6.0, CDI 4.1) |
| Jetty 12.1 | EE10/EE11 environments | none | as Tomcat | **[inferred]** |
| WildFly 42.0.1.Final | 4.1 (BOM `jakarta.faces` 4.1.2, Mojarra) | Weld built in | nothing; mark Faces/CDI `provided` | [WildFly EE BOM](https://repo1.maven.org/maven2/org/wildfly/bom/wildfly-ee/42.0.1.Final/wildfly-ee-42.0.1.Final.pom) |
| Payara 7.2026.12 | EE 11, Mojarra 4.1.18.payara-p1 | Weld | nothing | [Payara BOM](https://repo1.maven.org/maven2/fish/payara/api/payara-bom/7.2026.12/payara-bom-7.2026.12.pom) |
| GlassFish 7+ | EE 10 (Faces 4.0) | Weld | nothing | **[inferred]** |
| Open Liberty 26.0.0.11 | `faces-4.1` feature (MyFaces); `facesContainer-4.1` to bring your own | `cdi-4.1` | nothing, or Mojarra with facesContainer | [faces-4.1](https://www.openliberty.io/docs/latest/reference/feature/faces-4.1.html), [facesContainer-4.1](https://openliberty.io/docs/latest/reference/feature/facesContainer-4.1.html) |
| TomEE 10.3.0 | EE 10 Web Profile: MyFaces 4.0 | OpenWebBeans | nothing (11.0.0-M2 is a milestone) | [TomEE POM](https://repo1.maven.org/maven2/org/apache/tomee/tomee-project/10.3.0/tomee-project-10.3.0.pom) |
| JoinFaces 6.2.0 (Spring Boot 4.2.0) | Faces 4.1.2 API; Mojarra or MyFaces starter | Weld 6.0.4 or OpenWebBeans 4.1.1 starters | starters; manages PF 16.0.1, PFE/themes 16.0.2, OmniFaces 5.5.7. Bump PF to 16.0.4 | [JoinFaces 6.2.0 POM](https://repo1.maven.org/maven2/org/joinfaces/joinfaces-dependencies/6.2.0/joinfaces-dependencies-6.2.0.pom) |

Mojarra and MyFaces are interchangeable for PrimeFaces; PF 17 names both ([17 deps](https://github.com/primefaces/primefaces/blob/master/docs/17_0_0/gettingstarted/dependencies.md)). Match the eventual production server. In Mojarra 4.x CDI "is always active and cannot be turned off" ([README](https://github.com/eclipse-ee4j/mojarra)). PF 16 needs Faces 4.0+ / Java 11+; PF 17 needs Faces 4.0/4.1, Java 17+, Servlet 6.0+, EL 5.0+ ([16 guide](https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/16_0_0.md), [17 deps](https://github.com/primefaces/primefaces/blob/master/docs/17_0_0/gettingstarted/dependencies.md)).

### Companion library versions per phase (Maven Central, Dec 2026)
| Library | Phase 1 (Java 8, JSF 2.0/2.1) | Phase 2 (javax 2.3) | Phase 3 (jakarta, PF 15) | Phase 4 (PF 16) | Phase 5 (PF 17) |
|---|---|---|---|---|---|
| `org.primefaces:primefaces` | 13.0.30 (≥13.0.29 for CVE-2026-17495) | 15.0.21 | 15.0.21 `jakarta` | 16.0.4 | 17.0.x once GA (17.0.0-M1 now) |
| `org.primefaces.extensions:primefaces-extensions` | 13.0.23 | 15.0.21 | 15.0.21 `jakarta` | 16.0.4 | 17.x |
| `org.primefaces:primefaces-themes` (non-Saga themes) | n/a (built-in/legacy themes) | 15.0.21 | 15.0.21 | 16.0.4 | removed (token themes in core) |
| `org.omnifaces:omnifaces` | 1.14.4 (JSF 2.0) / 2.7.34 (JSF 2.2) **[baselines inferred]** | 3.14.29 (JSF 2.3) | 4.7.19 (Faces 4.0, Java 11) or 5.5.8 (Faces 4.1, Java 17) | same | 5.5.x |
| Mojarra | server-provided 2.0/2.1 | `org.glassfish:jakarta.faces:2.3.21` | 4.0.31 / 4.1.22 | same | same |
| MyFaces | server-provided | 2.3.12 | 4.0.x / 4.1.4 | same | same |
| Weld (Tomcat only) | — | 3.1.9.Final | 5.1.x (10.1) / 6.0.x (11) | same | same |
| RichFaces | must be rewritten before phase 3: last 5.0.0.Alpha3 (2016), javax only | | | | |

Sources: [PF metadata](https://repo1.maven.org/maven2/org/primefaces/primefaces/maven-metadata.xml), [PFE metadata](https://repo1.maven.org/maven2/org/primefaces/extensions/primefaces-extensions/maven-metadata.xml), [themes metadata](https://repo1.maven.org/maven2/org/primefaces/primefaces-themes/maven-metadata.xml), [OmniFaces metadata](https://repo1.maven.org/maven2/org/omnifaces/omnifaces/maven-metadata.xml), [OmniFaces 5 baseline](https://balusc.omnifaces.org/2025/12/), [weld-servlet-shaded metadata](https://repo1.maven.org/maven2/org/jboss/weld/servlet/weld-servlet-shaded/maven-metadata.xml), [MyFaces metadata](https://repo1.maven.org/maven2/org/apache/myfaces/core/myfaces-impl/maven-metadata.xml), [Mojarra metadata](https://repo1.maven.org/maven2/org/glassfish/jakarta.faces/maven-metadata.xml). All listed OmniFaces versions are past the CVE-2026-41883 and CVE-2026-102695 fixes. PFE 17 absorbs `TriStateManyCheckbox` and `pe:javascript` into core ([17 whatsnew](https://github.com/primefaces/primefaces/blob/master/docs/17_0_0/gettingstarted/whatsnew.md)).

---

## 6. Pitfalls
1. Maven `LATEST`/`RELEASE` or version ranges resolve PrimeFaces to **17.0.0-M1**. Pin exact versions. — [PF metadata](https://repo1.maven.org/maven2/org/primefaces/primefaces/maven-metadata.xml)
2. On PF 15 with Faces 3/4, a missing `jakarta` classifier makes deploys fail. — [discussion #43](https://github.com/orgs/primefaces/discussions/43)
3. A leftover `jakarta` classifier on PF 16 makes dependency resolution fail. — [16.0.4 dir](https://repo1.maven.org/maven2/org/primefaces/primefaces/16.0.4/)
4. OpenRewrite moves PrimeFaces/PFE to 14.0.x, not 15/16. — [jakarta-faces-3.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-3.yml)
5. The Faces 4 managed-bean recipes emit jakarta types, so they are unusable on javax in phase 2. — [recipe source](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/java/org/openrewrite/java/migrate/jakarta/UpdateManagedBeanToNamed.java)
6. A scope-less `@ManagedBean` (request scope) becomes `@Named` (`@Dependent`), a silent behaviour change. — **[inferred, JSF/CDI specs]**
7. `@Named` + `javax.faces.bean.ViewScoped` compiles but has the wrong lifecycle. — [OmniFaces fans](https://omnifaces-fans.blogspot.com/2015/11/jsf-scopes-tutorial-jsfcdi-view-scope.html)
8. `eager=true`, `@CustomScoped` and `faces-config` `<managed-bean>` are not converted. — [jakarta-faces-4.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml)
9. JSF 2.3 CDI features stay off without `@FacesConfig(version = JSF_2_3)` on Mojarra 2.3. — **[inferred]**, see §2
10. Passivating scopes need `Serializable` beans; normal scopes need proxyable classes. — platform notes Q1 **[inferred]**
11. JNDI `jsf/ProjectStage` is not renamed to `faces/ProjectStage`. — [jakarta-faces-3.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-3.yml), [BalusC](https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html)
12. A missing `faces/ClientSideSecretKey` falls back to a random per-node AES key, which breaks client state across a cluster or restart. Prefer server state saving. — [SO answer (archived)](https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/a/35626681)
13. Set `jakarta.faces.PROJECT_STAGE=Production` explicitly; legacy apps often hard-code Development. — platform notes Q6 **[inferred]**
14. Custom JS/tests reading `javax.faces.ViewState` or calling `jsf.ajax.*` inline in XHTML are not rewritten. — **[inferred from recipe filePattern]**
15. `id="#{cc.clientId}"` in composites throws on Faces 4. — [Melloware](https://melloware.com/blog/jakarta-ee-upgrade/)
16. `@this` in a composite's `<f:ajax>` now targets the whole composite. — [BalusC Faces 4.0](https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html)
17. Mojarra 4.1 / OmniFaces 5 need Servlet 6.1, which means Tomcat 11, not 10.1. — [Mojarra README](https://github.com/eclipse-ee4j/mojarra), [OmniFaces 5](https://balusc.omnifaces.org/2025/12/)
18. Mojarra 4.1 renders ViewState with `autocomplete="one-time-code"`. Restore the old behaviour with `com.sun.faces.autoCompleteOffOnViewState=true` if tests depend on it. — [BalusC June 2024](https://balusc.omnifaces.org/2024/06/)
19. Commons FileUpload is unsupported on jakarta and removed in PF 15. Delete `FileUploadFilter`. — [discussion #43](https://github.com/orgs/primefaces/discussions/43), [15.0 guide](https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/15_0_0.md)
20. XHTML rewrites are text substitutions, including a catch-all `http://java.sun.com/jsf` → `jakarta.faces`. Review the diff. — [jakarta-faces-4.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-4.yml)
21. Unrendered `p:` tags show up as raw `<p:...>` in the HTML source, which signals a namespace/taglib mismatch after the rewrite. Grep the rendered pages. — **[inferred]**
22. The OmniFaces namespace moves to `omnifaces` only in the 4.1 recipe chain. On `JakartaEE10`, leave or rewrite it by hand. — [jakarta-faces-41.yml](https://github.com/openrewrite/rewrite-migrate-java/blob/v3.42.1/src/main/resources/META-INF/rewrite/jakarta-faces-41.yml)
23. The old `http://java.sun.com/jsf/*` and `xmlns.jcp.org` namespaces will be dropped in Faces 5.0. Move to URNs in phase 3. — [Faces 5.0](https://jakarta.ee/specifications/faces/5.0)
24. Binary converters cannot fix removed Faces 4 APIs. Use them only for third-party jars. — [tomcat-jakartaee-migration](https://github.com/apache/tomcat-jakartaee-migration)
25. RichFaces has no Jakarta release. Rewrite those pages before phase 3. — [RichFaces metadata](https://repo1.maven.org/maven2/org/richfaces/richfaces/maven-metadata.xml)
26. rewrite-migrate-java GitHub tags (v3.86.x) are ahead of Maven Central (3.42.1). Pin the Central version, or the plugin fails to resolve. — [metadata](https://repo1.maven.org/maven2/org/openrewrite/recipe/rewrite-migrate-java/maven-metadata.xml)
27. Payara upgrades were called a "nightmare" by a PF committer. Budget extra time there. — [discussion #43](https://github.com/orgs/primefaces/discussions/43)
28. Faces 4.1 deprecates full state saving for removal. Drop `javax.faces.FULL_STATE_SAVING_VIEW_IDS` / `PARTIAL_STATE_SAVING=false`. — [BalusC June 2024](https://balusc.omnifaces.org/2024/06/)
