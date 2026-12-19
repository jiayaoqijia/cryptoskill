---
name: faucet-bot-builder
description: Build or extend an automated faucet/PTC bot (Python, CLI + LIVE dashboard) for a crypto faucet site. Use when the task is "buat bot/script untuk situs faucet X", automating login/claim/PTC/daily bonus, letting the user choose a captcha solver provider (HiraxGate, 2Captcha, CapSolver, CapMonster, Anti-Captcha, YesCaptcha, custom/self-hosted, or local-only), solving site captchas (emoji, rotation, hCaptcha, Turnstile, reCAPTCHA v2/v3), reverse-engineering a SPA faucet API, or porting the HIRAXCH UI/dashboard conventions to a new site.
license: MIT
---

# Faucet Bot Builder — HIRAXCH playbook

Made by **@hirakox**. Extracted from the `limefaucet.py` and `gainltc.py` builds so a new site can be done in one pass instead of re-deriving everything.

Canonical reference implementations live in `/storage/emulated/0/mybot/cryptocrops`:
`limefaucet.py` (rotation + Turnstile, email-only login) and `gainltc.py` (emoji + hCaptcha). Read one of them before writing a new bot; copy its structure instead of inventing a new one.

## Install / portability

This skill is plain `SKILL.md` + markdown references + standalone Python scripts in the Agent Skills layout, so one folder works with every coding agent that reads `SKILL.md`:

| Agent | Location | Ask-user mechanism |
| --- | --- | --- |
| OpenCode | `~/.config/opencode/skills/` or `.opencode/skills/` | `question` tool |
| Claude Code | `~/.claude/skills/` or `.claude/skills/` | `AskUserQuestion` (max 4 options per question) |
| Codex CLI/IDE/app | `~/.agents/skills/` or `.agents/skills/` (legacy `~/.codex/skills/`) | numbered text menu |
| Cursor · Gemini CLI · GitHub Copilot · Windsurf · Cline · OpenHands · Amp | `.agents/skills/` + agent-specific dirs | follow-up tool if available, else numbered text menu |
| Aider / agent without skills | `--read SKILL.md`, `AGENTS.md`, `CONVENTIONS.md` | numbered text menu |

Full path table, install commands, and the per-agent question rule: `references/agents.md`. Copy the whole directory; keep the folder name `faucet-bot-builder` (matches the frontmatter `name`); scripts and references resolve relative to `SKILL.md`. Restart the agent/session after installing or editing so the skill list refreshes.

## Scope / rules

- Automate only what the site exposes through its own API. Never invent proof, never bypass a check server-side, never touch another user's account.
- No hardcoded credentials or solver keys in the script. Prompt on first run, validate, save to the config, and let the user change it later from Settings.
- Every reward must be verified against a server endpoint (`/me`, `/history`, balance/earned delta). If the server does not confirm it, report failure.
- Indonesian log/UI text, matching the existing bots.
- Skip anything that needs a manual proof upload (external offerwalls, YouTube subscribe proofs, BitcoTasks/Octoclix).

## Workflow

1. **Recon** — read `references/recon.md`. Fetch the SPA shell, download the JS bundle, extract API paths and captcha markers.
2. **Auth** — determine login shape (email-only JWT, email+password, magic link). Probe `/auth/me` with the issued cookie.
3. **Captcha** — read `references/captcha.md`. Identify provider per action (login, claim, PTC, bonus); a site can mix providers. Note every widget type + Turnstile/reCAPTCHA `action` from the bundle.
4. **Solver choice (WAJIB tanya user)** — read `references/solver-choice.md`. Before writing any bot code, offer the 8 choices (HiraxGate, 2Captcha, CapSolver, CapMonster Cloud, Anti-Captcha, YesCaptcha, Custom/self-hosted URL+key, Lokal saja) using the agent's own question/choice feature (`references/agents.md`); skip only if the prompt already names the solver or config already has a valid one. Ask for the API key separately (never echo it), then validate with `Solver.from_args(web, key)` / `--check`. Custom → probe API shape; ambiguous → ask `task` / `2captcha` / `hiraxgate`.
5. **Earn paths** — map faucet status/claim, PTC start/complete, daily bonus status/claim, history. Record cooldowns and thresholds.
6. **Build** — clone the structure of `limefaucet.py`: config + prompt helpers, `ApiError`, client class, `claim()`, `ptc_run()`, `daily_claim()`, snapshot, dashboard, menu, CLI. The bot must ship the same solver picker at runtime (`templates/solver_setup.py`: `ask_solver()`, `apply_solver()`, `solver_line()`), reachable on first run and from Settings → "Ganti solver". Handle `solver_provider: "none"` (local-only) without calling `Solver`.
7. **UI** — follow `references/ui-spec.md`. HIRAXCH boxes, `BOX_WIDTH = 56`, LIVE dashboard redraw, activity panel, no scrolling logs in auto modes.
8. **Verify live** — one claim, one PTC, one bonus attempt; check the payout in `/history` and the earned delta. Log the exact response.
9. **Harden** — apply the IPv4 patch, retry/backoff for solvers, single-use token discipline, cooldown math from server timestamps.
10. **Deliver** — mention config files (with `solver_provider` chosen by user, key masked), log file, menu numbers, and what was verified vs still untested.

## Captcha quick matrix

| What you see | Solver |
| --- | --- |
| Emoji grid / sequence / count / pattern | Solve from challenge JSON (see references/captcha.md table) |
| Circular cut-out that must be rotated | Local CV: rotate patch, compare against crop region (scripts/rotation_solver.py) |
| hCaptcha widget | `solver_client.Solver.hcaptcha(sitekey, url)` — any provider in the matrix |
| Cloudflare Turnstile | `solver_client.Solver.turnstile(sitekey, url, action=...)` — any provider; `action` is mandatory |
| Google reCAPTCHA v2 / v3 | `solver_client.Solver.recaptcha(sitekey, url, action=..., version="v3", min_score=...)` — v3 needs the `action` |

Hard-won rule: a token minted for the wrong provider/action is rejected. If the site says "invalid or expired captcha" but the solver returned a token, the cause is almost always a missing `action` or a provider mismatch, not an expired token.

## Solver choice (provider-agnostic, user picks)

Never hardcode one solver and never pick one silently: ask the user which of
the 8 options to use (`references/solver-choice.md`). `scripts/solver_client.py`
speaks the same interface for **HiraxGate, 2Captcha, CapSolver, CapMonster,
Anti-Captcha, YesCaptcha**, and any self-hosted endpoint (`custom`), plus
`none` (local-only: rotation/emoji).

**If the user gives only the solver website + API key, that is enough:**

```python
s = Solver.from_args("https://capsolver.com", "CAP-xxx")      # domain → preset
s = Solver.from_args("https://my-solver.example.com", "key")  # unknown → probe API shape
tok = s.turnstile(sitekey, url, action="ptc")
tok = s.recaptcha(sitekey, url, version="v2")                 # or version="v3", action=...
```

`from_args()` (and its alias `auto()`) maps known domains (`2captcha.com`,
`capsolver.com`, `capmonster.cloud`, `anti-captcha.com`, `yescaptcha.com`,
`hxsolver-production.up.railway.app`) to their preset; an unknown domain
becomes `custom` and is probed (`/createTask`, `/in.php`, `/turnstile`) without
creating a paid task. Store the website as `solver_web` in config —
`Solver.from_config(cfg)` picks it up. HiraxGate's base URL is always
`https://hxsolver-production.up.railway.app`; its API kind stays `hiraxgate`
(`hxsolver` is accepted only as an alias). Never point it at any other host.

Before building the bot, run `--check` to confirm the key/balance, then solve
one real challenge. Provider task-type names, `action` placement (CapSolver uses
`metadata.action` for Turnstile), and error codes live in
`references/captcha.md`. Runtime picker for the built bot:
`templates/solver_setup.py`.

## Do not

- Do not ship a bot that only *looks* successful; server-side verification is mandatory.
- Do not randomize `client` fingerprints between runs to chase bigger rolls — it only raises anti-bot risk.
- Do not automate sites whose only captcha you cannot solve reliably; report the blocker instead.

## References

- `references/recon.md` — SPA/API discovery commands and auth patterns
- `references/captcha.md` — solver APIs, reCAPTCHA, emoji table, rotation math, failure modes
- `references/solver-choice.md` — **wajib**: 8-option solver picker protocol, question template, config shape
- `references/agents.md` — install paths + how each coding agent asks the user
- `references/ui-spec.md` — dashboard/menu/log conventions and skeleton
- `references/pitfalls.md` — field-tested bugs and how to avoid them
- `scripts/solver_client.py` — **provider-agnostic** hCaptcha/Turnstile/reCAPTCHA client
- `scripts/rotation_solver.py` — standalone rotation captcha solver
- `scripts/hx_client.py` — minimal HiraxGate-only client (legacy, kept for reference)
- `templates/solver_setup.py` — HIRAXCH `PILIH SOLVER` picker for the built bot (first run + Settings)
- `templates/ui_scaffold.py` — box helpers + LIVE dashboard skeleton
