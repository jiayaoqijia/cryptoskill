# Faucet Bot Builder

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-SKILL.md-8a2be2.svg)](https://agentskills.io/)

An **Agent Skill** that teaches an AI coding agent to build a working crypto-faucet
bot (faucet claim + PTC + daily bonus) for a new site in one pass: API recon,
provider-agnostic captcha solving, a LIVE HIRAXCH dashboard, and server-side
reward verification.

One folder works with **OpenCode, Claude Code, Codex CLI, Cursor, Gemini CLI,
GitHub Copilot, Windsurf, Cline, Roo Code / Kilo Code, OpenHands, Amp, Aider**
and any other coding agent that reads `SKILL.md` — or can read a markdown file.

**Made by [@hirakox](https://t.me/hirakox) · MIT License**

---

## Table of contents

- [Highlights](#highlights)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Solver selection — the agent asks, the user chooses](#solver-selection--the-agent-asks-the-user-chooses)
- [Supported captchas & solver providers](#supported-captchas--solver-providers)
- [Scripts & templates reference](#scripts--templates-reference)
- [What the built bot includes](#what-the-built-bot-includes)
- [Configuration & secrets](#configuration--secrets)
- [Ground rules](#ground-rules)
- [Repository structure](#repository-structure)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Changelog](#changelog)
- [Credits & license](#credits--license)

---

## Highlights

- **One-pass workflow** — recon → auth → captcha → **solver choice** → earn
  paths → build → UI → live verify → harden → deliver.
- **The user picks the solver, never hardcoded** — before writing bot code the
  agent offers 8 choices using its own question/choice feature: HiraxGate,
  2Captcha, CapSolver, CapMonster Cloud, Anti-Captcha, YesCaptcha,
  **Custom / self-hosted (URL + key)** or **Lokal saja** (local-only). The built
  bot ships the same picker on first run and in Settings → *Ganti solver*.
- **Provider-agnostic solver client** — one interface for 6 providers + custom
  endpoints, covering **hCaptcha, Cloudflare Turnstile and reCAPTCHA v2/v3**.
- **Local captcha solvers** — emoji challenge answer table and a rotation
  captcha solver (Pillow + numpy) with `--selftest`.
- **HIRAXCH UI** — `BOX_WIDTH = 56` rounded boxes, colorama colors, LIVE
  dashboard redraw, activity panel, numbered menu, settings, JSON config,
  rotating log file.
- **Honest verification** — every reward is re-checked against a server
  endpoint (`/me`, `/history`, earned delta); response JSON alone is not proof.
- **Field-tested pitfalls** — money, captcha, network/Termux, flow control and
  session bugs, with fixes.
- **Offline test suite** — mock-server tests for the solver client and picker.

## Requirements

- **Python 3.9+**
- Python packages:

  ```bash
  pip install requests pillow numpy colorama
  ```

  | Package | Needed for |
  | --- | --- |
  | `requests` | `scripts/solver_client.py`, `scripts/hx_client.py` |
  | `pillow`, `numpy` | `scripts/rotation_solver.py` |
  | `colorama` | colored HIRAXCH boxes (`templates/solver_setup.py`, `templates/ui_scaffold.py`); optional, falls back to plain text |

- Termux / Android: works as-is; see `references/pitfalls.md` for the IPv4
  patch and Playwright fallback flags.

## Installation

### 1. Clone

```bash
git clone https://github.com/hirakoxv/faucet-bot-builder.git
cd faucet-bot-builder
```

### 2. Install the skill for your agent

Keep the folder name **`faucet-bot-builder`** — it matches the `name` in
`SKILL.md` frontmatter. Copy the whole folder; scripts and references resolve
relative to `SKILL.md`.

```bash
SKILL=/path/to/faucet-bot-builder
install_skill() { mkdir -p "$1" && rm -rf "$1/faucet-bot-builder" && cp -r "$SKILL" "$1/faucet-bot-builder"; }

install_skill ~/.config/opencode/skills     # OpenCode (global)
install_skill ~/.claude/skills              # Claude Code (personal)
install_skill ~/.agents/skills              # universal: Codex, Cursor, Gemini CLI, Cline, Copilot, OpenHands, Amp
install_skill ~/.gemini/skills              # Gemini CLI
install_skill ~/.copilot/skills             # GitHub Copilot
install_skill ~/.cursor/skills              # Cursor
install_skill ~/.codeium/windsurf/skills    # Windsurf
```

| Agent | Global | Project |
| --- | --- | --- |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex CLI / IDE / app | `~/.agents/skills/` (older: `~/.codex/skills/`) | `.agents/skills/` |
| Cursor | `~/.cursor/skills/`, `~/.agents/skills/` | `.cursor/skills/`, `.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/`, `~/.agents/skills/` | `.gemini/skills/`, `.agents/skills/` |
| GitHub Copilot | `~/.copilot/skills/`, `~/.agents/skills/` | `.github/skills/`, `.agents/skills/`, `.claude/skills/` |
| Windsurf | `~/.codeium/windsurf/skills/` | `.windsurf/skills/` |
| Cline / OpenHands / Amp | `~/.agents/skills/` | `.agents/skills/` |
| Roo Code / Kilo Code | via `.agents/skills/` or `npx skills add` | rules folder if skills unsupported |
| Aider / others | no skill folder → `--read SKILL.md` or `AGENTS.md` | same |

Restart the agent / session after installing or editing so the skill list
refreshes. Skill discovery paths differ slightly between agent versions; full
notes per agent are in [`references/agents.md`](references/agents.md).

### 3. Agents that do not read `SKILL.md`

Add this to the instruction file your agent reads (`AGENTS.md`, `CLAUDE.md`,
`GEMINI.md`, `.cursor/rules/`, `.clinerules`, `.roo/rules/`,
`.kilocode/rules/`, `CONVENTIONS.md`):

```md
## Bot faucet / PTC
Untuk tugas bot faucet, baca dan ikuti `<PATH-SKILL>/SKILL.md` (skill
`faucet-bot-builder`). Wajib: sebelum menulis kode, tawarkan 8 pilihan solver
dari `references/solver-choice.md` (termasuk Custom dan Lokal saja) dan tunggu
jawaban user.
```

Or simply tell the agent in chat: *"baca `SKILL.md` di folder ini, lalu buat bot
faucet untuk https://site.com"*.

## Quick start

```
> buat bot untuk https://site.com
```

The agent then:

1. **Recon** — fetches the SPA shell, downloads the JS bundle, extracts API
   paths and captcha markers (`references/recon.md`).
2. **Auth** — maps the login shape (email-only JWT, email + password, magic
   link) and probes `/auth/me`.
3. **Captcha** — identifies the widget(s) per action, including Turnstile and
   reCAPTCHA `action` values.
4. **Asks you which solver to use** — 8 choices, then asks for the API key
   (and URL for Custom) separately, validates it with `--check`.
5. **Earn paths** — maps faucet status/claim, PTC start/complete, daily bonus
   status/claim and history; records cooldowns and thresholds.
6. **Builds the bot** — config + prompt helpers, `ApiError`, client class,
   `claim()`, `ptc_run()`, `daily_claim()`, snapshot, dashboard, menu, CLI, and
   the same solver picker at runtime.
7. **UI** — HIRAXCH boxes, LIVE dashboard, activity panel, no scrolling logs in
   auto modes (`references/ui-spec.md`).
8. **Verifies live** — one claim, one PTC, one bonus attempt, each confirmed
   against `/history` and the earned delta.
9. **Hardens** — IPv4 patch, retry/backoff for solvers, single-use token
   discipline, cooldown math from server timestamps.
10. **Delivers** — config files, log file, menu numbers, what was verified vs
    still untested.

You can also name the solver directly in the prompt to skip the question:

```
> buat bot untuk https://site.com — pakai solver https://capsolver.com, key CAP-xxxx
```

Example session (see [`references/solver-choice.md`](references/solver-choice.md)):

```
Situs ini butuh captcha: Turnstile [claim, ptc]. Mau pakai solver provider mana?
  [1] HiraxGate (default)      [5] Anti-Captcha
  [2] 2Captcha                 [6] YesCaptcha
  [3] CapSolver                [7] Custom / self-hosted (URL + API key)
  [4] CapMonster Cloud         [8] Lokal saja (tanpa solver)
```

## Solver selection — the agent asks, the user chooses

Never hardcoded, never silently defaulted. The agent must ask before building
(or when you ask to change the solver), and skip the question only when your
prompt already names the solver or the config already holds a valid one.

| # | Choice | `solver_provider` | Asked next | Captchas |
| --- | --- | --- | --- | --- |
| 1 | **HiraxGate** (default) | `hiraxgate` | API key | hCaptcha, Turnstile, reCAPTCHA v2/v3 |
| 2 | **2Captcha** | `2captcha` | API key (32 hex) | hCaptcha, Turnstile, reCAPTCHA v2/v3 |
| 3 | **CapSolver** | `capsolver` | API key `CAP-...` | hCaptcha, Turnstile, reCAPTCHA v2/v3 |
| 4 | **CapMonster Cloud** | `capmonster` | API key | hCaptcha, Turnstile, reCAPTCHA v2/v3 |
| 5 | **Anti-Captcha** | `anticaptcha` | API key | hCaptcha, Turnstile, reCAPTCHA v2/v3 |
| 6 | **YesCaptcha** | `yescaptcha` | clientKey | hCaptcha, Turnstile, reCAPTCHA v2/v3 |
| 7 | **Custom / self-hosted** | `custom` | URL + API key | depends on API shape (`task`, `2captcha`, `hiraxgate`) |
| 8 | **Lokal saja** | `none` | — | rotation / emoji only |

**How each agent asks** (details in [`references/agents.md`](references/agents.md)):

| Mechanism | Agents | Behaviour |
| --- | --- | --- |
| Structured choice tool | OpenCode (`question`), Claude Code (`AskUserQuestion`), Cline / Roo Code / Kilo Code (`ask_followup_question`) | the 8 options are sent as selectable choices; typed answers are accepted too. Claude Code allows max 4 options per question → the agent asks in two rounds (1–4, then 5–8) or falls back to a numbered text menu, never dropping Custom / Lokal saja |
| Numbered text menu | Codex CLI, Cursor, Gemini CLI, GitHub Copilot, Windsurf, OpenHands, Amp, Aider, any agent without a choice tool | sends list 1–8 in chat, stops, waits for your reply |
| Interactive terminal picker | every agent | you run `python3 templates/solver_setup.py` yourself; the agent reads the resulting config block (API key masked) |

**Validation before build**

```bash
# known provider / domain / URL → preset
python3 scripts/solver_client.py --web https://capsolver.com --key "$KEY" --check

# unknown URL → custom, API shape probed (POST /createTask task:{}, POST /in.php, GET /turnstile)
python3 scripts/solver_client.py --web https://solver.example.com --key "$KEY" --check

# ambiguous probe → tell it the shape explicitly
python3 scripts/solver_client.py --web https://solver.example.com --key "$KEY" --kind task --check
```

- Key checks: `ok: true` + balance → continue; `ok: null` (HiraxGate has no
  balance endpoint — key only proves itself on the first real solve) → continue
  with that note; `ok: false` → the raw provider error is reported and you are
  asked to retry the key or pick another provider.
- The API key is never echoed in chat summaries, logs or scripts — only stored
  in the bot's JSON config (and masked when printed by the picker).
- Custom endpoint probe is free: it sends malformed requests, so no paid task
  is created.

**Runtime picker in the built bot** — `templates/solver_setup.py`:

```python
from solver_setup import ask_solver, apply_solver, solver_line

if not cfg.get("solver_provider"):                      # first run
    apply_solver(cfg, ask_solver(current=cfg.get("solver_provider")))
    save_config(cfg)

# Settings → "Ganti solver": call ask_solver(current=cfg.get("solver_provider")) again
# SYSTEM STATUS box: solver_line(cfg)
```

It renders the HIRAXCH box `PILIH SOLVER` (options 1–8, key input hidden via
`getpass`), probes/asks the API shape for Custom, validates with `check()` and
returns the `solver_*` config fields. `solver_provider: "none"` means local-only:
the bot skips the solver; if the site needs Turnstile/hCaptcha/reCAPTCHA the
agent must report the blocker instead of pretending it can solve it.

## Supported captchas & solver providers

| What you see on the site | How it is solved |
| --- | --- |
| Emoji grid / sequence / count / pattern | answer table from the challenge JSON (`references/captcha.md`) |
| Circular cut-out that must be rotated | local CV — `scripts/rotation_solver.py` (`solve_rotation`) |
| hCaptcha widget | `Solver.hcaptcha(sitekey, url)` — any provider |
| Cloudflare Turnstile | `Solver.turnstile(sitekey, url, action=...)` — `action` is mandatory (`metadata.action` on CapSolver) |
| Google reCAPTCHA v2 | `Solver.recaptcha(sitekey, url)` — any provider |
| Google reCAPTCHA v3 | `Solver.recaptcha(sitekey, url, action=..., version="v3", min_score=...)` — `action` is mandatory |

| Provider | hCaptcha task | Turnstile task | reCAPTCHA v2 / v3 task | Key check |
| --- | --- | --- | --- | --- |
| `hiraxgate` (default) | `POST /hcaptcha` (sync) | `GET /turnstile` + `GET /result` | `POST /recaptcha` (sync; v3 → `type:"v3"` + `action`) | none (no balance endpoint) |
| `2captcha` | `method=hcaptcha` | `method=turnstile` + `action` | `method=userrecaptcha`, `googlekey`; v3 → `version=v3` + `action` + `min_score` | `res.php` `action=getbalance` |
| `capsolver` | `HCaptchaTaskProxyLess` | `AntiTurnstileTaskProxyLess` | `ReCaptchaV2TaskProxyLess` / `ReCaptchaV3TaskProxyLess` | `getBalance` |
| `capmonster` | `HCaptchaTaskProxyless` | `TurnstileTaskProxyless` | `RecaptchaV2TaskProxyless` / `RecaptchaV3TaskProxyless` | `getBalance` |
| `anticaptcha` | `HCaptchaTaskProxyless` | `TurnstileTaskProxyless` | `RecaptchaV2TaskProxyless` / `RecaptchaV3TaskProxyless` | `getBalance` |
| `yescaptcha` | `HCaptchaTaskProxyless` | `TurnstileTaskProxyless` | `RecaptchaV2TaskProxyless` / `RecaptchaV3TaskProxyless` | `getBalance` |
| `custom` | per `solver_kind` | per `solver_kind` | per `solver_kind` | per `solver_kind` |

Notes:

- **HiraxGate base URL is always `https://hxsolver-production.up.railway.app`**
  (`PRESETS`, `DOMAIN_MAP`, `hx_client.DEFAULT_BASE`). The API *kind* stays
  `hiraxgate`; `hxsolver` is accepted only as an alias. OpenAPI is public at
  `GET /openapi.json` ("Hirax Solver" v2.2.0).
- **CapSolver** takes the Turnstile action inside `task.metadata.action`; other
  task APIs take `task.action`. For reCAPTCHA v3 all task APIs take
  `pageAction` + `minScore` on the task itself.
- **CapSolver with a bad key** answers `ERROR_INVALID_TASK_DATA` with
  `errorDescription: "clientKey is invalid"` — the payload is fine, the key is
  not.
- A token minted for the wrong widget or without the site's `action` is rejected
  as *"Invalid or expired captcha"* even though the solver returned a token.

Full API details, error codes and payload examples: [`references/captcha.md`](references/captcha.md).

## Scripts & templates reference

| File | Purpose |
| --- | --- |
| `SKILL.md` | entry point the agent loads: scope, workflow, captcha matrix, solver gate, references |
| `references/recon.md` | SPA / JS-bundle recon, endpoint map, auth patterns, browser fallback |
| `references/captcha.md` | provider matrix, payloads, reCAPTCHA, HiraxGate API, rotation math, emoji table, mismatch checklist |
| `references/solver-choice.md` | mandatory 8-option picker protocol, question template, config shape, runtime requirements |
| `references/agents.md` | install paths + question mechanism for every coding agent |
| `references/ui-spec.md` | HIRAXCH boxes, LIVE dashboard, menu, config, logging, CLI conventions |
| `references/pitfalls.md` | field-tested money / captcha / network / flow / session bugs |
| `scripts/solver_client.py` | provider-agnostic hCaptcha + Turnstile + reCAPTCHA client (Python API + CLI) |
| `scripts/hx_client.py` | minimal HiraxGate-only client (hCaptcha, reCAPTCHA, Turnstile) |
| `scripts/rotation_solver.py` | standalone rotation captcha solver with `--selftest` |
| `templates/solver_setup.py` | `PILIH SOLVER` runtime picker for bots (first run + Settings) |
| `templates/ui_scaffold.py` | box helpers + LIVE dashboard skeleton (runnable demo) |
| `tests/test_solver.py` | offline mock-server tests for `solver_client.py` + CLI |
| `tests/test_picker.py` | offline scripted tests for `templates/solver_setup.py` |

### `scripts/solver_client.py`

```python
from solver_client import Solver, SolverError

s = Solver.from_config(cfg)                              # solver_* keys from bot config
s = Solver.from_args("https://capsolver.com", "CAP-xxx") # website + key → preset
s = Solver.auto("https://my-solver.example.com", "key")  # alias of from_args; unknown → probe
s = Solver("2captcha", "key")                            # provider name / alias / domain / URL

s.check()                                                # {'ok': True|False|None, 'balance': ..., 'raw': ...}
tok = s.hcaptcha(sitekey, "https://site/faucet")
tok = s.turnstile(sitekey, "https://site/ptc", action="ptc")
tok = s.recaptcha(sitekey, "https://site/login")                                     # v2
tok = s.recaptcha(sitekey, "https://site/login", action="login", version="v3", min_score=0.5)
```

CLI:

```bash
python3 scripts/solver_client.py --list
python3 scripts/solver_client.py --web https://capsolver.com --key CAP-xxx --check
python3 scripts/solver_client.py --web https://2captcha.com --key xxx --turnstile SITEKEY URL ptc
python3 scripts/solver_client.py --web https://capsolver.com --key CAP-xxx --recaptcha SITEKEY URL
python3 scripts/solver_client.py --web https://capsolver.com --key CAP-xxx --recaptcha SITEKEY URL login --version v3 --min-score 0.5
python3 scripts/solver_client.py --web https://my-solver.example.com --key xxx --kind task --check
python3 scripts/solver_client.py --provider capsolver --key CAP-xxx --check
SOLVER_API_KEY=CAP-xxx python3 scripts/solver_client.py --web https://capsolver.com --check
```

- `--key` can be replaced with env `SOLVER_API_KEY` so the key does not land in
  shell history.
- `--provider` overrides `--web`; `--provider custom` uses `--web`/`--endpoint`
  as the base URL. `--kind hiraxgate|2captcha|task` skips the custom probe.
- `--json` prints the check result as JSON. Exit codes: `0` ok, `1` check/solve
  failed, `2` bad arguments/provider.
- `from_args()` / `auto()` resolve names, aliases (`cap`, `2cap`, `anti`,
  `yes`, `hx`, `hxsolver` …), domains and full URLs. Unknown domains become
  `custom` and are probed via `POST /createTask` (`task:{}`), `POST /in.php`
  and `GET /turnstile` without creating a paid task; 0 or multiple matches log
  a hint to set `solver_kind`.

### `scripts/hx_client.py`

Minimal HiraxGate-only client; reads `HX_API_KEY` if no key is passed.

```python
import os
from hx_client import HiraxGate

hx = HiraxGate(os.environ["HX_API_KEY"])
tok = hx.hcaptcha(sitekey, "https://site/faucet")
tok = hx.recaptcha(sitekey, "https://site/login")                               # v2
tok = hx.recaptcha(sitekey, "https://site/login", action="login", version="v3")
tok = hx.turnstile(sitekey, "https://site/ptc", action="ptc")
```

```bash
python3 scripts/hx_client.py hcaptcha|turnstile|recaptcha SITEKEY URL [ACTION] [--v3]
```

### `scripts/rotation_solver.py`

```python
from rotation_solver import solve_rotation

angle, mse = solve_rotation(base_bytes, patch_bytes,
                            {"x": 0.44, "y": 0.49, "radius": 0.075})
# submit `angle` (degrees) to the site's verify endpoint
```

```bash
python3 scripts/rotation_solver.py --selftest
python3 scripts/rotation_solver.py base.jpg patch.jpg 0.44 0.49 0.075
```

Requires Pillow + numpy. The sign convention and failure handling (flat mask
region, `wrong` with `attempts_left`, `429`, `expired`) are documented in
`references/captcha.md`.

### `templates/solver_setup.py`

```bash
python3 templates/solver_setup.py               # HIRAXCH PILIH SOLVER box, checks key/balance
python3 templates/solver_setup.py --no-check    # skip provider check
python3 templates/solver_setup.py --current capsolver
```

Importable helpers for bots: `ask_solver(...) -> dict | None`,
`apply_solver(cfg, values, prefix="solver")`, `solver_line(cfg)`,
`render_solver_menu()`, `render_shape_menu()`, `mask_key()`. Copy it next to
the bot together with `solver_client.py`. Needs a real TTY for direct CLI use;
in non-TTY it exits with code 2 and a hint.

### `templates/ui_scaffold.py`

```bash
python3 templates/ui_scaffold.py
```

Runnable demo of the HIRAXCH box helpers (`box_top/mid/bot/line/center`,
`progress_bar`, `dot`, `clip`, `margin`), dashboard sections, activity panel,
menu and `LIVE` redraw loop. Copy into a new bot and replace `fake_snapshot()`.

## What the built bot includes

- **Config + prompt helpers** — JSON config `<site>_config.json`, first-run
  prompts (email, password via `getpass` if needed, solver picker), non-TTY
  guard that warns and exits instead of hanging on `input()`.
- **Client class** — session/cookie persistence, `ApiError`, re-login on 401
  without recursion (`_retry=False` on `/auth/me`), IPv4 patch at import time.
- **Earn methods** — `claim()`, `ptc_run()` (chunked `limit=1` in LIVE mode),
  `daily_claim()`, coin switch, history, `snapshot()`.
- **Dashboard** — account box, `SYSTEM STATUS` (session, solver via
  `solver_line(cfg)`, captcha, faucet countdown, PTC ready/total, daily bonus
  progress), `STATISTIK`, `AKTIVITAS TERAKHIR` (~8 clipped events), numbered
  `🎮 MENU`. No ASCII banner, no scrolling logs in auto modes.
- **Menu** — typical set: `1 cek/refresh · 2 claim sekali · 3 auto faucet ·
  4 auto PTC · 5 daily bonus · 6 ubah coin · 7 auto full · 8 riwayat ·
  9 pengaturan · 10 login ulang`.
- **Settings** — change email/password/coin/cookies, **Ganti solver** and
  **Ubah API key** via `ask_solver()`; deleting cookies forces a fresh login.
- **Logging** — `<site>.log`, rotate at 2 MB to `.log.1`, format
  `YYYY-MM-DD HH:MM:SS [LVL] message`; low-value detail goes to the file only.
- **CLI** — `--check`, `--claim`, `--ptc [n]`, `--bonus`, `--coin [CODE]`,
  `--history`, `--auto`, `--login`; no args → interactive menu. Every action
  prints what was verified.
- **Indonesian UI/log text**, matching the existing bots.

## Configuration & secrets

```json
{
  "solver_provider": "capsolver",
  "solver_web": "https://capsolver.com",
  "solver_api_key": "CAP-xxxxxxxx",
  "solver_endpoint": "",
  "solver_kind": "",
  "solver_action_in": ""
}
```

| Key | Meaning |
| --- | --- |
| `solver_provider` | `hiraxgate \| 2captcha \| capsolver \| capmonster \| anticaptcha \| yescaptcha \| custom \| none` |
| `solver_web` | solver website / domain / custom base URL; enough on its own for known domains |
| `solver_api_key` | provider API key (never put it in a script) |
| `solver_endpoint` | API base override (reseller/mirror) or custom endpoint |
| `solver_kind` | `hiraxgate \| 2captcha \| task` for custom endpoints (`hxsolver` = alias of `hiraxgate`) |
| `solver_action_in` | optional override for Turnstile action placement (`task` / `metadata`) |
| `solver_timeout` | per-request timeout in seconds (default 60) |
| `solver_hcaptcha_type`, `solver_turnstile_type`, `solver_recaptcha_v2_type`, `solver_recaptcha_v3_type` | optional task-type overrides for custom endpoints |

Custom endpoint example:

```json
{
  "solver_provider": "custom",
  "solver_web": "https://solver.example.com",
  "solver_api_key": "key",
  "solver_endpoint": "https://solver.example.com",
  "solver_kind": "task"
}
```

Local-only example:

```json
{"solver_provider": "none", "solver_web": "", "solver_api_key": "", "solver_endpoint": "", "solver_kind": ""}
```

- `from_config(cfg, prefix="solver")` reads `<prefix>_*` keys, so an existing
  bot with `hcaptcha_api_key` can pass `prefix="hcaptcha"`.
- Config files are written `0600`; on `/storage/emulated/0` (FUSE Android
  storage) `chmod` is ignored by the filesystem — call it anyway, don't rely on
  it.
- `.gitignore` excludes `*_config.json`, `*.log`, `.env*` so real credentials
  and cookies never get committed.
- No hardcoded email, password, cookie or solver key anywhere in the scripts.

## Ground rules

The skill enforces these on every build:

- Automate only what the site exposes through its own API. Never invent proof,
  never bypass a server-side check, never touch another user's account.
- Every reward must be confirmed by a server endpoint (`/me`, `/history`,
  balance/earned delta). If the server does not confirm it, report failure.
- Never ship a bot that only *looks* successful; a claim response alone is not
  proof.
- Skip anything that needs a manual proof upload (external offerwalls, YouTube
  subscribe proofs, BitcoTasks / Octoclix).
- Do not randomize `client` fingerprints between runs to chase bigger rolls —
  rolls/rewards are server RNG and it only raises anti-bot risk.
- Do not automate sites whose only captcha you cannot solve reliably; report
  the blocker instead.
- Solver choice belongs to the user: ask, validate, store in config, never
  hardcode.

## Repository structure

```
faucet-bot-builder/
├── SKILL.md                      # entry point: scope, workflow, captcha matrix, solver gate
├── README.md                     # this file
├── LICENSE                       # MIT
├── .gitignore
├── references/
│   ├── recon.md                  # SPA/JS-bundle recon, auth patterns, first live calls
│   ├── captcha.md                # providers, reCAPTCHA, HiraxGate API, rotation math, emoji table
│   ├── solver-choice.md          # 8-option solver picker protocol + question template + config
│   ├── agents.md                 # install paths + ask-user mechanism per coding agent
│   ├── ui-spec.md                # HIRAXCH boxes, LIVE dashboard, menu, config, logging
│   └── pitfalls.md               # money/captcha/network/flow bugs and how to avoid them
├── scripts/
│   ├── solver_client.py          # provider-agnostic hCaptcha + Turnstile + reCAPTCHA client (+ CLI)
│   ├── hx_client.py              # minimal HiraxGate-only client
│   └── rotation_solver.py        # rotation captcha solver (Pillow + numpy), --selftest
├── templates/
│   ├── solver_setup.py           # PILIH SOLVER picker for bots (first run + Settings)
│   └── ui_scaffold.py            # box helpers + LIVE dashboard skeleton (runnable demo)
└── tests/
    ├── test_solver.py            # mock-server tests: providers, probe, config, CLI
    └── test_picker.py            # scripted tests: menu 1-8, custom probe, retry, helpers
```

## Testing

All tests are offline-safe: they spin up local mock HTTP servers and use
scripted answers, so no real network calls and no API keys are required.

```bash
python3 tests/test_solver.py                    # solver_client + CLI
python3 tests/test_picker.py                    # templates/solver_setup.py
python3 scripts/rotation_solver.py --selftest   # rotation solver (4 synthetic angles)
python3 -m py_compile scripts/*.py templates/*.py tests/*.py
```

- `tests/test_solver.py` covers: provider/alias/domain resolution (incl. the
  HiraxGate host), config parsing and `none` mode, HiraxGate hCaptcha /
  reCAPTCHA v2+v3 / Turnstile payloads and headers, 2Captcha forms, task-API
  payloads for CapSolver / CapMonster / Anti-Captcha / YesCaptcha (Turnstile
  action placement, reCAPTCHA v3 `pageAction`/`minScore`), key checks, fatal
  bad-key handling (no retry storm), custom-endpoint probing for all three API
  shapes, and CLI paths/flags.
- `tests/test_picker.py` covers: all 8 menu options, invalid input looping,
  empty-key retry, custom URL validation + probe, provider auto-detection,
  bad-key → retry key / pick another provider, `none` mode, cancellation,
  `apply_solver` / `solver_line` / `mask_key`, non-TTY guard, menu rendering.
- **Not covered live**: real provider solves (needs a paid key) and live
  reCAPTCHA solving. HiraxGate's `POST /recaptcha` shape is verified from the
  public OpenAPI document and its no-auth `401` response; treat the first live
  solve with your key as the final proof.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Site says *"Invalid or expired captcha"* although the solver returned a token | missing Turnstile / reCAPTCHA v3 `action`, or token for the wrong widget / sitekey | pass the exact `action` from the site bundle; check which widget the endpoint expects; tokens are single-use |
| CapSolver: `ERROR_INVALID_TASK_DATA` + `"clientKey is invalid"` | wrong API key, payload is fine | re-enter the key; use a key from the same CapSolver account |
| HiraxGate: `HTTP 401 {"success":false,"error":"unauthorized"}` | missing/invalid `X-API-Key` | check the key; custom endpoints with `solver_kind: "hiraxgate"` send `X-API-Key` automatically |
| `Solver("hiraxgate")` / old config: `kind tidak dikenal` | `solver_kind` set to something other than `hiraxgate` / `2captcha` / `task` | use `hiraxgate` (`hxsolver` is accepted as an alias) |
| Custom endpoint: *"tidak merespons seperti API solver"* | wrong URL, or API shape not recognized | verify the base URL; set `--kind task\|2captcha\|hiraxgate` (or `solver_kind`) manually |
| `provider 'x' tidak dikenal` | name is not a known provider/alias/domain | use one of the 7 names/aliases or pass a URL/domain |
| `solver dinonaktifkan (solver_provider='none')` | bot calls `Solver.from_config` while local-only mode is on | check `solver_provider == "none"` in the bot before creating the solver |
| `real=true` → HTTP 422 on HiraxGate Turnstile | `real` must be an integer `0`/`1` query value | use `real=0` |
| `429 busy` / `captcha_fail` from the solver | normal under load | retry with backoff; cap attempts (e.g. 6); the client already retries non-fatal errors |
| Requests hang on Termux (no RST) | IPv6 to some hosts | apply the IPv4 `getaddrinfo` patch from `references/pitfalls.md` |
| `python3 templates/solver_setup.py` → *"Butuh terminal interaktif"* | stdin is not a TTY (agent sandbox) | run it yourself in Termux, or answer the numbered menu in chat |
| `input()` hangs in a cron/pipe run | non-TTY `input()` | bot must detect non-TTY and exit with a hint |
| `chmod 600` seems ignored on `/storage/emulated/0` | FUSE Android storage | expected; call `chmod` anyway, don't rely on it |
| Skill not listed by the agent | wrong folder name, not restarted, or path not supported by that agent version | folder must be `faucet-bot-builder`; restart agent/session; see `references/agents.md` for fallbacks |

## Changelog

- **1.2.0** — mandatory user-chosen solver (`references/solver-choice.md`,
  `templates/solver_setup.py` with the HIRAXCH `PILIH SOLVER` box, custom URL +
  probe, local-only `none` mode), reCAPTCHA v2/v3 for all providers
  (`Solver.recaptcha`, HiraxGate `POST /recaptcha`), multi-agent support
  (`references/agents.md`, frontmatter `name: faucet-bot-builder`), single
  HiraxGate base URL `https://hxsolver-production.up.railway.app` with kind
  `hiraxgate` restored + `hxsolver` alias, fixed `from_args` / `--provider` /
  `--kind` handling (custom + hiraxgate sends `X-API-Key`), `_task_err`
  `errorId` fallback, `SOLVER_API_KEY` env for CLI, offline test suites
  (`tests/`), MIT `LICENSE`, complete README.
- **1.1.0** — provider-agnostic `solver_client.py` (HiraxGate, 2Captcha,
  CapSolver, CapMonster, Anti-Captcha, YesCaptcha) + `Solver.auto(web, key)`
  domain/probe detection; `solver_web` config key; rotation solver self-test;
  CapSolver `metadata.action` and error-description handling.
- **1.0.0** — first release: recon, UI spec, pitfalls, rotation + HiraxGate
  clients, UI scaffold.

## Credits & license

Built from the `limefaucet.py` and `gainltc.py` builds — every rule and pitfall
here comes from real runs, including the bugs.

- Author: **hirakox** — [Telegram @hirakox](https://t.me/hirakox) ·
  [GitHub @hirakoxv](https://github.com/hirakoxv)
- License: **MIT** © 2026 hirakox — see [`LICENSE`](LICENSE). Credit
  `@hirakox` when you reuse or redistribute.
