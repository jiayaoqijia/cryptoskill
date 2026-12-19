# HIRAXCH UI spec

Match the existing bots (`cc.py`, `cryptofisher.py`, `gainltc.py`, `limefaucet.py`). Do not invent a new visual language.

## Layout

- `BOX_WIDTH = 56`; boxes centered with `box_left_margin()`.
- Rounded borders: `╭ ─ ╮ ├ ─ ┤ ╰ ─ ╯ │`.
- Colors via colorama: neon green/cyan/magenta/yellow/red, dim for labels.
- Numbers in `dim`, values in white/bright; green for success, yellow for waiting, red for failure.
- One blank line between boxes.

## Standard sections

1. Account box — email, id, currency, total earned, today, last claim.
2. `SYSTEM STATUS` — session, solver (`solver_line(cfg)`), captcha, faucet countdown, PTC ready/total, daily bonus progress.
3. `STATISTIK` — uptime, claims (+amount), PTC, bonus, error count.
4. `AKTIVITAS TERAKHIR` — last ~8 events, clipped to `BOX_WIDTH - 6`.
5. `🎮 MENU` — numbered list + `Enter = refresh · 0 = keluar`.

Optional: ASCII banner. Current user preference is **no ASCII banner**; start directly with the account box.

## LIVE mode (required for auto)

`LIVE = True` during `auto_loop()`:

- `log()` appends to the activity deque and to the log file, but does **not** print scrolling lines.
- Each iteration redraws the whole dashboard (`clear_screen()` + all boxes) then sleeps ~2s.
- Countdown is computed from `next_claim_at` timestamps on every redraw; never block in a local `time.sleep(duration)` loop that freezes the UI.
- Show the current sub-task in a status line (`Aktivitas · Turnstile [ptc] 1/6`, `PTC #54 menunggu 5s`).
- Do long jobs one unit per loop (PTC `limit=1`) so the UI still refreshes and faucet cooldowns are not missed.
- Progress helpers: `progress_bar(frac, width)`, `dot(ok)`, `clip(text, limit)`.

## Menu conventions

Numbered 1..N with the highest number reserved for "Login ulang". Typical set:

```
1 cek/refresh · 2 claim sekali · 3 auto faucet · 4 auto PTC · 5 daily bonus
6 ubah coin · 7 auto full · 8 riwayat · 9 pengaturan · 10 login ulang
```

## Config & secrets

- JSON file `<site>_config.json`; write `0600` (on `/storage/emulated/0` FUSE chmod is ignored — mention it, do not fight it).
- Nothing secret in the script: email, password, API key, cookies all live in config.
- First run prompts:
  - email (validate `user@host.tld`)
  - password via `getpass` if the site needs one
  - **solver picker** `ask_solver()` from `templates/solver_setup.py` — box
    `PILIH SOLVER` with 8 numbered options (HiraxGate, 2Captcha, CapSolver,
    CapMonster Cloud, Anti-Captcha, YesCaptcha, Custom URL + key, Lokal saja),
    key via `getpass`, validated with `check()`, saved with `apply_solver()`
    (see `references/solver-choice.md`). Never default silently.
- Non-TTY CLI: warn and exit instead of hanging on `input()`.
- Settings menu lets the user change each field, including **Ganti solver**
  (`ask_solver(current=...)`) and **Ubah API key**; deleting cookies forces a
  fresh login.
- SYSTEM STATUS shows the active solver via `solver_line(cfg)`.
- Save cookies back to config after every successful login.

## Logging

`<site>.log`, rotate at 2 MB to `.log.1`, format `YYYY-MM-DD HH:MM:SS [LVL] message`. Low-value detail (captcha angle, polling attempts) goes to the file only, not the activity panel.

## CLI

`--check`, `--claim`, `--ptc [n]`, `--bonus`, `--coin [CODE]`, `--history`, `--auto`, `--login`.
No args → interactive menu. Always print what was verified after each action.
