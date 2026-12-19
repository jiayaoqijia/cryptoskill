# Captcha solvers

A site can mix providers; resolve the provider **per action**, not per site.

Use `scripts/solver_client.py` as the single entry point. Before building a bot,
**ask the user which provider to use** — the 8-option picker protocol, question
template, and config shape live in `references/solver-choice.md`. Never silently
default to one provider.

**Giving the website + API key is enough**: `Solver.from_args(web, key)` (alias
`Solver.auto(web, key)`) maps known domains to a preset and probes unknown
endpoints automatically (see "Input: web + key" below).

## Provider matrix

| `solver_provider` | Dashboard | hCaptcha task | Turnstile task | reCAPTCHA v2 / v3 task | Key check |
| --- | --- | --- | --- | --- | --- |
| `hiraxgate` (default) | hxsolver-production.up.railway.app | `POST /hcaptcha` (sync) | `GET /turnstile` + `GET /result` | `POST /recaptcha` (sync; v3 → `type:"v3"` + `action`) | no balance endpoint |
| `2captcha` | 2captcha.com | `in.php` `method=hcaptcha` | `in.php` `method=turnstile` + `action` | `method=userrecaptcha`, `googlekey`; v3 → `version=v3` + `action` + `min_score` | `res.php` `action=getbalance` |
| `capsolver` | capsolver.com | `HCaptchaTaskProxyLess` | `AntiTurnstileTaskProxyLess` | `ReCaptchaV2TaskProxyLess` / `ReCaptchaV3TaskProxyLess` | `getBalance` |
| `capmonster` | capmonster.cloud | `HCaptchaTaskProxyless` | `TurnstileTaskProxyless` | `RecaptchaV2TaskProxyless` / `RecaptchaV3TaskProxyless` | `getBalance` |
| `anticaptcha` | anti-captcha.com | `HCaptchaTaskProxyless` | `TurnstileTaskProxyless` | `RecaptchaV2TaskProxyless` / `RecaptchaV3TaskProxyless` | `getBalance` |
| `yescaptcha` | yescaptcha.com | `HCaptchaTaskProxyless` | `TurnstileTaskProxyless` | `RecaptchaV2TaskProxyless` / `RecaptchaV3TaskProxyless` | `getBalance` |
| `custom` | endpoint user | task type per `solver_kind` | task type per `solver_kind` | task type per `solver_kind` | per `solver_kind` |
| `none` | — | local only (rotation/emoji) | tidak didukung | tidak didukung | — |

Task-API providers share one shape: `POST {api}/createTask` with
`{clientKey, task:{type, websiteURL, websiteKey, ...}}`, then
`POST {api}/getTaskResult {clientKey, taskId}` until `status == "ready"`.
Token is `solution.token` for hCaptcha/Turnstile and `solution.gRecaptchaResponse`
for reCAPTCHA (2Captcha returns a bare string from `res.php`).

Two provider-specific traps:

- **CapSolver** wants the Turnstile action inside `task.metadata.action`; the
  other task APIs take `task.action`. reCAPTCHA v3 is different: all task APIs
  (including CapSolver) take `pageAction` + optional `minScore` on `task`.
- **CapSolver with a bad key** answers `ERROR_INVALID_TASK_DATA` with
  `errorDescription: "clientKey is invalid"` — the payload is fine, the key is
  not. Read the description before rewriting the task.

## Input: web + key

| User says | Resolves to |
| --- | --- |
| `https://2captcha.com`, `2cap` | `2captcha` |
| `https://capsolver.com`, `caps` | `capsolver` |
| `https://capmonster.cloud`, `capmonster` | `capmonster` |
| `https://anti-captcha.com`, `anti` | `anticaptcha` |
| `https://yescaptcha.com`, `yes` | `yescaptcha` |
| `https://hxsolver-production.up.railway.app`, `hx`, `hxsolver`, `hiraxgate` | `hiraxgate` |
| any other domain / URL | `custom` + auto-probe |

```python
from solver_client import Solver
s = Solver.from_args("https://capsolver.com", "CAP-xxxxxxxx")   # auto() is an alias
```

Auto-probe for an unknown URL (free — sends malformed requests so no task is
created): `POST /createTask` with `task:{}` → `task` shape; `POST /in.php`
without sitekey → `2captcha` shape; `GET /turnstile` → `hiraxgate` shape. One
match wins; zero or multiple matches log a hint to set `solver_kind`
(`hiraxgate` / `2captcha` / `task`) manually. CLI: `--web URL --key KEY --kind task`.

## Using solver_client.py

```python
from solver_client import Solver, SolverError

s = Solver.from_config(cfg)          # solver_web / solver_provider / solver_api_key / solver_endpoint
# or explicitly:
s = Solver.from_args("https://capsolver.com", "CAP-xxxxxxxx")   # web + key saja
s = Solver("capsolver", "CAP-xxxxxxxx")                         # nama provider
tok = s.turnstile(sitekey, "https://site/ptc", action="ptc")
tok = s.hcaptcha(sitekey, "https://site/faucet")
tok = s.recaptcha(sitekey, "https://site/login")                 # reCAPTCHA v2
tok = s.recaptcha(sitekey, "https://site/login", action="login", version="v3", min_score=0.5)
print(s.check())                     # {'ok': True|False|None, 'balance': 12.3, ...}
```

If `cfg["solver_provider"] == "none"` the bot must skip the solver entirely
(`Solver.from_config` raises `SolverError` for that value on purpose).

Config block used by `from_config()`:

```json
{
  "solver_web": "https://capsolver.com",
  "solver_provider": "",
  "solver_api_key": "CAP-xxxxxxxx",
  "solver_endpoint": "",
  "solver_kind": "",
  "solver_action_in": ""
}
```

`solver_web` alone is enough: when `solver_provider` is empty, the provider is
resolved from the website (known domain → preset, unknown → `custom` endpoint).
`solver_endpoint` overrides the API base (e.g. a reseller mirror).

`from_config()` accepts a `prefix` argument, so a bot that already stored
`hcaptcha_api_key` can pass `prefix="hcaptcha"` and keep its old config.
`solver_kind` accepts `hiraxgate | 2captcha | task`; the old value `hxsolver`
is treated as an alias of `hiraxgate`.

CLI (handy before writing any bot code):

```bash
python3 scripts/solver_client.py --list
python3 scripts/solver_client.py --web https://capsolver.com --key CAP-xxx --check
python3 scripts/solver_client.py --web https://2captcha.com --key xxx --turnstile SITEKEY URL ptc
python3 scripts/solver_client.py --provider capsolver --key CAP-xxx --check
python3 scripts/solver_client.py --web https://capsolver.com --key CAP-xxx --recaptcha SITEKEY URL
python3 scripts/solver_client.py --web https://capsolver.com --key CAP-xxx --recaptcha SITEKEY URL login --version v3 --min-score 0.5
python3 scripts/solver_client.py --web https://my-solver.example.com --key xxx --kind task --check
```

`--key` can be replaced by env `SOLVER_API_KEY` so the key does not land in
shell history. `--provider` overrides `--web` (except `--provider custom`,
where `--web`/`--endpoint` is the base URL).

A key check against a dummy key should answer `ERROR_KEY_DOES_NOT_EXIST` /
`ERROR_WRONG_USER_KEY` — that means endpoint + payload shape are right.

## Adding a provider

1. Follows 2Captcha/CapSolver/CapMonster/Anti-Captcha/YesCaptcha shape → add one
   entry to `PRESETS` (label, site, kind, api, hcaptcha/turnstile/recaptcha_v2/
   recaptcha_v3 type names, `action_in`) and its domain to `DOMAIN_MAP`. Done.
2. Different shape → add a `_solve_<kind>` method plus a `PRESETS` entry with
   that kind. Implement: send task, poll, extract token, raise `SolverError`
   with the provider's error code (so `_fatal()` can stop on bad keys). If the
   kind is not one of `VALID_KINDS` (`hiraxgate`, `2captcha`, `task`), add it
   there too — never rename an existing kind for a new host (keep the HiraxGate
   kind as `hiraxgate`; `hxsolver` is only an alias).
3. Unknown/self-hosted endpoint → `solver_provider: "custom"` +
   `solver_endpoint` + `solver_kind` (`hiraxgate` / `2captcha` / `task`), or
   simply let `from_args(web, key)` probe it.

## HiraxGate / Hirax Solver (hCaptcha + reCAPTCHA + Turnstile)

Base: `https://hxsolver-production.up.railway.app` (OpenAPI: `GET /openapi.json`,
title "Hirax Solver" v2.2.0). This is the only HiraxGate base — never point the
client at any other host. The API *kind* stays `hiraxgate` (`hxsolver` is only an
alias).

Auth header: `X-API-Key: <user key>` — never hardcode; store in config.
No-auth requests answer `401 {"success":false,"error":"unauthorized"}` (GET
`/turnstile` answers `{"status":"error","error":"unauthorized"}`).

### hCaptcha

```http
POST /hcaptcha
{"sitekey": "...", "url": "https://SITE/faucet", "real": true}
→ 200 {"data": {"token": "P1_..."}}
```

### reCAPTCHA (sync)

```http
POST /recaptcha
{"sitekey": "...", "url": "https://SITE/login"}
→ 200 {"success": true, "data": {"token": "..."}}     # shape mirrors /hcaptcha

# v3: tambahkan type + action (pageAction dari grecaptcha.execute)
{"sitekey": "...", "url": "https://SITE/login", "type": "v3", "action": "login"}
```

Client: `Solver.recaptcha(sitekey, url, version="v2")` /
`hx.recaptcha(sitekey, url, action=..., version="v3")`. OpenAPI also lists
optional `proxy`, and `/solve` as a sync Turnstile variant (`action`, `cdata`,
`proxy`, `real`) — the standard path here is still async `/turnstile`.

### Turnstile (async)

```http
GET /turnstile?url=<page>&sitekey=<key>&action=<action>&real=0
→ 202 {"task_id": "..."}     (429 = busy, backoff 6-8s)

GET /result?id=<task_id>
→ 202 {"status":"process"}
→ 200 {"status":"success","value":"1.UB-..."}   # token
→ error value like "captcha_fail" / "timeout"
```

Rules learned the hard way:

- `action` must equal the widget's `action` prop in the site bundle (`action:"ptc"`, `action:"daily_bonus"`). A token solved without the action is accepted by the solver but rejected by the site as *Invalid or expired captcha*.
- `real` is an integer (`0` / `1`). `real=true` → HTTP 422. Prefer `real=0`; `real=1` failed repeatedly on limefaucet.
- `url` should be the page where the widget renders, not the API base.
- Turnstile tokens are single-use and short-lived: solve, start the action, then complete quickly. Solving before `view/start` is fine; keep total under ~2 minutes.
- Poll every 2s, hard timeout ~150s, then resubmit. Retry `429` and `captcha_fail` but cap attempts (6).

## reCAPTCHA v2 / v3

Detect the version in the site bundle: `grecaptcha.execute(SITEKEY, {action:"..."})`
is v3 (action is mandatory and must match what the site verifies);
`g-recaptcha` div / checkbox is v2. The token field on the site is usually
`g-recaptcha-response` / `recaptchaToken` / `captchaToken` — read the bundle,
same rule as Turnstile.

```python
tok = s.recaptcha(sitekey, page_url)                                  # v2
tok = s.recaptcha(sitekey, page_url, action="login", version="v3",
                  min_score=0.5)                                      # v3
```

Per-provider payloads (`solver_client.py` handles all of them):

| Provider | v2 | v3 | Extra fields |
| --- | --- | --- | --- |
| HiraxGate | `POST /recaptcha {sitekey,url}` | same + `type:"v3"`, `action` | — |
| 2Captcha | `method=userrecaptcha`, `googlekey`, `pageurl` | + `version=v3`, `action`, `min_score` | `googlekey` instead of `sitekey` |
| CapSolver | `ReCaptchaV2TaskProxyLess` | `ReCaptchaV3TaskProxyLess` | v3: `pageAction`, `minScore` (not `metadata`) |
| CapMonster | `RecaptchaV2TaskProxyless` | `RecaptchaV3TaskProxyless` | v3: `pageAction`, `minScore` |
| Anti-Captcha | `RecaptchaV2TaskProxyless` | `RecaptchaV3TaskProxyless` | v3: `pageAction`, `minScore` |
| YesCaptcha | `RecaptchaV2TaskProxyless` | `RecaptchaV3TaskProxyless` | v3: `pageAction`, `minScore` |

Token extraction: task APIs return `solution.gRecaptchaResponse` (handled by
`_extract`), 2Captcha returns a bare string, HiraxGate returns `data.token`.
Trap: CapSolver's `metadata.action` rule is for **Turnstile only**; reCAPTCHA v3
uses `pageAction` + `minScore` on the task itself. A v3 token minted without
the page's real `action` is rejected by the site even though the solver returned
a token. Verified here: HiraxGate `/recaptcha` shape (OpenAPI + 401 no-auth),
payload building for all providers via mock-server tests. Live solve with a real
key was not run in the skill repo — treat the first live solve as the proof.

## Rotation captcha (custom, limefaucet-style)

Flow:

```
GET  /api/faucet/rotation-captcha/status     → {blocked, locked_until}
POST /api/faucet/rotation-captcha/challenge  → {session_id, challenge:{image, crop:{x,y,radius}}, tolerance}
GET  /captcha-lime.jpg                       → base image (cached)
GET  <challenge.image>                       → square patch
POST /api/faucet/rotation-captcha/verify     → {session_id, angle} → {ok, token}
```

The patch is a circular cut-out of the base image at `crop`, rotated by an unknown angle. Solve locally:

1. Crop base at `(x*W, y*H)` with radius `radius*W` (plus 2px margin).
2. Resize both to `2A x 2A` grayscale, mask a circle at `0.86*A`.
3. Normalize contrast, then search angles 0–360 in 3° steps using `PIL.rotate(-angle)`; refine ±3° at 1° and 0.25°.
4. Best angle = canvas angle to submit (browser rotates clockwise with positive degrees; PIL `rotate(-a)` matches it).
5. On `{"error":"wrong","attempts_left":n}` retry a nearby angle or a new challenge; on `429` wait ~20s; on `expired` start over.

Ready-to-use implementation: `scripts/rotation_solver.py` (self-check: `python3 scripts/rotation_solver.py --selftest`).

**Sign convention.** The solver assumes the patch was produced by `PIL.rotate(+truth)`, so the returned angle is the value the site expects. If the site instead rotates the other way, you get a mirrored answer (`360 - truth`) for every attempt — that is not a solver bug, it is a convention flip. Detect it in one live attempt: if the first submission fails with `wrong` and the mirrored angle succeeds, negate the angle in your client (`angle = (360 - angle) % 360`) instead of editing the solver.

Cache the base image for the session; re-download if a challenge keeps failing.

## Emoji captcha (custom, gainltc-style)

`POST /captcha/generate` → challenge; `POST /captcha/verify {token, answer, type}` → `verifiedToken`.

| type | answer |
| --- | --- |
| `sequence` | `challenge["target"]` (list of emojis in order) |
| `pattern` | `[challenge["answer"]]` |
| `drag-order` | `challenge["correctOrder"]` |
| `connect-pairs` | `[f"{e}:{e}" for e in emojis]` |
| `emoji-slider` | `[str(ghosts[activeGhostIndex]["position"])]` |
| `tap-target` | `[target] * tapsRequired` |
| `count` (mode `most`) | `[winner] * grid.count(winner)` |
| `count` (mode `least`) | emojis whose count equals the minimum |

If the response has `blocked` / `retryAfterSeconds`, stop and surface the wait.

## Provider mismatch checklist

1. Which token field does the endpoint expect (`captchaToken` vs `turnstile_token`)?
2. Which widget produces it for **this** action?
3. Does the site package include an `action` for Turnstile? If yes, pass it.
4. Re-verify right after minting; do not reuse a token for a second call.
