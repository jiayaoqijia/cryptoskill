# Pattern Library — go-security

Sink -> dangerous / safe twins for every step in SKILL.md. The safe column
is the falsifier: a census hit on it is the precision half of the test, not
a false positive.

| Class | Dangerous | Safe (falsifier) | Notes |
|---|---|---|---|
| SQL — database/sql | `q := fmt.Sprintf("SELECT ... '%s'", name); db.Query(q)` | `db.Query("SELECT ... WHERE name = ?", name)` | value spliced into SQL text vs bound as arg |
| SQL — call site | `db.Query(base + c.Query("sort"))` | fixed `q` constant + bound args | concat at the call site |
| SQL — sqlx | `db.Queryx(fmt.Sprintf("... %s", c.Param("id")))` | `db.Get(&row, "... WHERE id = $1", id)` | sqlx binds like database/sql |
| SQL — sqlx named | `db.NamedExec("INSERT ... " + c.Query("sort"), m)` | `NamedQuery` with a fixed string + map | named binds are safe only with a fixed query text |
| SQL — GORM | `db.Raw(fmt.Sprintf("SELECT ... '%s'", tenant))` | `db.Raw("SELECT ... WHERE tenant_id = ?", tenant)` | Raw boundary passes the string through |
| SQL — ORDER BY | Sprintf of the sort column | `validSort[sort]` allowlist map | ORDER BY cannot be bound |
| XSS — cast | `template.HTML(r.Body)` / field typed `template.HTML` | plain string; `{{ .Body }}` in the template | autoescape is ON by default; the cast opts out |
| XSS — attr/js | `template.HTMLAttr(v)` / `template.JS(v)` / `template.JSStr(v)` | plain strings in the right template context | one context per cast type |
| XSS — URL | `template.URL(userLink)` | plain string into `href` (context filter) or scheme allowlist | `javascript:` / `data:` survive the cast |
| XSS — no escape | import `"text/template"` + Execute to an HTTP response | import `"html/template"` | text/template has no autoescaping |
| XSS — template name | `c.HTML(200, c.Param("page"), data)` | fixed template name map | user picks any parsed template |
| Command | `exec.Command("sh", "-c", fmt.Sprintf("... %s", src))` | `exec.Command("libreoffice", "--headless", src)` | shell re-parses vs argv array |
| Command — built argv | `exec.Command(fmt.Sprintf("bin %s", x))` | separate argv elements | Sprintf-built element = one string |
| Traversal | `p := filepath.Join("data", c.Param("name")); http.ServeFile(w, r, p)` / `os.Open(p)` | `filepath.Clean("/"+name)` + `strings.HasPrefix(full, "data/")` | Join cleans the result only; absolute arg replaces prefix |
| Traversal — ServeContent | `http.ServeContent(w, r, name, modtime, f)` with tainted name | rooted-clean path | same class, different sink |
| Uploads | `os.Create(filepath.Join("uploads", header.Filename))` | `filepath.Base(header.Filename)` + extension allowlist | client controls the whole filename |
| SSRF | `http.NewRequest("GET", c.Query("url"), nil)` + default client | `url.Parse` + scheme/host allowlist + pinned client | default client follows redirects |
| SSRF — deferred | webhook URL stored at registration, fetched by a worker | revalidate scheme+host at FETCH time | DNS rebinding defeats registration checks |
| TLS | `http.Transport{TLSClientConfig: &tls.Config{InsecureSkipVerify: true}}` | `tls.Config{MinVersion: tls.VersionTLS12}` | find the transport, then its users |
| TLS — floor | `MinVersion: tls.VersionTLS10` / unset on old toolchains | explicit `VersionTLS12`+ | generic class: crypto-review TLS row |
| Authz — gin group | `admin := r.Group("/admin")` (no middleware arg) | `r.Group("/admin", SessionAuth(), RequireRole("admin"))` | per-group chains, no global one |
| Authz — chi order | route registered before `r.Use(auth)` | Use mounted before the route | chi middleware is positional |
| Authz — echo | handler missing its middleware arg | `e.GET("/x", h, middleware.JWT(...))` | per-route args |
| JWT | `jwt.Parse(token, keyFunc)` | `jwt.Parse(token, keyFunc, jwt.WithValidMethods([]string{"HS256"}))` | alg confusion; pin by name |
| JWT — claims | MapClaims used for authz without aud/iss/exp checks | `WithAudience`/`WithIssuer`/`WithExpiration` | trust only validated claims |
| Sessions | `sessions.NewCookieStore([]byte("literal-key"))` | `[]byte(os.Getenv("SESSION_KEY"))` | forgeable by anyone with repo read |
| Sessions — flags | `store.Options(sessions.Options{Path: "/", MaxAge: 86400})` | add `Secure: true, HttpOnly: true, SameSite` | pairs with XSS |
| Random | `"math/rand"` + `rand.Int63()` for tokens | `"crypto/rand"` + `rand.Read(buf)` | import line is the anchor |
| Reflection | `reflect.ValueOf(api).MethodByName(c.Param("action"))` | `map[string]func` dispatch table | every exported method becomes callable |
| Type confusion | `json.Unmarshal(body, &cfg)` where `cfg.Command` reaches exec | unmarshal into a request DTO; allowlist config fields | only the combination is the finding |

Cross-references: generic per-language rows live in
`../injection-flaws/references/frameworks.md` (Go + Gin/Echo/Fiber tables);
JWT confusion vocabulary in `../auth-review/SKILL.md` §JWT; keygen sizes in
`../crypto-review/SKILL.md` §1; hardcoded literals in
`../secrets-detection/SKILL.md`; go.mod CVEs in `../dependency-vulns/SKILL.md`.
