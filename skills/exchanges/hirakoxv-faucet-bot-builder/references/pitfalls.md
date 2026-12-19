# Field-tested pitfalls

## Money & verification

- Faucet payouts often **do not increase `balance`**; they go straight out (`payout_status: success`, `payout_id`). Verify with `total_earned_usd` delta and `/history`, never with the balance field alone.
- Daily bonus threshold is computed from **earned today**, not balance. Show `earned_today / threshold`; do not attempt before `can_claim` unless forcing.
- Tier tables are server-side (`tier_1 ≤ 9750`, etc.). Rolls are RNG; client fingerprints do not change them. Do not chase 9999.
- Currency switch changes payout denomination, not USD value. Verify with `/auth/me` after `POST /auth/change-currency {"currency": CODE}`.

## Captcha

- Turnstile token without the site's `action` → "Invalid or expired captcha" even though the solver returned a valid token.
- `real` is an int; `real=true` → 422 validation error.
- Solver `429 {"error":"busy"}` and `422 captcha_fail` are normal; retry with backoff. Budget up to ~60s per token.
- hCaptcha sitekey usually lives in the faucet status payload; do not copy one from another site.
- Token providers are not interchangeable: emoji `verifiedToken` is rejected when the site expects hCaptcha.
- Rotation captcha: submit the **canvas** angle (PIL `rotate(-angle)`), approx ±tolerance. If the mask region is flat, MSE ties are meaningless — request a new challenge rather than retrying random angles.

## Network / platform (Termux)

- IPv6 to some hosts hangs without RST. Force IPv4 at import time:

```python
import socket
_orig = socket.getaddrinfo
def _v4(host, port, family=0, type=0, proto=0, flags=0):
    if family in (0, socket.AF_UNSPEC):
        try:
            infos = _orig(host, port, socket.AF_INET, type, proto, flags)
            if infos: return infos
        except socket.gaierror: pass
    return _orig(host, port, family, type, proto, flags)
socket.getaddrinfo = _v4
```

- Retry only idempotent requests. A blind retry on `POST /claim` can double-submit.
- `chmod 600` is a no-op on `/storage/emulated/0` (FUSE shows `rw-rw----`); still call it, just don't rely on it.
- Playwright needs `executable_path="/data/data/com.termux/files/usr/bin/chromium-browser"` and `PLAYWRIGHT_NODEJS_PATH` + `xvfb-run`.

## Flow control

- PTC campaigns have per-campaign cooldown (`next_view_at_ts` or `cooldown_hours`); filter before starting.
- `view/start` tokens expire; solve captcha first, then start, then wait `duration_seconds + 1`, then complete.
- Some campaigns are `iframe`/`new_window` ads and still use the same complete endpoint; only external offerwalls (BitcoTasks/Octoclix IDs not integers) are non-automatable.
- Long PTC runs must be chunked (`limit=1`) in LIVE mode so faucet cooldowns aren't missed and the dashboard keeps redrawing.
- Always handle `blocked` / `locked_until` from captcha status endpoints instead of hammering.

## Session

- Email-only login returns a JWT immediately; cookies are the whole session. Save them; on 401 clear + re-login.
- Do not include `retry` when checking `/auth/me` at startup — a 401 should route to login once.
- Store the account id/email from `/auth/me` and show it in the dashboard so the operator notices a wrong account immediately.

## Anti-patterns

- Hardcoding email/password/API key in the script.
- Printing raw server JSON into the UI instead of boxed Indonesian messages.
- Reporting success from the claim response alone without a server re-read.
- Automating manual-proof offers (YouTube subscribe screenshots, offerwalls) and calling it done.
