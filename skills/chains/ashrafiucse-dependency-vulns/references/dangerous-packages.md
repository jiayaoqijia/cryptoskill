# Dangerous Packages Pack — risk beyond CVE scanning

OSV/npm-audit answer "does this version have a published advisory?" — they
are silent on: discontinued-but-unpatched packages, compromised releases
that never got a CVE, packages that are only dangerous in HOW they're used,
and code VENDORED into the repo (invisible to manifest scanners entirely).
This pack covers the four classes. Load it with Step 2.7 of `../SKILL.md`.

## 1 — Discontinued / unfixable: flag regardless of advisory state

| Package | Why it's a finding | Detection | Fix |
|---|---|---|---|
| `vm2` (npm) | Discontinued Jul 2023, RESUMED 2026-09 with 3.12.2 (fixes CVE-2026-100721 external-resolver prefix escape — vuln-db entry). **2026-12: two more escape advisories formalized (GHSA-6454-5x88-m6jw host-Promise species, GHSA-j89j-5m6r-cr2q nullish this-receiver → host RCE), both patched 3.12.1 — the 3.12.2 floor still covers them; the discontinued-era family (CVE-2023-30547/29199/37903) remains UNPATCHED below 3.12.2, and every quarter adds another escape — treat `vm2` as permanently untrusted | `rg -n '"vm2"' package*.json; rg -n "require\(['\"]vm2['\"]\)|new VM\(" ` | 3.12.2+ if NodeVM `require.external` used; otherwise migrate to `isolated-vm`/dropped-privilege process — sandbox as sole boundary is still HIGH |
| `image_optimizer` (rubygems) | OS command injection via `identify_format` — Ruby backticks get attacker-controlled IMAGE PATHS when `identify` is enabled (CVE-2026-107704). 1.3.0–1.9.0 = ALL releases; 1.9.0 is latest (2022) — UNFIXABLE (verified 2026-10-09) | `rg -n "image_optimizer" Gemfile*; rg -n "ImageOptimizer|identify" app/ lib/ -g '*.rb'` | No fixed release: switch to `Open3.capture3('identify', path)` argument-array execution or `identify: false`; regenerate uploaded filenames server-side before tool use |
| `ppt2png` (npm) | OS command injection: input/output PATHS reach `child_process.exec()` string form (CVE-2026-107699). All versions through 0.0.6 = `latest` — UNFIXABLE (verified 2026-10-09); upload handlers converting user decks are the classic sink | `rg -n '"ppt2png"' package*.json; rg -n "ppt2png" src/ -g '*.js' -g '*.ts'` | No fixed release: replace with `execFile`-style argument-array pipeline; reject shell metacharacters in generated filenames |
| `AjaxPro.2` (NuGet/.NET) | Deserialization of arbitrary .NET classes from request data → RCE (CVE-2021-23758, KEV). Fix exists ONLY as a GitHub source commit — NO patched version was ever published to the registry (project dead since ~2013): EVERY resolvable version is vulnerable | `rg -n -i "ajaxpro" packages.config **/*.csproj; rg --files \| rg -i 'AjaxPro.*\.dll'` | No registry fix: remove the dependency (modern AJAX handlers); interim WAF-block `.ajaxpro/` handler paths — vuln-db entry carries full detection |
| `office-converter` (npm) | OS command injection via fileName in `generatePdf()`/`generateHtml()` — `$(...)`, backticks, quote-breakout (CVE-2020-37282, re-disclosed in the 2026-10 converter batch). ALL versions through 1.0.2 = `latest` — UNFIXABLE (verified 2026-10-16) | `rg -n '"office-converter"' package*.json` | No fixed release: argument-array pipeline + server-regenerated filenames |
| `pypdftk` (PyPI) | Shell commands built as strings from caller-supplied `pdf_path`/`out_file` in `fill_form()`/`dump_data_fields()`/`pdftk_cmd_util()` (CVE-2026-110636). ALL versions through 0.5 = `latest` — UNFIXABLE (verified 2026-10-16) | `rg -n "pypdftk" requirements*.txt pyproject.toml` | No fixed release: `subprocess.run([...])` argument arrays + regenerated paths |
| `doc-recog` (npm) | Document paths to `recog()`/`tag()` reach string-form shell calls (CVE-2026-110638). ALL versions through 1.1.6 = `latest` — UNFIXABLE (verified 2026-10-16) | `rg -n '"doc-recog"' package*.json` | No fixed release: argument-array execution + regenerated paths |
| `whisper-node` (npm) | `filePath` and `whisperOptions.language` reach string-form shell commands in `whisper()` (CVE-2026-110640) — transcription pipelines ingesting user audio are the classic sink. ALL versions through 1.1.1 = `latest` — UNFIXABLE (verified 2026-10-16) | `rg -n '"whisper-node"' package*.json` | No fixed release: argument arrays + regenerated paths + allowlisted language values |
| `transcribe2texts` (npm) | `audioPath` to `transcribeAudio()` builds shell strings (CVE-2026-110643). ALL versions through 1.0.6 = `latest` — UNFIXABLE (verified 2026-10-16) | `rg -n '"transcribe2texts"' package*.json` | No fixed release: argument-array execution + regenerated paths |
| `request` (npm) | Deprecated (2020), unmaintained; known issues will never be fixed (e.g. CVE-2023-28155 SSRF via redirect) | `rg -n '"request"' package*.json; rg -n "require\(['\"]request['\"]\)"` | `undici`/native fetch/`got`; short-term: disable redirect-following on user URLs |
| `node-uuid` | Renamed `uuid`; frozen old name | manifest grep | `uuid@8+` |
| `querystring` (npm) | Legacy API, unexpected prototype behavior | manifest grep | `URLSearchParams` / `qs` current |
| `moment` | Maintenance mode (project's own notice) — LOW/MEDIUM hygiene | manifest grep | `dayjs`/`luxon`/Intl |
| `faker`/`colors` post-2022 | Maintenance-dead after the self-sabotage incident family | manifest grep | modern alternatives |

Rule: discontinued + security-relevant usage (executes code, parses input,
makes requests) → **High**; discontinued + passive utility → MEDIUM note.

## 2 — Compromised-release history: exact versions, often NO CVE

These shipped malware in specific releases — version greps catch them even
with zero network and zero advisories:

| Package | Malicious versions | Payload |
|---|---|---|
| `event-stream` | 3.3.6 (via `flatmap-stream`) | wallet theft (targeted a Bitcoin copay dev) |
| `ua-parser-js` | 0.7.29, 0.8.1, 1.0.12 | cryptominer + credential dropper |
| `eslint-scope` | 3.7.2 | postinstall npm token exfiltration |
| `coa`, `rc` | one 2021 release each | environment/token exfiltration (stole npm tokens from CI) |
| `node-ipc` | 11.x ("protestware") | wiped/overwrote files on Russia-locale systems |
| `cross-env` | 7.0.x (2019, one release) | env exfiltration |
| `arrayref` (crates.io) | 0.3.10 (the ONLY affected version — GHSA-jvc2-9prg-ffvc: a malicious build-time dependency shipped in that release; no patched release at disclosure) | build-script supply-chain compromise — audit `build.rs` if vendored; never build 0.3.10 from source |
| `MCPHub Desktop` (Tauri app, not a registry package) | through 26.11.25 (CVE-2026-161333: the Tauri updater PRIVATE signing key `src-tauri/updater/mcphub.key` is committed in the public repo) | update-channel compromise: anyone with repo read access can sign malicious updates existing installs will accept — treat installed builds ≤26.11.25 as untrusted, re-key the updater, and force a verified update path |

```bash
rg -n '"(event-stream|ua-parser-js|eslint-scope|coa|rc|node-ipc|cross-env)"\s*:\s*"[^"]*"' package*.json package-lock.json 2>/dev/null
```
Any exact-version match → **Critical**: rotate every credential that existed
while it was installed (postinstall ran with them), remove, lockfile-refresh.
The registry grep covers npm rows only — the two non-manifest rows need
their own checks: `arrayref` is a crates.io build-time compromise (audit
any vendored `build.rs`), and `MCPHub Desktop` is an installed desktop
app (check the installed build ≤26.11.25, and any vendored copy for the
committed `src-tauri/updater/mcphub.key`).

## 3 — Safe package, dangerous usage (check the call site, not the version)

| Package | Dangerous usage | Safe shape |
|---|---|---|
| `lodash` | `.merge(target, req.body)` / `_.template(userInput)` | allowlist-pick before merge; templates are static strings with data params |
| `qs` | `allowPrototypes: true` | default false — never enable for user input |
| `serialize-javascript` | serializing user-controlled objects into `<script>` | it escapes for a reason — never `isJSON`+HTML combo on user data; prefer JSON in data attributes |
| `axios` | `validateStatus: () => true` swallowing errors on auth paths | explicit status handling |
| `handlebars`/`ejs` | `compile(userInput)`, `render(userInput)` | compile first-party templates only |
| `child_process`-wrappers (`execa` et al.) | `execa(userString)` shell mode | array args, `shell: false` |

These belong in findings only when user input reaches the dangerous call —
trace with the source→sink rules of `../../injection-flaws/SKILL.md`.

## 4 — Vendored / bundled copies: invisible to every manifest scanner

Committed `public/`, `static/`, `vendor/`, `dist/` assets and copied-in
library files carry their own version banners — read them:

```bash
rg -n -i "jQuery (JavaScript Library )?v?[123]\.|jquery\.com" public/ static/ vendor/ dist/ 2>/dev/null | head
rg -n -i "moment\.js\s+(version\s+)?2\.[0-9]|AngularJS v1\.|bootstrap v[345]" public/ static/ vendor/ 2>/dev/null | head
find . -name '*.min.js' -not -path './node_modules/*' -not -path './.git/*' | head -10   # every one needs a version verdict
```

Known vendored-library thresholds (banner → finding):
- jQuery `<3.5.0` → **High** (prototype pollution CVE-2019-11358, XSS CVE-2020-11022/11023; `<1.9.0` older selector XSS CVE-2012-6708)
- moment `<2.29.4` → Medium (ReDoS CVE-2022-31129 path traversal CVE-2022-24785… `<2.29.2` for the traversal)
- AngularJS 1.x any → Medium (expression sandbox removed in 1.8 — never bind user input)
- Bootstrap `<3.4.1`/`<4.3.1` → Medium (XSS CVE-2019-8331)

Also check `Dockerfile` `FROM` images bundling system libs (covered in
`../../container-iac-security/SKILL.md`) and lockfile-free installs
(Step 2 — the resolution risk applies to every dep here).

## Reporting

Report section "Dependency risk beyond CVEs": dead/unfixable list (with
usage verdict), compromised-version matches (with rotate-credentials
action), dangerous-usage call sites (with the source→sink trace), vendored
copies (with banner versions). Each row: package@version, class (1–4),
severity, fix. The summary must answer the user's real question: *"the main
code is clean — what do the packages bring in?"*
