# Target versions and support dates

Facts as of **2026-12-12**. Releases move every 4 weeks, so check the sources before you pin a version, and say in the report which facts you re-checked.

## What to target

- **Liberty:** the newest *quarterly* fix pack (version ending .3, .6, .9 or .12), not simply the newest one.
  - Latest GA verified: **26.0.0.11** (3 Nov 2026). **26.0.0.12** was in beta on 30 Nov 2026 and is due mid-December.
  - So: 26.0.0.12 once it is GA, else **26.0.0.9** (8 Sep 2026), the newest quarterly release already out.
  - Open Liberty and WebSphere Liberty share version numbers.
- **JDK:** **IBM Semeru Runtime 25** (LTS, GA Sep 2025, End of Availability **30 Sep 2033**). Latest build seen: 25.0.5.0 (Oct 2026).
  - Semeru 27 (Sep 2026) is a 6-month feature release ending 31 Mar 2027. Don't target it.
  - Liberty supports Java 25 from **25.0.0.10** (7 Oct 2025).
- **Jakarta EE end state:** EE 11 (`jakartaee-11.0` / `webProfile-11.0`), GA in Liberty since **26.0.0.5** (19 May 2026). EE 10 is a fine intermediate step when a library (e.g. CXF 4.1) is not on EE 11 yet.

## What "LTS" means for Liberty

There is no branded Liberty LTS stream. IBM's **Single Stream Continuous Delivery (SSCD)** policy applies:

- every fix pack is supported for **5 years**, but gets interim fixes (iFixes) for only **24 weeks**;
- quarterly fix packs (.3/.6/.9/.12) get iFixes for **2 years**, and the two newest get proactive security iFixes;
- an iFix can be requested only on one of the 6 newest fix packs or 8 newest quarterly ones; security iFixes need CVSS >= 7.0.

IBM container notices call the quarterly releases "LTS" informally. In plans and contracts, cite SSCD terms, not "LTS".

**Upgrade cadence:** move to the newest quarterly fix pack about **every 6 months**. Only the two newest quarterlies get proactive security iFixes, so a yearly cadence leaves months where security fixes must be requested; after 2 years a quarterly gets no iFixes at all.

## Java support on Liberty

| Java | Last Liberty fix pack | Support ends |
|---|---|---|
| 8 | 28.0.0.12 (29.0.0.1 drops it) | Dec 2030 (extended Oct 2025) |
| 11, 17 | 27.0.0.10 | Oct 2027 (IBM removal notices; verify) |
| 21 | 29.0.0.10 | Oct 2029 |
| 25 | not announced | not announced |

Semeru lifecycle (End of Availability): 8 = 31 Dec 2032, 11 = 31 Oct 2027, 17 = 31 Jan 2029, 21 = 30 Sep 2031, 25 = 30 Sep 2033.

## WebSphere traditional

- IBM: "no planned end-of-support date" for 8.5.5 and 9.0.5; an earlier commitment says standard support runs "until at least 2030".
- tWAS 9.0.5 runs only on IBM SDK Java 8. There is no tWAS on Java 11/17/21/25.
- **The real deadline is Java 8's end in Dec 2030.** An app stays tied to it until it leaves tWAS, which is why the Liberty move comes first.
- A WAS / WAS ND entitlement covers WebSphere Liberty and IBM support for Open Liberty, so licensing rarely blocks the move.

## Semeru editions

- Open Edition (GPLv2 + Classpath Exception) and Certified Edition (IBM licence, Java SE TCK-tested) are built from the same code and behave the same.
- On z/OS only the Certified Edition exists (Semeru Certified Edition for z/OS 25 GA 10 Apr 2026).
- Downloading either does not create a support entitlement; the IBM product or support offering does.

## Containers

- Images: `icr.io/appcafe/websphere-liberty` and `icr.io/appcafe/open-liberty` (the Docker Hub `ibmcom/*` images are retired).
- `latest` = `full-java25-openj9-ubi-minimal`. Prefer the `*-java25-openj9-ubi-minimal` tags (`kernel-slim-...` for small images).
- 26.0.0.12 is the last release published with UBI Standard (`-ubi`) images. Java 21/25 images are UBI Minimal.
- InstantOn: documented for Semeru 11/17/21 only, **not 25** yet; needs Linux kernel 5.9+ and UBI images.

## Open questions to flag in reports

- Whether 26.0.0.12 is GA (check openliberty.io/blog).
- Neither IBM nor Open Liberty explicitly certifies or excludes the javax features (`javaee-8.0`) on Java 25. Liberty says it runs on every Java version in its table. Check the feature page before promising it.
- InstantOn on Java 25.

## Sources

- SSCD policy: https://www.ibm.com/support/pages/single-stream-continuous-delivery-sscd-software-support-lifecycle-policy-websphere-liberty
- Semeru lifecycle: https://www.ibm.com/support/pages/node/6451203
- Liberty Java SE support: https://openliberty.io/docs/latest/java-se.html
- Liberty Java 8 extension: https://community.ibm.com/community/user/blogs/macdara-butler/2025/11/13/liberty-java-8-support
- tWAS support: https://www.ibm.com/support/pages/node/873142
- Liberty release blog: https://openliberty.io/blog
- Container images: https://openliberty.io/docs/latest/container-images.html
- InstantOn: https://openliberty.io/docs/latest/instanton.html
