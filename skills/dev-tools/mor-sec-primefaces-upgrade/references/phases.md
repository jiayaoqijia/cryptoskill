# Upgrade phases

The phases are cumulative and run one at a time. Each one changes a single dimension and ends with a green parity run before the next begins. A user may choose a range ("through phase 2"), but the gate between phases still applies.

Facts as of 2026-12-12 (check Maven Central for newer patch releases before pinning):

- **Latest stable:** 16.0.4, released 2026-12-02.
- **Milestone:** 17.0.0-M1. Maven Central's `latest` and `release` tags point at it, so always pin an exact version.
- **Last line on Java 8 and JSF 2.0–2.2:** 13.x (13.0.30, 2026-12-09).
- **Last line on javax (JSF 2.3):** 15.x (15.0.21). It also ships a `jakarta` classifier jar.
- **16.x is jakarta only.** It needs Java 11+ and Faces 4.0+.
- **14.0 dropped Java 8 and JSF 2.0–2.2.**

## Menu to present to the user

| Phase | Ends on | Changes | Requires first | Typical CVEs closed (confirm against the Step 2 report) | Main UI risk |
|---|---|---|---|---|---|
| **0: hotfix on today's JDK** | 6.2.x (Java 6+) or 7.0 (Java 7+), javax, same JSF | PrimeFaces 5.x → 6.2 (→ 7.0) only. No runtime change | Nothing | CVE-2017-1000486 (RCE, KEV) | jQuery 3 (6.2). Bundled-JS CVEs stay open until 8.0+ |
| **1-min: security floor** | latest public 8.0.x on Maven Central, Java 8, javax | PrimeFaces 5.x → 6.2 → 7.0 → 8.0 only | Java 8 runtime | CVE-2017-1000486 (RCE, KEV), CVE-2020-10544 (XSS) | jQuery 3 (6.2), FileUpload API (8.0), DataTable/LazyDataModel (8.0), `RequestContext` removed (7.0) |
| **1: last Java 8 line** | latest 13.0.x, Java 8, javax | 1-min, plus 8 → 10 → 11 → 12 → 13 | Java 8 runtime | Same as 1-min, plus years of unnumbered XSS and hardening fixes | Themes: aristo and omega removed in 10, so plan the restore. Also FontAwesome unbundled (11), carousel and galleria rewritten (11), jqPlot charts removed (13; use the per-type Chart.js tags such as `p:lineChart`, since `<p:chart>` JSON needs 14+), `p:editor` removed (10) |
| **2: modern Java + CDI** | latest 15.0.x (javax jar), Java 17 or 21, JSF 2.3 | JDK, server (EE 8 / JSF 2.3), `@ManagedBean` → CDI, PrimeFaces 13 → 14 → 15 | Phase 1 done | Old JSF implementation and server CVEs, commons-fileupload (no longer needed from 15) | Search expressions stricter (14), ThemeRoller themes unsupported (15), the other themes moved to `primefaces-themes` (15), per-type chart tags removed (15), legacy widget calls removed (15), CDI scope mix-ups |
| **3: javax → jakarta** | 15.0.x with `<classifier>jakarta</classifier>`, Faces 4.0/4.1 server | Namespace only: Java packages, XHTML namespaces, config schemas, server | Phase 2 done; RichFaces pages already rewritten | JSF/server CVEs on the javax stack | Low by design, because the PrimeFaces version doesn't change. Watch the `jsf.js`→`faces.js` change and composite `#{cc.clientId}` |
| **4: current major** | 16.0.x (no classifier) | PrimeFaces 15 → 16 | Phase 3 done | Whatever 15.x lacks (check OSV) | Widgets became ES classes, so custom `.extend`/`_super` breaks. Paginator defaults to the bottom only, `p:separator` was removed, PrimeFlex 4 |
| 5: next major (not yet) | 17.x after GA | Token themes, `ui-*`→`p-*` classes, no jQuery UI | Phase 4 done, and 17 GA | — | Every CSS override and theme. Don't offer this before 17 reaches GA; mention it only as the horizon |

**When the JDK can't move soon.** If CVE-2017-1000486 is `AFFECTED` and the app is stuck on Java 6 or 7, offer **0** first. It is the only way to close the actively exploited RCE without touching the runtime. It is a bridge to 1-min or 1, not a destination.

**Recommending a phase.** For an app on 3.x–5.x with CVE-2017-1000486 `AFFECTED`, recommend **1-min** when time to a patched production release is what matters most. Recommend **1** when the team can absorb the theme work now. Either way, say that 1-min is a stepping stone and not a place to stay: free fixes follow the latest major, and 8.x only gets public builds sporadically.

## Prerequisites and checks per phase

**Phase 1 / 1-min**
- The runtime runs on Java 8 or later; a Java 6/7 server must move first. Tomcat 7 and 8.5 both run on Java 8. Compile with `--release 8` (or `-source 8 -target 8`).
- JSF 2.0–2.2 is fine. Don't change the JSF implementation in this phase unless a hop demands it.
- Switch `<repository>` URLs from `http://` to `https://`, or remove the old `repository.primefaces.org` entry (current releases are on Maven Central). Maven 3.8.1+ blocks plaintext repositories, and a plaintext repository is a supply-chain risk anyway.
- Remove `primefaces.THEME` values that no longer exist only after you have restored the look. See "Restoring the old look and behaviour" in `breaking-changes.md`.
- PrimeFaces Extensions must match the PrimeFaces version exactly. OmniFaces stays on a release compatible with JSF 2.x and Java 8: 2.7.x, or 3.x for JSF 2.3.

**Phase 2**
- An EE 8 / JSF 2.3 server: Tomcat 9 plus Mojarra or MyFaces 2.3 plus Weld, or WildFly 26, Payara 5 or Open Liberty.
- Switch to CDI while still on javax. See the mapping table in `platform-migration.md`.
- Upgrade OmniFaces to 3.x (javax).

**Phase 3**
- Faces 4.0 means Jakarta EE 10, or Tomcat 10.1 with Mojarra 4.0.x.
- Faces 4.1 means Jakarta EE 11, or Tomcat 11 with Mojarra 4.1.x (Mojarra 4.1 needs Servlet 6.1).
- OmniFaces 4.7.x (Faces 4.0, Java 11) or 5.5.x (Faces 4.1, Java 17).
- Use OpenRewrite `JakartaEE10` / `JakartaEE11`, then override PrimeFaces back to 15.x with the `jakarta` classifier. The recipes pin 14.x.

**Phase 4**
- Remove the classifier and set 16.0.x. Match PrimeFaces Extensions 16.0.x and `primefaces-themes` 16.0.x when a non-Saga theme is used.

## Exit criteria for every phase

1. The project builds and the existing unit tests pass.
2. `inventory.py --to <phase target>` shows no remaining hits for hops at or below the target, or each remaining hit is explained in the report.
3. The parity suite passes against the original baselines, or every difference is listed with images and the user has accepted it. Without a run, the status is UNVERIFIED.
4. `cve-after.json` and `cve-diff.md` exist and were produced from the upgraded build.
5. Baselines are unchanged since the baseline tag.
6. `UPGRADE-REPORT.md` is written.
