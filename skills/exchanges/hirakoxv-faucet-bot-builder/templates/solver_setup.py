#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pemilih solver provider (HIRAXCH box) — untuk bot baru & menu Pengaturan.

Copy file ini bersama `solver_client.py` ke folder bot, lalu:

    from solver_setup import ask_solver, apply_solver, solver_line

    if cfg.get("solver_provider") is None:          # first run
        apply_solver(cfg, ask_solver(current=cfg.get("solver_provider")))
        simpan_config()

    # menu Pengaturan → "Ganti solver": panggil ask_solver(current=...) lagi
    # SYSTEM STATUS box → solver_line(cfg)

Atau jalankan langsung di terminal untuk mencoba / memilih solver:

    python3 solver_setup.py              # pilih → validasi → cetak blok config
    python3 solver_setup.py --no-check   # tanpa cek saldo/key

Pilihan: HiraxGate, 2Captcha, CapSolver, CapMonster Cloud, Anti-Captcha,
YesCaptcha, Custom/self-hosted (URL + key, bentuk API diprobe), atau
"Lokal saja" (tanpa solver berbayar — hanya captcha lokal rotation/emoji).

Credit: @hirakox.
"""

import argparse
import getpass
import json
import os
import sys

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    G = Fore.GREEN + Style.BRIGHT
    C = Fore.CYAN + Style.BRIGHT
    M = Fore.MAGENTA + Style.BRIGHT
    Y = Fore.YELLOW + Style.BRIGHT
    R = Fore.RED + Style.BRIGHT
    W = Fore.WHITE + Style.BRIGHT
    DIM = Style.DIM
    RESET = Style.RESET_ALL
except ImportError:  # bot tetap jalan tanpa colorama
    G = C = M = Y = R = W = DIM = RESET = ""

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(_HERE, "..", "scripts"), _HERE):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

from solver_client import (Solver, SolverError, PRESETS,  # noqa: E402
                           normalize_url, resolve_provider)

BOX_WIDTH = 56

# (provider id, label, keterangan)
SOLVER_MENU = [
    ("hiraxgate", "HiraxGate", "default · key dari dashboard Hirax Solver"),
    ("2captcha", "2Captcha", "2captcha.com · API key 32 hex"),
    ("capsolver", "CapSolver", "capsolver.com · API key CAP-..."),
    ("capmonster", "CapMonster Cloud", "capmonster.cloud · API key"),
    ("anticaptcha", "Anti-Captcha", "anti-captcha.com · API key"),
    ("yescaptcha", "YesCaptcha", "yescaptcha.com · clientKey"),
    ("custom", "Custom / self-hosted", "URL + API key · bentuk API diprobe"),
    ("none", "Lokal saja (tanpa solver)", "rotation / emoji saja"),
]

SHAPE_MENU = [
    ("task", "createTask / getTaskResult  (CapSolver/CapMonster-style)"),
    ("2captcha", "in.php / res.php  (2Captcha-style)"),
    ("hiraxgate", "X-API-Key header · /hcaptcha /recaptcha /turnstile"),
]

CONFIG_FIELDS = ("solver_provider", "solver_web", "solver_api_key",
                 "solver_endpoint", "solver_kind")


# ------------------------------------------------------------------
# box helpers (sama dengan templates/ui_scaffold.py; disalin agar file ini
# bisa dipakai mandiri di dalam bot)
# ------------------------------------------------------------------
def box_top(width=BOX_WIDTH, color=C):
    return color + "╭" + "─" * width + "╮" + RESET


def box_mid(width=BOX_WIDTH, color=C):
    return color + "├" + "─" * width + "┤" + RESET


def box_bot(width=BOX_WIDTH, color=C):
    return color + "╰" + "─" * width + "╯" + RESET


def _visible_len(s):
    import re
    s = re.sub(r"\x1b\[[0-9;]*m", "", s)
    return len(s)


def box_line(text="", width=BOX_WIDTH, color=C):
    pad = max(0, width - _visible_len(text))
    return color + "│" + RESET + text + " " * pad + color + "│" + RESET


def box_center(text, width=BOX_WIDTH, color=C):
    pad = max(0, width - _visible_len(text))
    return (color + "│" + RESET + " " * (pad // 2) + text
            + " " * (pad - pad // 2) + color + "│" + RESET)


# ------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------
def mask_key(key):
    key = (key or "").strip()
    if not key:
        return ""
    if len(key) <= 8:
        return "•" * len(key)
    return f"{key[:4]}…{key[-2:]}"


def provider_number(provider):
    for i, (pid, _label, _sub) in enumerate(SOLVER_MENU, 1):
        if pid == (provider or "").strip().lower():
            return i
    return None


def render_solver_menu(current=None, out=print):
    """Cetak kotak menu PILIH SOLVER (1..8)."""
    cur = (current or "").strip().lower()
    lines = [C + box_top() + RESET,
             box_center(f"{W}🔐  PILIH SOLVER{RESET}"),
             box_mid()]
    for i, (pid, label, sub) in enumerate(SOLVER_MENU, 1):
        mark = f"{G}●{RESET}" if pid == cur else " "
        lines.append(box_line(
            f" {mark} {M}[{i}]{RESET} {W}{label}{RESET} {DIM}· {sub}{RESET}"))
    lines.append(box_mid())
    lines.append(box_line(f"  {DIM}Key disimpan di config, tidak di dalam script.{RESET}"))
    lines.append(box_bot() + RESET)
    out("")
    for ln in lines:
        out("  " + ln)
    out("")


def render_shape_menu(out=print):
    lines = [C + box_top() + RESET,
             box_center(f"{W}🔎  BENTUK API ENDPOINT CUSTOM{RESET}"),
             box_mid()]
    for i, (kind, label) in enumerate(SHAPE_MENU, 1):
        lines.append(box_line(f"  {M}[{i}]{RESET} {W}{kind}{RESET} {DIM}· {label}{RESET}"))
    lines.append(box_bot() + RESET)
    out("")
    for ln in lines:
        out("  " + ln)
    out("")


def solver_line(cfg=None, prefix="solver", provider=None):
    """Satu baris untuk SYSTEM STATUS box, mis. 'HiraxGate' / 'Custom (url · task)'."""
    if provider is None:
        cfg = cfg or {}
        provider = (cfg.get(f"{prefix}_provider") or "").strip().lower()
        web = (cfg.get(f"{prefix}_web") or "").strip()
        if not provider and web:
            provider = resolve_provider(web)
    provider = (provider or "hiraxgate").strip().lower()
    if provider == "none":
        return f"{Y}Lokal saja{RESET} {DIM}(tanpa solver berbayar){RESET}"
    if provider == "custom":
        cfg = cfg or {}
        ep = cfg.get(f"{prefix}_endpoint") or cfg.get(f"{prefix}_web") or "?"
        kind = cfg.get(f"{prefix}_kind") or "task"
        return f"{W}Custom{RESET} {DIM}({ep} · {kind}){RESET}"
    label = PRESETS.get(provider, {}).get("label", provider)
    return f"{W}{label}{RESET}"


def apply_solver(cfg, values, prefix="solver"):
    """Tulis hasil ask_solver() ke dict config bot. Return cfg."""
    for field in CONFIG_FIELDS:
        key = field if prefix == "solver" else field.replace("solver_", f"{prefix}_", 1)
        cfg[key] = values.get(field, "")
    return cfg


# ------------------------------------------------------------------
# interactive picker
# ------------------------------------------------------------------
class _Abort(Exception):
    pass


def _read(ask, prompt, default=""):
    try:
        raw = ask(prompt)
    except (EOFError, KeyboardInterrupt):
        raise _Abort()
    raw = (raw or "").strip()
    return raw if raw else default


def _read_secret(secret, prompt):
    try:
        raw = secret(prompt)
    except (EOFError, KeyboardInterrupt):
        raise _Abort()
    return (raw or "").strip()


def _ask_key(ask, secret, out, label):
    while True:
        key = _read_secret(secret, f"  API key {label} (input tersembunyi) › ")
        if key:
            return key
        out(f"  {R}API key tidak boleh kosong.{RESET}")


def _ask_custom_url(ask, out):
    while True:
        url = _read(ask, f"  {C}URL endpoint solver{RESET} {DIM}(mis. https://solver.example.com){RESET} › ")
        if not url:
            out(f"  {R}URL tidak boleh kosong.{RESET}")
            continue
        low = url.lower()
        if "://" not in low and "." not in low and not low.startswith("localhost"):
            out(f"  {R}URL tidak valid: {url}{RESET}")
            continue
        return normalize_url(url)


def _ask_shape(ask, out):
    render_shape_menu(out)
    while True:
        ch = _read(ask, f"  {C}Bentuk API{RESET} {DIM}[1-3]{RESET} › ", "")
        if ch in ("1", "2", "3"):
            return SHAPE_MENU[int(ch) - 1][0]
        out(f"  {R}Pilih 1, 2, atau 3.{RESET}")


def _probe_custom(url, key, out, log):
    """Probe endpoint custom tanpa membuat task berbayar → kind atau None."""
    try:
        probe = Solver("custom", key, endpoint=url, log=log)
        found = probe.probe()
    except SolverError as exc:
        out(f"  {R}Probe gagal: {exc}{RESET}")
        return None
    if len(found) == 1:
        out(f"  {G}✔ Endpoint dikenali sebagai API '{found[0]}'.{RESET}")
        return found[0]
    if not found:
        out(f"  {Y}Endpoint tidak merespons seperti API solver yang dikenal.{RESET}")
    else:
        out(f"  {Y}Bentuk API ambigu: {', '.join(found)}.{RESET}")
    return None


def ask_solver(ask=input, secret=getpass.getpass, out=print, check=True,
               current=None, log=None):
    """Tampilkan menu solver dan kembalikan blok config solver_*.

    ask(prompt) -> str, secret(prompt) -> str, out(text) -> None dapat
    diganti untuk pengujian. Return None kalau dibatalkan (Ctrl+C/EOF).
    """
    cur = (current or "").strip().lower()
    if cur not in [m[0] for m in SOLVER_MENU]:
        cur = ""
    default_choice = str(provider_number(cur) or 1)

    try:
        while True:
            render_solver_menu(cur, out)
            ch = _read(ask, f"  {C}Pilih solver{RESET} {DIM}[1-8, default {default_choice}]{RESET} › ",
                       default_choice)
            if ch not in [str(i) for i in range(1, 9)]:
                out(f"  {R}Pilih angka 1-8.{RESET}")
                continue
            pid = SOLVER_MENU[int(ch) - 1][0]

            if pid == "none":
                out(f"\n  {Y}Solver berbayar dinonaktifkan (lokal saja).{RESET}")
                out(f"  {DIM}Bot hanya bisa menangani captcha lokal (rotation/emoji).{RESET}\n")
                return {"solver_provider": "none", "solver_web": "",
                        "solver_api_key": "", "solver_endpoint": "",
                        "solver_kind": ""}

            # --- pilih ulang key kalau validasi gagal (URL & bentuk API tetap)
            values = None
            web, endpoint, kind = "", "", ""
            probed = False
            while values is None:
                if pid == "custom":
                    if not web:
                        web = _ask_custom_url(ask, out)
                        endpoint = web
                    key = _ask_key(ask, secret, out, "custom")
                    if not probed:
                        detected = _probe_custom(web, key, out, log)
                        kind = detected or _ask_shape(ask, out)
                        probed = True
                else:
                    web = PRESETS[pid]["site"]
                    label = PRESETS[pid]["label"]
                    key = _ask_key(ask, secret, out, label)

                try:
                    s = Solver.from_args(pid if pid != "custom" else "custom",
                                         key, endpoint=endpoint or None,
                                         kind=kind or None, log=log)
                except SolverError as exc:
                    out(f"  {R}✖ {exc}{RESET}")
                    return None

                if not check:
                    values = {"solver_provider": pid, "solver_web": web,
                              "solver_api_key": key, "solver_endpoint": endpoint,
                              "solver_kind": kind}
                    break

                out(f"  {DIM}Memeriksa key ke {s.describe()} …{RESET}")
                res = s.check()
                if res.get("ok") is True:
                    bal = res.get("balance")
                    extra = f" · saldo: {bal}" if bal is not None else ""
                    out(f"  {G}✔ Key valid{extra}{RESET}")
                    values = {"solver_provider": pid, "solver_web": web,
                              "solver_api_key": key, "solver_endpoint": endpoint,
                              "solver_kind": kind if pid == "custom" else ""}
                elif res.get("ok") is None:
                    note = res.get("note") or "key belum bisa diverifikasi sekarang"
                    out(f"  {Y}ℹ {note}{RESET}")
                    out(f"  {DIM}Key akan terbukti saat solve pertama berhasil.{RESET}")
                    values = {"solver_provider": pid, "solver_web": web,
                              "solver_api_key": key, "solver_endpoint": endpoint,
                              "solver_kind": kind if pid == "custom" else ""}
                else:
                    out(f"  {R}✖ Validasi gagal: {res.get('raw')}{RESET}")
                    again = _read(ask, f"  {C}[1]{RESET} coba key lagi  {C}[2]{RESET} pilih provider lain › ", "1")
                    if again == "2":
                        break  # balik ke menu provider
                    out(f"  {DIM}Ulangi input untuk {pid} …{RESET}")

            if values is not None:
                out("")
                return values
    except _Abort:
        out("\n  Dibatalkan.")
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pemilih solver provider (HIRAXCH)")
    ap.add_argument("--no-check", action="store_true",
                    help="jangan cek key/saldo ke provider")
    ap.add_argument("--current", default=None,
                    help="provider yang sedang dipakai (untuk tanda ●)")
    a = ap.parse_args(argv)

    if not sys.stdin.isatty():
        print("Butuh terminal interaktif (TTY). Jalankan langsung di Termux/terminal, "
              "atau minta agent menampilkan menu bernomor di chat.", file=sys.stderr)
        return 2

    values = ask_solver(check=not a.no_check, current=a.current)
    if values is None:
        return 130
    shown = dict(values)
    if shown.get("solver_api_key"):
        shown["solver_api_key"] = mask_key(shown["solver_api_key"])
    print("  Blok config (API key disamarkan):")
    print(json.dumps(shown, indent=2, ensure_ascii=False))
    print("  Salin dengan apply_solver(cfg, values) di bot — key asli tidak dicetak.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
