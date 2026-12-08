# 03 — Web frontend rules (OWASP ASVS 5.0, OWASP Top 10)

> Open this file when the intake includes a **web frontend** (React, Next.js, Vue/Nuxt, Angular, Svelte, plain HTML, or other) or any server-rendered HTML.
> Rules tagged `· Next.js/SSR` apply to server-rendering frameworks (Next.js, Nuxt, SvelteKit, Remix, Angular SSR).
> For web PQC (what browsers already do, what NOT to do in JS), open `07-pqc.md` §PQC-WEB.

---

## FE-XSS — Cross-site scripting

#### FE-XSS-01 · MUST
**Rule:** Rely on the framework's auto-escaping. Raw HTML sinks (`dangerouslySetInnerHTML`, `v-html`, `[innerHTML]`, `bypassSecurityTrust*`, `{@html}`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`) may receive only content sanitized with **DOMPurify** (or the framework sanitizer) with a strict config.
**Why:** Raw sinks are the main XSS vector in modern SPAs.
**Verify:** `grep -RnE "dangerouslySetInnerHTML|v-html|innerHTML|bypassSecurityTrust|insertAdjacentHTML|document\.write|\{@html" src/` — every hit wraps `DOMPurify.sanitize(...)` or sanitized server output. Semgrep XSS rules are clean.
**Ref:** ASVS 5.0 V1 (Encoding and Sanitization); OWASP Top 10 2021 A03; CWE-79

#### FE-XSS-02 · SHOULD
**Rule:** Enforce **Trusted Types** (`Content-Security-Policy: require-trusted-types-for 'script'; trusted-types <policy names>`) and route the remaining sinks through named policies that sanitize. Roll out with report-only first. (Where browsers don't support Trusted Types, the CSP directive is ignored. Keep FE-XSS-01 regardless.)
**Why:** It makes DOM-XSS sinks fail closed.
**Verify:** The CSP header includes `require-trusted-types-for 'script'`; the console shows no violations in an E2E run; there are report-only violation reports during rollout.
**Ref:** W3C Trusted Types; ASVS 5.0 V3 (Web Frontend Security); CWE-79

#### FE-XSS-03 · MUST
**Rule:** Validate user-supplied URLs before putting them in `href`, `src`, `action`, `formaction`, or `window.location`. Allow only `https:` (plus `mailto:` / `tel:` if needed). Block `javascript:`, `data:`, and `vbscript:`.
**Why:** `javascript:` URLs bypass HTML escaping.
**Verify:** A unit test feeds `javascript:alert(1)` to the link component; it renders inert or is rejected.
**Ref:** CWE-79; CWE-83

#### FE-XSS-04 · MUST
**Rule:** Don't use `eval`, `new Function`, string `setTimeout`/`setInterval`, or dynamic `import()` of user-controlled URLs.
**Why:** These are direct code-execution sinks, and they block a strict CSP.
**Verify:** ESLint `no-eval`, `no-implied-eval`, `no-new-func` are set to `error` and pass.
**Ref:** CWE-95

#### FE-XSS-05 · MUST
**Rule:** Never compile user input as a template on the client (Angular template strings, Vue `template:` from data, Handlebars or Mustache built from user input).
**Why:** Client-side template injection leads to XSS.
**Verify:** Code review; grep for runtime template compilation.
**Ref:** CWE-1336

---

## FE-CSP — Content Security Policy

#### FE-CSP-01 · MUST
**Rule:** Deploy a **strict CSP** based on nonces or hashes: `script-src 'nonce-{random}' 'strict-dynamic' https: 'unsafe-inline'` (the `https:` and `'unsafe-inline'` are only fallbacks for old browsers; modern browsers ignore them when a nonce is present). Generate a fresh nonce (128 bits or more) per response. For static sites, use hashes.
**Why:** CSP is the main mitigation when XSS slips through.
**Verify:** `curl -sI` shows the CSP; two requests show different nonces; Google CSP Evaluator reports no High findings.
**Ref:** W3C CSP Level 3; ASVS 5.0 V3; CWE-1021

#### FE-CSP-02 · MUST
**Rule:** Include `object-src 'none'; base-uri 'none'` (or `'self'`), and `form-action 'self'` (plus explicit allowed targets).
**Why:** It closes plugin, `<base>`-hijack, and form-exfiltration bypasses.
**Verify:** The CSP header contains these directives.
**Ref:** W3C CSP Level 3; ASVS 5.0 V3

#### FE-CSP-03 · MUST
**Rule:** Include `frame-ancestors 'none'` (or an explicit allowlist) in the CSP.
**Why:** Clickjacking protection (see FE-CLICK-01).
**Verify:** The CSP header contains `frame-ancestors`.
**Ref:** ASVS 5.0 V3; CWE-1021

#### FE-CSP-04 · SHOULD
**Rule:** Roll out CSP changes with `Content-Security-Policy-Report-Only` and a reporting endpoint (`report-to` + `Reporting-Endpoints`) before enforcing, and keep reporting on in enforce mode.
**Why:** You find breakage and real attacks without outages.
**Verify:** The reporting endpoint receives reports; a dashboard exists; the E2E suite runs against the **production build** with the CSP enforced and records zero violations.
**Ref:** W3C Reporting API; ASVS 5.0 V3

#### FE-CSP-05 · MUST
**Rule:** No `'unsafe-eval'`. No `'unsafe-inline'` without a nonce or hash (a nonce makes browsers ignore it). No wildcard `*`, and no broad CDN hosts in `script-src`.
**Why:** These turn CSP into a no-op.
**Verify:** CSP Evaluator; a grep of the header config.
**Ref:** W3C CSP Level 3; CWE-1021

---

## FE-CSRF — Cross-site request forgery

#### FE-CSRF-01 · MUST
**Rule:** For cookie-authenticated state-changing requests, use `SameSite=Lax` or `Strict` cookies **and** a server-checked anti-CSRF token (synchronizer token or signed double-submit), or require a custom header (for example `X-Requested-With`) plus a strict CORS policy for JSON APIs.
**Why:** SameSite alone has gaps (same-site subdomains, the Lax top-level GET window, older clients).
**Verify:** A cross-origin form POST without a token is rejected with 403.
**Ref:** ASVS 5.0 V3; OWASP CSRF Prevention Cheat Sheet; CWE-352

#### FE-CSRF-02 · MUST
**Rule:** Never change state on `GET`, `HEAD`, or `OPTIONS`.
**Why:** Safe methods are prefetched, cached, and not CSRF-protected.
**Verify:** Route review: every mutation uses POST, PUT, PATCH, or DELETE.
**Ref:** RFC 9110 §9.2.1; CWE-352

#### FE-CSRF-03 · SHOULD
**Rule:** Check `Origin` (falling back to `Referer`) and/or the Fetch Metadata headers (`Sec-Fetch-Site`) on the server for state-changing requests. Reject `cross-site` unless the endpoint is explicitly cross-site.
**Why:** It adds a cheap second CSRF layer and blocks cross-site leaks.
**Verify:** A request with `Sec-Fetch-Site: cross-site` to a mutation endpoint gets 403.
**Ref:** W3C Fetch Metadata; ASVS 5.0 V3

---

## FE-CLICK — Clickjacking

#### FE-CLICK-01 · MUST
**Rule:** Send CSP `frame-ancestors` (FE-CSP-03) **and** `X-Frame-Options: DENY` (or `SAMEORIGIN`) for older clients.
**Why:** It stops UI-redress attacks.
**Verify:** `curl -sI` shows both; embedding the page in an iframe from another origin fails.
**Ref:** ASVS 5.0 V3; CWE-1021

---

## FE-CORS — Cross-origin resource sharing

#### FE-CORS-01 · MUST
**Rule:** CORS uses an explicit allowlist of origins. Never reflect the request `Origin` without checking it. Never use `Access-Control-Allow-Origin: *` together with credentials. Never allow the `null` origin. Send `Vary: Origin`.
**Why:** A misconfigured CORS policy lets any site read authenticated responses.
**Verify:** `curl -H "Origin: https://evil.example" -I` returns no ACAO for that origin; the same with `Origin: null`.
**Ref:** ASVS 5.0 V3; CWE-942

#### FE-CORS-02 · SHOULD
**Rule:** Limit `Access-Control-Allow-Methods` and `-Headers` to what is needed, and set `Access-Control-Max-Age` reasonably (≤ 7200 s).
**Why:** It reduces the attack surface and stale preflight caching.
**Verify:** Preflight response review.
**Ref:** CWE-942

---

## FE-SRI — Subresource integrity

#### FE-SRI-01 · MUST
**Rule:** Every script or stylesheet loaded from a third-party origin carries `integrity="sha384-..."` and `crossorigin="anonymous"`, with versions pinned.
**Why:** A compromised CDN would otherwise execute in your origin.
**Verify:** An HTML scan shows every external `<script src>` and `<link rel=stylesheet>` has `integrity`.
**Ref:** W3C SRI; ASVS 5.0 V3; CWE-829, CWE-353

#### FE-SRI-02 · SHOULD
**Rule:** Self-host third-party static libraries where licensing allows, instead of loading them from public CDNs.
**Why:** It removes a supply-chain and privacy dependency.
**Verify:** Asset inventory.
**Ref:** CWE-829

---

## FE-COOKIE — Cookies

#### FE-COOKIE-01 · MUST
**Rule:** Session and auth cookies are `Secure; HttpOnly; SameSite=Lax` (or `Strict`), with `Path=/` and the shortest reasonable `Max-Age`.
**Why:** It blocks JS theft, cleartext leakage, and most CSRF.
**Verify:** DevTools → Application → Cookies, or a `Set-Cookie` header review.
**Ref:** ASVS 5.0 V3, V7; RFC 6265bis; CWE-614, CWE-1004

#### FE-COOKIE-02 · MUST
**Rule:** Use the `__Host-` prefix for session cookies (requires `Secure`, `Path=/`, and no `Domain`).
**Why:** It stops subdomain cookie injection or tossing and scope widening.
**Verify:** The `Set-Cookie` name starts with `__Host-`.
**Ref:** RFC 6265bis §4.1.3; ASVS 5.0 V3

#### FE-COOKIE-03 · MUST
**Rule:** Don't set the `Domain` attribute on auth cookies unless cross-subdomain SSO needs it (then document the risk). Never store sensitive data in non-HttpOnly cookies.
**Why:** It limits exposure to sibling subdomains.
**Verify:** Cookie review.
**Ref:** CWE-1275; ASVS 5.0 V3

---

## FE-TOKEN — Token handling in the browser

#### FE-TOKEN-01 · MUST
**Rule:** Don't store access, refresh, or ID tokens in `localStorage`, `sessionStorage`, or IndexedDB. Prefer a **backend-for-frontend (BFF)** that keeps tokens on the server and gives the browser an HttpOnly session cookie.
**Why:** Any XSS can read Web Storage.
**Verify:** `grep -RnE "localStorage|sessionStorage" src/` shows no token storage; DevTools storage holds no JWTs.
**Ref:** ASVS 5.0 V3; IETF draft-ietf-oauth-browser-based-apps; CWE-922

#### FE-TOKEN-02 · MUST
**Rule:** Never put tokens, session IDs, or secrets in URLs (query string or fragment), except the short-lived OAuth `code` and `state`.
**Why:** URLs leak via Referer, logs, history, and analytics.
**Verify:** Proxy capture of the flows; `Referrer-Policy` is set (FE-HDR-01).
**Ref:** CWE-598; RFC 9700

#### FE-TOKEN-03 · SHOULD
**Rule:** If a pure SPA must hold tokens, keep the access token in memory only (short TTL, 15 min or less), use a refresh token rotated with reuse detection, or sender-constrained tokens (DPoP, RFC 9449).
**Why:** It reduces the theft window.
**Verify:** Auth library config; token TTLs.
**Ref:** RFC 9449; RFC 9700; ASVS 5.0 V10

---

## FE-AUTH — Browser authentication flows

#### FE-AUTH-01 · MUST
**Rule:** Use OAuth 2.0 / OIDC in browsers with Authorization Code + PKCE (S256), `state`, and `nonce`. No implicit flow and no ROPC grant.
**Why:** The implicit and password grants are deprecated in the OAuth security BCP.
**Verify:** The auth request has `response_type=code` and `code_challenge_method=S256`.
**Ref:** RFC 9700; RFC 7636; ASVS 5.0 V10

#### FE-AUTH-02 · MUST
**Rule:** Logout invalidates the server session and refresh tokens, clears client state (memory, caches, service-worker caches), and calls IdP end-session where applicable.
**Why:** A client-only logout leaves usable sessions behind.
**Verify:** After logout, replaying the old cookie or token gets 401.
**Ref:** ASVS 5.0 V7; CWE-613

#### FE-AUTH-03 · SHOULD
**Rule:** Offer passkeys (WebAuthn) using `navigator.credentials.create/get`, with server-side verification through a maintained library (SimpleWebAuthn, py_webauthn, webauthn4j, go-webauthn, Fido2NetLib). Set `userVerification: "preferred"` or `"required"` per the risk level.
**Why:** Phishing-resistant authentication.
**Verify:** E2E passkey registration and login; the server verifies the challenge, origin, rpId, and signature counter.
**Ref:** W3C WebAuthn L3; ASVS 5.0 V6; NIST SP 800-63B-4

#### FE-AUTH-04 · MUST
**Rule:** UI-level gating (hidden buttons, disabled fields, client-side route guards, role flags in frontend state) is only UX, never authorization. Every action in admin dashboards and back-office tools is enforced by the API per role and per object (API-AUTHZ-01..03).
**Why:** Attackers call the API directly, and anything the client hides it can still request.
**Verify:** With a low-privilege session, replay each admin API call captured from a high-privilege session (curl or an intercepting proxy); every call returns 403. The route-policy test (API-AUTHZ-07) covers admin routes.
**Ref:** OWASP API Top 10 2023 API5; ASVS 5.0 V8; CWE-602

---

## FE-DOM — DOM-based issues

#### FE-DOM-01 · MUST
**Rule:** In `message` event handlers, check `event.origin` against an exact allowlist and validate `event.data`. In `postMessage`, always pass an explicit `targetOrigin` (never `"*"` for sensitive data).
**Why:** Without these checks, any window can talk to your app.
**Verify:** `grep -Rn "addEventListener('message'" src/` — every handler checks the origin; `grep -Rn "postMessage(.*'\*'"` has 0 sensitive hits.
**Ref:** CWE-346; ASVS 5.0 V3

#### FE-DOM-02 · MUST
**Rule:** Prevent prototype pollution: don't deep-merge or assign user JSON into objects without filtering `__proto__`, `constructor`, and `prototype`. Use `Object.create(null)` or `Map` for dictionaries. Keep libraries (lodash and similar) patched.
**Why:** Prototype pollution leads to XSS or logic bypass (and RCE on Node).
**Verify:** Semgrep prototype-pollution rules; a unit test with a `{"__proto__":{"isAdmin":true}}` payload.
**Ref:** CWE-1321

#### FE-DOM-03 · SHOULD
**Rule:** Avoid DOM clobbering: don't read globals that user-supplied `id`/`name` attributes could shadow, and sanitize with DOMPurify `SANITIZE_NAMED_PROPS` where user HTML is allowed.
**Why:** Clobbered globals can redirect script logic.
**Verify:** `grep -rnE "window\.[a-zA-Z_]+\s*(\|\||&&|\?)|document\.[a-zA-Z_]+\s*(\|\||&&)" src/` — no security decisions read globals that page HTML could define; DOMPurify config includes `SANITIZE_NAMED_PROPS` where user HTML is rendered.
**Ref:** CWE-79

#### FE-DOM-04 · MUST
**Rule:** Treat `location.hash`, `location.search`, `document.referrer`, `window.name`, and `localStorage` as untrusted sources. Never pass them to sinks without validation or encoding.
**Why:** These are the classic DOM-XSS sources.
**Verify:** SAST (CodeQL `js/xss-through-dom`) is clean.
**Ref:** CWE-79

---

## FE-3P — Third-party scripts and embeds

#### FE-3P-01 · MUST
**Rule:** Keep an inventory of every third-party script (analytics, chat, ads, tag managers): its owner, purpose, and data access. Load them through the strict CSP. Restrict who can publish to tag managers.
**Why:** Third-party scripts run with full access to your origin (Magecart attacks).
**Verify:** The inventory table; the tag-manager access list; PCI DSS 4.0 Req 6.4.3 script authorization for payment pages.
**Ref:** PCI DSS 4.0 Req 6.4.3, 11.6.1; CWE-829

#### FE-3P-02 · SHOULD
**Rule:** Put untrusted or third-party embeds in `<iframe sandbox="allow-scripts ...">` with minimal permissions and a separate origin.
**Why:** It isolates them from your DOM and cookies.
**Verify:** Iframe attribute review.
**Ref:** HTML Living Standard (sandbox); CWE-829

#### FE-3P-03 · SHOULD
**Rule:** Send `Permissions-Policy` that disables unused powerful features (`camera=(), microphone=(), geolocation=(), payment=(), usb=()` and so on), and delegate to iframes explicitly with `allow=`.
**Why:** It limits what injected or embedded code can use.
**Verify:** The header is present.
**Ref:** W3C Permissions Policy; ASVS 5.0 V3

---

## FE-REDIR — Open redirects

#### FE-REDIR-01 · MUST
**Rule:** Redirect parameters (`next`, `returnUrl`, `redirect_uri`) accept only relative paths or an exact allowlist of hosts. Reject `//evil.com`, `/\evil.com`, `https:evil.com`, and encoded variants.
**Why:** Open redirects power phishing and OAuth token theft.
**Verify:** Unit tests with bypass payloads; they are all rejected.
**Ref:** CWE-601; ASVS 5.0 V3

---

## FE-HDR — Security response headers

#### FE-HDR-01 · MUST
**Rule:** Every HTML response sends: `Strict-Transport-Security: max-age=63072000; includeSubDomains` (add `preload` only once the readiness conditions in SRV-TLS-03 are met), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin` (or `no-referrer`), `Permissions-Policy` (FE-3P-03), `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin` (or `same-site`), the CSP (FE-CSP-*), and `Cache-Control: no-store` on authenticated pages.
**Why:** These are cheap and broad browser-side protections.
**Verify:** An automated test (integration or E2E, run in CI) asserts the header set on the API, the HTML app, static assets, and error pages; spot-check with `curl -sI https://<host>/` or the ZAP baseline report.
**Ref:** OWASP Secure Headers Project; ASVS 5.0 V3; CWE-693

---

## FE-NEXT — Next.js and SSR frameworks

#### FE-NEXT-01 · MUST · Next.js/SSR
**Rule:** Treat every **Server Action** and route handler (and Nuxt server route, SvelteKit form action, Remix action) as a **public HTTP endpoint**. Each one authenticates, authorizes the specific object (BOLA), validates its input with a schema, and rate-limits.
**Why:** Server actions can be called directly with crafted requests. Hiding the UI doesn't protect them.
**Verify:** Every `"use server"` function starts with an auth plus validation call; a direct POST with another user's ID is rejected.
**Ref:** OWASP API Top 10 2023 API1, API5; ASVS 5.0 V8

#### FE-NEXT-02 · MUST · Next.js/SSR
**Rule:** Only non-secret values use the client-exposed prefixes (`NEXT_PUBLIC_`, `VITE_`, `NUXT_PUBLIC_`, `PUBLIC_`, `REACT_APP_`). Mark server-only modules with `import "server-only"`. Never pass secrets or full DB records as props to Client Components.
**Why:** Prefixed variables and serialized props are shipped to every browser.
**Verify:** `grep -RnE "NEXT_PUBLIC_|VITE_|NUXT_PUBLIC_|REACT_APP_" .env* src/` shows only public values; scan the build output (`.next/static`, `dist/`) with gitleaks.
**Ref:** CWE-200; CWE-798; ASVS 5.0 V14

#### FE-NEXT-03 · MUST · Next.js/SSR
**Rule:** Middleware or edge middleware must not be the only authorization layer. Repeat the checks in the data-access layer and route handlers. Keep Next.js patched (for example, CVE-2025-29927 allowed bypassing middleware through the `x-middleware-subrequest` header; it was fixed in 12.3.5, 13.5.9, 14.2.25, and 15.2.3).
**Why:** Middleware bypasses have happened, and defense in depth at the data layer prevents a full compromise.
**Verify:** The Next.js version is at or above the patched version for its line; data-access functions check the session themselves.
**Ref:** CVE-2025-29927 (GHSA-f82v-jwr5-mffw); ASVS 5.0 V8; CWE-285

#### FE-NEXT-04 · MUST · Next.js/SSR
**Rule:** When serializing data into HTML (`<script>` JSON state, `__NEXT_DATA__`, hydration payloads), use framework mechanisms or escape `<`, `>`, `&`, and U+2028/U+2029 in the JSON. Serialize only the fields the page needs (DTOs, React `taintObjectReference` / `taintUniqueValue` where available).
**Why:** It prevents XSS through state injection and over-exposure of data.
**Verify:** A page source review shows no secrets or internal fields; a test with a `</script>` payload in user data renders safely.
**Ref:** CWE-79; CWE-200; OWASP API Top 10 2023 API3

#### FE-NEXT-05 · MUST · Next.js/SSR
**Rule:** Restrict image and remote fetch proxies (`next/image` `images.remotePatterns`, Nuxt Image domains) to an explicit host allowlist. Never allow `**` wildcards for hostnames.
**Why:** Open image optimizers are SSRF and cost-abuse vectors.
**Verify:** `next.config.*` review; `/_next/image?url=http://169.254.169.254/` is rejected.
**Ref:** CWE-918; OWASP API Top 10 2023 API7

#### FE-NEXT-06 · SHOULD · Next.js/SSR
**Rule:** Set the security headers and nonce-based CSP in the framework (Next.js middleware nonce pattern, or `headers()` in `next.config`) so that SSR output and static assets are covered consistently. Disable `x-powered-by` (`poweredByHeader: false`).
**Why:** A consistent header policy that leaks no version information.
**Verify:** `curl -sI` on an SSR page, a static asset, and the 404 page.
**Ref:** ASVS 5.0 V3; CWE-200

---

## FE-BUILD — Build and bundle hygiene

#### FE-BUILD-01 · SHOULD
**Rule:** Don't serve public source maps in production. Either don't generate them, or upload them privately to the error tracker (for example `productionBrowserSourceMaps: false`, `build.sourcemap: false`, or upload then delete). As a safety net, the proxy returns 404 for `*.map` (SRV-PROXY-06).
**Why:** Source maps expose source code, comments, and sometimes secrets.
**Verify:** `curl -I https://<host>/<bundle>.js.map` returns 404.
**Ref:** CWE-540

#### FE-BUILD-02 · MUST
**Rule:** Scan the production build output for secrets and internal URLs before deploying (gitleaks on `dist/`, `.next/`, or `build/`).
**Why:** Bundlers inline environment variables you didn't intend to expose.
**Verify:** A CI step runs `gitleaks detect --no-git -s <build_dir>` and passes.
**Ref:** CWE-798

#### FE-BUILD-03 · MUST
**Rule:** Run SCA on frontend dependencies (`npm audit --omit=dev --audit-level=high`, or OSV-Scanner) per XC-SUP-02, including dev tooling that runs in CI.
**Why:** Frontend dependency trees are huge and frequently compromised.
**Verify:** CI job.
**Ref:** OWASP Top 10 2021 A06; CWE-1395

#### FE-BUILD-04 · SHOULD · SPA
**Rule:** Serve SPA assets with cache headers that match their naming: content-hashed files (for example `/assets/app-<hash>.js`) get `Cache-Control: public, max-age=31536000, immutable`; the HTML entry point (`index.html`) and service-worker scripts get `Cache-Control: no-cache`, so security fixes, CSP changes, and new asset hashes reach users immediately.
**Why:** A long-cached `index.html` keeps users on old, possibly vulnerable code and old security headers.
**Verify:** `curl -sI https://<host>/` shows `no-cache`; `curl -sI https://<host>/assets/<hashed-file>` shows `immutable`.
**Ref:** RFC 9111 (HTTP Caching); ASVS 5.0 V3

#### FE-BUILD-05 · MUST · SPA
**Rule:** SPA fallback routing (`try_files $uri /index.html`, rewrite rules, or the host's SPA mode) serves `index.html` only for application routes inside the build directory. Missing asset and API paths return 404, not `index.html`. The document root is the build output only, never the repo or project root, and no `alias` or rewrite can reach files outside it.
**Why:** Over-broad fallbacks hide missing files and confuse caches, and a wrong document root exposes source code, `.env`, or `.git`.
**Verify:** `curl -s -o /dev/null -w "%{http_code}" https://<host>/assets/does-not-exist.js` returns 404; `/.env`, `/.git/config`, `/package.json`, and `/src/` return 404; path-traversal attempts return 400 or 404.
**Ref:** CWE-22; CWE-552; ASVS 5.0 V13

#### FE-BUILD-06 · MUST
**Rule:** For every frontend and mobile JS build, list each environment variable exposed to the client (`VITE_*`, `REACT_APP_*`, `NEXT_PUBLIC_*`, `NUXT_PUBLIC_*`, `PUBLIC_*`, `EXPO_PUBLIC_*`, and any bundler `define` replacement) and confirm each is public by nature (API base URL, store links, publishable keys). Record the list as evidence in the coverage matrix.
**Why:** Bundlers inline these values into code anyone can download, so one secret in the list is a leak.
**Verify:** `grep -rhoE "(VITE|REACT_APP|NEXT_PUBLIC|NUXT_PUBLIC|PUBLIC|EXPO_PUBLIC)_[A-Z0-9_]+" src/ app/ .env* | sort -u` matches the reviewed list; the FE-BUILD-02 scan of the build output is clean.
**Ref:** CWE-200; CWE-798; ASVS 5.0 V14

#### FE-BUILD-07 · MUST
**Rule:** Production builds exclude development tooling: state and query devtools panels, mock servers and mock service workers, debug routes and feature-flag override screens, and `console.*` calls that print data (strip them in the bundler, for example esbuild `drop: ['console', 'debugger']` or a terser option).
**Why:** Dev tooling exposes internal state, tokens, and hidden functions to anyone with the page open.
**Verify:** Grep the production build output for devtools package names, mock-handler code, and `console.log`; the browser console on production shows no data logging.
**Ref:** CWE-489; CWE-532; ASVS 5.0 V13
