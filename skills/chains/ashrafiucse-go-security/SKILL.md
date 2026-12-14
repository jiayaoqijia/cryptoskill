---
name: go-security
description: Audits Golang web applications (Gin / Echo / chi / net/http stdlib) for Go-specific vulnerabilities — html/template escape-bypass casts (template.HTML/JS/URL/HTMLAttr) on user data, text/template rendered as HTML, Sprintf-built SQL into db.Query/Exec/sqlx/GORM Raw, exec.Command with sh -c wrapping, filepath.Join traversal into http.ServeFile/os.Open, SSRF via user URLs in http.NewRequest, InsecureSkipVerify transports, gin/chi middleware-chain authz gaps, golang-jwt parsing without ValidMethods, gorilla/sessions weak keys, math/rand tokens, user-controlled filenames to disk. Use when the repo has go.mod plus Go web handlers.
license: MIT
---

# Go Security

Go web apps (Gin / Echo / chi / net/http). The generic packs
(`../injection-flaws/SKILL.md`) own the language-agnostic rows; this skill
owns the Go framework semantics — what autoescaping, middleware groups,
parameter binding, and argv-array calls make SAFE, and which casts, groups,
and string-building defeat them. Go's defaults are unusually safe
(html/template autoescapes, database/sql binds, exec.Command takes an argv
array); nearly every Go web finding is a place where code opted OUT of a
safe default. That is the falsifier discipline for every hit below.

## Step 0 — Detect

```bash
rg --files -g 'go.mod' -g '*.go' | head -20
rg -n 'gin-gonic|labstack/echo|go-chi|gorilla/mux|gorilla/sessions|golang-jwt|jmoiron/sqlx|gorm.io/gorm' -g 'go.mod' -g 'go.sum' .
```

Record: web framework (Gin / Echo / chi / stdlib mux), DB layer
(database/sql, sqlx, GORM, sqlc), template engine — check the IMPORT
(`html/template` vs `text/template`), never the file extension —
session/token libraries, and the `go` directive (toolchain floor).

## Step 1 — Enumerate routing + middleware chain FIRST (route census)

Find main.go / router setup, middleware chain, and the template dir before
any sink grep — a hit's meaning depends on which group it is mounted in:

```bash
rg -n 'func main\(|gin\.New\(|gin\.Default\(|echo\.New\(|chi\.NewRouter\(|http\.NewServeMux\(|http\.Handle\(' -g '*.go' .
rg -n '\.(GET|POST|PUT|PATCH|DELETE|Handle|HandleFunc|Group|Route)\(|\.Use\(|\.With\(' -g '*.go' .
```

Build the auth-review table `route -> auth middleware -> ownership check`
(see `../auth-review/SKILL.md` §1) by reading every census row. Go-specific
shapes the census catches that greps-for-bugs miss:

- **gin route groups**: middleware is per-group — `r.Group("/admin")`
  without a middleware argument or `group.Use(...)` mount, while sibling
  groups carry `SessionAuth()`, is an unauthenticated admin surface
  (compare groups, don't assume a global chain — gin has none).
- **chi ordering**: `r.Use(auth)` only covers routes registered AFTER the
  Use line; any route above it is unguarded. chi middleware is positional,
  not declarative.
- **echo**: middleware are function arguments per-route or `e.Use` — a
  handler missing its middleware arg in an otherwise-guarded file.
- **net/http**: handlers wrapped manually — the census is `http.Handle`
  lines; check each wrapper actually wraps.
- census the non-HTTP entry points too (queue consumers, cron `func main`
  commands, webhook receivers) with the same table — same rule as
  auth-review §1.

## Step 2 — SQL injection (database/sql, sqlx, GORM)

```bash
rg -n -i 'fmt\.Sprintf\(\s*"(SELECT|INSERT|UPDATE|DELETE)' -g '*.go' .
rg -n -i '(Query|QueryRow|Queryx|QueryRowx|Exec|NamedExec|NamedQuery|Get|Select|Raw)\(\s*fmt\.Sprintf' -g '*.go' .
```

- String-built SQL into `db.Query/Exec/Queryx/Get/Select/NamedExec`, or
  GORM `.Raw(...)`/`.Exec(...)` with a Sprintf/concat-built string →
  **Critical**. The ORM protects only placeholder arguments; at the Raw
  boundary the whole string passes through.
- **Falsifier (the arg-array safe form):** `db.Query(q, id)` /
  `db.Query("... WHERE x = ?", v)` / `.Raw("... WHERE x = ?", v)` — the
  value is bound, never spliced into the SQL text. sqlx binds exactly like
  database/sql; only the interpolated-string form is the sink. A hit that
  only formats constants is noise.
- ORDER BY / column names cannot be bound — map them through a fixed
  allowlist (`validSort[sort]`), never Sprintf.
- Split construction: the Sprintf on one line, `db.Query(q)` on the next —
  the first grep (keyword literal) still catches it; for `base + req`
  concatenation run the call-site grep from `../injection-flaws/SKILL.md`
  (its `(query|execute)\(\s*\w+\s*\+` rule applies to Go sinks too), and
  see references/patterns.md for the concat twin shapes.
- Fix: placeholders `?`/`$1`/`:name`, sqlx `NamedQuery` with a map, GORM
  query-builder methods.

## Step 3 — XSS: html/template autoescapes BY DEFAULT — the bypass is the finding

```bash
rg -n 'template\.(HTML|HTMLAttr|HTMLString|JS|JSStr|JSString|JSEval|URL|URLFilter|AttrFilter|Srcset)' -g '*.go' .
rg -n '"text/template"' -g '*.go' .
```

- **`{{ .Body }}` in a template file is SAFE** (autoescape on) — that is
  the falsifier, not the finding. The finding is the Go-side cast:
  `template.HTML(userStr)` (HTML context), `template.HTMLAttr(...)` (attr
  context), `template.JS(...)`/`template.JSStr(...)` (script context),
  `template.URL(...)`/`URLFilter`/`AttrFilter` (URL/attr contexts) wrapping
  user data. Each type opts ONE value out of escaping for its context —
  `template.URL(userLink)` lets `javascript:`/`data:` survive an href.
- A struct FIELD typed `template.URL`/`template.HTML` is the same bypass —
  the cast moves into the type system (grep hits the field decl).
- **text/template has NO autoescaping** — imported under `"text/template"`
  and writing to an HTTP response (or `Content-Type: text/html`) is
  reflected/stored XSS. text/template for emails, CSV, config files is
  fine — verify the writer before reporting.
- Severity by privilege direction per `../injection-flaws/SKILL.md` (XSS
  table): unprivileged-authored content cast raw into a staff/moderation
  view = **Critical**; public reflection = High.
- Also check the template NAME: `c.HTML(200, c.Param("page"), data)` lets
  users pick any parsed template (injection-flaws frameworks.md Gin row).
- Fix: drop the cast (pass the plain string); for URLs validate the scheme
  before rendering; switch the import to html/template.

## Step 4 — OS command execution (os/exec)

```bash
rg -n 'exec\.Command\(' -g '*.go' .
rg -n 'exec\.Command\(\s*"(sh|bash)",\s*"-c"' -g '*.go' .
```

- `exec.Command("sh", "-c", userBuiltString)` — the shell re-parses the
  whole line, user input becomes command syntax → **Critical**. Same for
  `bash -c`. Sprintf/concat-built argv elements (a Sprintf-built binary
  name, `"range-" + id` argument splices — references/patterns.md) are
  the same family: option injection when the value crosses argv unquoted.
- **Falsifier (the argv-array safe twin):** `exec.Command(bin, arg1, arg2)`
  with user values as separate elements — no shell runs, so no re-parse;
  argument injection may remain (flag-shaped values) but not command
  injection. `sh -c` with all-constant pieces is at most a hygiene note.
- Fix: argv array; if a shell is genuinely required, quote with
  `shellescape`-style quoting AND allowlist the command name.

## Step 5 — Files: traversal + uploads

```bash
rg -n 'filepath\.Join\(|http\.ServeFile\(|http\.ServeContent\(|os\.Open\(|os\.Create\(|os\.ReadFile\(|os\.WriteFile\(' -g '*.go' .
rg -n 'filepath\.Join\([^,)]+,\s*(c\.(Param|Query|PostForm)|r\.URL\.Query|FormValue|header\.Filename|userInput)' -g '*.go' .
rg -n 'header\.Filename|\.Filename\b' -g '*.go' .
```

- The second grep is the tainted-join check: user input as a Join operand
  reaching `ServeFile`/`os.Open`/`os.Create` → **High**. `filepath.Join`
  cleans the RESULT — repeated `../` survives, and an absolute second
  argument REPLACES the prefix entirely. `http.ServeFile`'s own `..`
  rejection inspects `r.URL.Path`, not the name argument you pass.
- **Falsifier:** rooted Clean + prefix check —
  `filepath.Clean("/"+name)` then `strings.HasPrefix(full, "data/")`
  (or an allowlist) before any file call. Constant paths are noise.
- Uploads: `header.Filename` (client-controlled, includes directories and
  any extension) reaching `os.Create`/`os.WriteFile` without
  `filepath.Base` + extension allowlist → **High** (traversal + servable
  .html/.svg under the uploads origin). Extension-validation family:
  `../injection-flaws/SKILL.md` upload section; content-type sniffing is
  not an extension check.

## Step 6 — SSRF + outbound transports (TLS)

```bash
rg -n 'http\.NewRequest\(|http\.Get\(|http\.Post\(|http\.PostForm\(' -g '*.go' .
rg -n 'InsecureSkipVerify:\s*true|MinVersion:\s*tls\.(VersionSSL30|VersionTLS10|VersionTLS11)' -g '*.go' .
```

- URL (host or full) from a request param into `http.NewRequest` /
  `http.Get` / a shared client → **High** (Critical on cloud where the
  metadata IP is reachable). The default `http.Client` follows redirects —
  registration-time host checks alone are not a defense (DNS rebinding);
  revalidate scheme+host at fetch time, block private/link-local ranges.
- **Falsifier:** parsed URL + scheme/host allowlist + a pinned client, or
  a fully constant URL. Webhook delivery URLs count as user input
  (deferred/stored SSRF — injection-flaws SSRF section).
- `InsecureSkipVerify: true` in any `http.Transport{TLSClientConfig:...}`
  → **High** — MITM undetectable on every call through that transport
  (find the transport, then find who uses the client). The generic
  verify-off class is `../crypto-review/SKILL.md`'s TLS row (cite it);
  this grep adds the Go census. Weak `MinVersion` constants (or a
  `tls.Config{}` with no floor on old toolchains) → Medium; server-side
  TLS floors are config-hardening's row.

## Step 7 — Authn/authz: middleware census, JWT, sessions

Feed Step 1's census table here. Every route row with no auth middleware
and no in-handler check is a finding — **Critical** for admin/state
changing, High otherwise. Then the token/session specifics:

```bash
rg -n 'jwt\.Parse\(|ParseWithClaims\(|ValidMethods' -g '*.go' .
rg -n 'NewCookieStore\(|NewFileSystemStore\(|store\.Options\(|sessions\.Options' -g '*.go' .
```

- **JWT alg confusion (the golang-jwt form):** `jwt.Parse(token, keyFunc)`
  with NO `jwt.WithValidMethods(...)` option accepts every alg the library
  knows — an RS256 token verifies against the shared HMAC secret (public
  key as the HMAC key). Same class as auth-review §JWT's RS256→HS256
  confusion; pin the algorithm set by name. Claims trusted without
  audience/issuer/expiry validation compound it → **High**.
  **Falsifier:** parse carrying `jwt.WithValidMethods([]string{...})`.
- gorilla/sessions `NewCookieStore([]byte("literal"))` — hardcoded,
  committed, deployment-shared key: anyone with repo read forges session
  cookies → **Critical** (raw literals also feed
  `../secrets-detection/SKILL.md` — cite it). Key from env/KMS is the
  falsifier.
- `store.Options(sessions.Options{...})` without `Secure: true` and
  `HttpOnly: true` → Medium (cookie crosses plaintext hops; readable by
  scripts — pairs with Step 3 XSS).

## Step 8 — Crypto hygiene in Go

```bash
rg -n '"math/rand"|rand\.Intn?\(|rand\.Int63\(|rand\.Float64\(' -g '*.go' .
```

- math/rand for tokens/reset codes/session IDs/nonces → **High** —
  deterministic and seedable, never a CSPRNG. The import line
  (`"math/rand"`) is the grep anchor; `rand.Int63()`/`rand.Intn` on the
  token lines is the sink. **Falsifier:** `crypto/rand` (`rand.Read(buf)`)
  — check which import the file carries before reporting.
- Weak/hardcoded keys: generation-site sizes are
  `../crypto-review/SKILL.md` §1's keygen sweep (its grep already covers
  `rsa.GenerateKey(rand.Reader, bits)` — cite, don't duplicate); AES-GCM
  vs ECB mode selection and KDF choices are also crypto-review's rows.
  Here, only flag keys that are Go-source literals feeding
  session/token/signing stores (Step 7) — and cross-cite.

## Step 9 — Unsafe reflection + type-confusion-to-config

```bash
rg -n 'reflect\.(ValueOf|New|TypeOf)|MethodByName\(|\.Call\(' -g '*.go' .
rg -n 'json\.Unmarshal\(|json\.NewDecoder\(' -g '*.go' .
```

- `reflect.ValueOf(x).MethodByName(userStr)` (or `.FieldByName`) with a
  request-derived name → **High/Critical**: every exported method/field
  becomes an API surface, including helpers never meant to be routes.
  **Falsifier:** fixed dispatch map (`map[string]func`), switch statement,
  or an allowlist checked before the lookup.
- `json.Unmarshal(body, &cfg)` is a census, not a finding — triage WHERE
  the struct flows: user-settable fields reaching exec/query/path/config
  sinks are type-confusion-to-config (a request body that can rewrite
  `Command`, `SQL`, `File`, `Endpoint` fields). Trace the struct after
  the unmarshal; only the combination is the finding.

## Reporting

Per finding: `file:line`, the evidence excerpt, the abuse story, the fix,
and the falsifier — the near-miss condition ruled out and HOW (which safe
default was checked: placeholder binding, argv array, autoescape-on,
group middleware, ValidMethods, crypto/rand, rooted Clean). Tag with the
class names above. Dependency CVEs for the go.mod stack:
`../dependency-vulns/SKILL.md`; live CVE checks: `../cve-research/SKILL.md`.
Severity table per step; fixes are localized (bind, drop the cast, argv,
allowlist, group middleware, WithValidMethods, env key, crypto/rand).
