# Recon — SPA faucet API discovery

## 1. Fetch the shell and the bundle

```bash
python3 - <<'PY'
import requests, re
UA={"User-Agent":"Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Mobile Safari/537.36"}
for u in ["https://SITE/", "https://SITE/login", "https://SITE/faucet", "https://SITE/dashboard"]:
    r = requests.get(u, headers=UA, timeout=25)
    src = re.findall(r'<script[^>]+src=["\']([^"\']+)', r.text)
    print(u, r.status_code, len(r.text), src[:4])
PY
```

Most faucets are Vite/React: one bundle under `/assets/index-*.js`. Download it and grep:

```bash
grep -oE '"/[a-z][a-z0-9_/-]{2,45}"' index.js | sort -u | head -80
```

Look for `/api/...`, `/auth/...`, `/faucet/...`, `/ptc/...`, `/daily/...`, `/captcha/...`, `/history`.

## 2. Endpoints worth mapping

| Need | Probe |
| --- | --- |
| Public config / sitekeys / currencies | `GET /api/config` |
| Session | `GET /api/auth/me` (401 = no session) |
| Faucet state | `GET /api/faucet/info` → cooldown, tiers, next claim |
| Claim | `POST /api/faucet/claim` |
| PTC list | `GET /api/ptc/campaigns` |
| PTC flow | `POST /api/ptc/view/start` → token, then `POST /api/ptc/view/complete` |
| Daily bonus | `GET /api/daily/status`, `POST /api/daily/claim` |
| Payout ledger | `GET /api/history?page=1&limit=10` |
| Referrals / offers | informational only, usually not automatable |

For every endpoint, capture the **request body shape from the bundle** (`H.post("/path",{...})`) instead of guessing field names.

## 3. Auth patterns

- **Email-only**: `POST /api/auth/login {"email": "..."}` returns `{user}` and sets a JWT cookie (`lf_token`). No password, no email verification. Persist the cookie in config.
- **Email + password**: body `{email, password, captchaToken?}`; token from the site's own captcha.
- Session check must use `_retry=False` so a 401 triggers login instead of recursion.

## 4. Determining captcha per action

In the bundle, find the claim/PTC/bonus call and look at what token it sends:

- `captchaToken` from a custom widget → find its `/captcha/generate` + `/verify` pair.
- `turnstile_token` → find the Turnstile component and its `action` prop, e.g. `Us,{action:"ptc"}` / `action:"daily_bonus"`.
- `hcaptcha` sitekey usually arrives in the faucet status payload (`captcha.provider`, `captcha.siteKey`).

Sitekey for Turnstile is normally in `/api/config` as `turnstile_site_key` (may be prefixed `0x4AAAAAA...`).

## 5. Browser fallback (only when the bundle is unreadable)

Termux/Android flags that worked:

```bash
PLAYWRIGHT_NODEJS_PATH=/data/data/com.termux/files/usr/bin/node \
xvfb-run -a -s "-screen 0 1280x900x24" python3 probe.py
```

```python
browser = p.chromium.launch(
    headless=True,
    executable_path="/data/data/com.termux/files/usr/bin/chromium-browser",
    args=["--no-sandbox", "--disable-dev-shm-usage"],
)
# inject the JWT: ctx.add_cookies([{"name":"lf_token","value":tok,"domain":"SITE","path":"/"}])
```

Use the browser only to read UI text / confirm which widget renders. Do not build the bot around browser automation if a REST flow exists.

## 6. First live calls

Always verify with a throwaway read before writing the bot:

```python
S.post(B+"/api/auth/login", json={"email": EMAIL})
print(S.get(B+"/api/auth/me").json())
print(S.get(B+"/api/faucet/info").json())
print(S.get(B+"/api/daily/status").json())
```

Record: cooldown minutes, tier thresholds, reward units (`reward_usd` vs `balance` vs `total_earned_usd`), and whether payouts go out directly (`payout_status: success`, external `payout_id`).
