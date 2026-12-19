#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HIRAXCH UI scaffold — copy into a new bot and replace the fake data.

Demo:  python3 ui_scaffold.py
Shows: boxes, dashboard sections, menu, LIVE redraw loop, activity panel.

Credit: @hirakox.
"""

import os
import re
import shutil
import sys
import time
import unicodedata
from collections import deque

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
except ImportError:
    G = C = M = Y = R = W = DIM = RESET = ""

BOX_WIDTH = 56
LIVE = False
ACTIVITY = deque(maxlen=40)
NOW = {"msg": "idle"}
STATS = {"start": time.time(), "ok": 0, "err": 0}


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def term_width():
    return shutil.get_terminal_size((80, 24)).columns


def disp_len(s):
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in s)


def strip_ansi(s):
    return re.sub(r"\x1b\[[0-9;]*m", "", s)


def pad_right(text, width):
    return text + " " * max(0, width - disp_len(strip_ansi(text)))


def clip(text, limit):
    out, width = "", 0
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if width + w > limit:
            break
        out += ch
        width += w
    return out + ("…" if len(out) < len(text) else "")


def box_top(width=BOX_WIDTH, color=C): return color + "╭" + "─" * width + "╮" + RESET
def box_mid(width=BOX_WIDTH, color=C): return color + "├" + "─" * width + "┤" + RESET
def box_bot(width=BOX_WIDTH, color=C): return color + "╰" + "─" * width + "╯" + RESET
def box_line(text="", width=BOX_WIDTH, color=C):
    return color + "│" + RESET + pad_right(text, width) + color + "│" + RESET
def box_center(text, width=BOX_WIDTH, color=C):
    pad = max(0, width - disp_len(strip_ansi(text)))
    return color + "│" + RESET + " " * (pad // 2) + text + " " * (pad - pad // 2) + color + "│" + RESET


def margin():
    return " " * max(0, (term_width() - BOX_WIDTH - 2) // 2)


def print_box(lines):
    for line in lines:
        print(margin() + line)


def progress_bar(frac, width=10, color=G):
    frac = max(0.0, min(1.0, float(frac or 0)))
    fill = int(round(frac * width))
    return f"{color}{'█' * fill}{DIM}{'░' * (width - fill)}{RESET}"


def dot(ok):
    return f"{G}●{RESET}" if ok else f"{R}●{RESET}"


def log(level, msg):
    ACTIVITY.append((level, strip_ansi(str(msg))))
    if not LIVE:
        ts = time.strftime("%H:%M:%S")
        icons = {"OK": f"{G}✔", "ERR": f"{R}✖", "WARN": f"{Y}!", "SYS": f"{M}⚙"}
        print(f"{margin()}{DIM}[{ts}]{RESET} {icons.get(level, C + 'ℹ')}{RESET} {msg}")


def prompt_line(text, default=None):
    hint = f"{DIM} [{default}]{RESET}" if default is not None else ""
    raw = input(margin() + "  " + f"{C}{text}{RESET}{hint} › ").strip()
    return raw if raw else (default or "")


# ------------------------------------------------------------------
# Replace this fake snapshot with a real client.snapshot()
# ------------------------------------------------------------------
def fake_snapshot():
    return {
        "user": {"email": "you@example.com", "id": 123, "preferred_currency": "LTC",
                 "total_earned_usd": "0.00123000", "last_faucet_claim_at": "2026-12-15T07:00:00.000Z"},
        "faucet": {"cooldown_minutes": 2, "time_remaining_seconds": 45},
        "bonus": {"earned_today": 0.00123, "threshold": 0.01, "can_claim": False, "already_claimed": False},
        "ptc": [{"id": 1, "can_view": True}, {"id": 2, "can_view": False}],
    }


def fmt_usd(v, d=5):
    try:
        return f"${float(v):.{d}f}"
    except (TypeError, ValueError):
        return "$?"


def render(snap):
    clear_screen()
    user = snap["user"]
    faucet = snap["faucet"]
    bonus = snap["bonus"]
    ptc = snap["ptc"]
    left = int(faucet.get("time_remaining_seconds") or 0)
    cooldown = int(faucet.get("cooldown_minutes") or 2) * 60
    frac = float(bonus.get("earned_today") or 0) / float(bonus.get("threshold") or 1)

    print_box([
        C + box_top() + RESET,
        box_center(f"{W}👤  PLAYER DASHBOARD{RESET}"),
        box_mid(),
        box_line(f"  {C}Email{RESET}     {W}{user['email']}{RESET}   {dot(True)}"),
        box_line(f"  {C}ID{RESET}        {W}{user['id']}{RESET} {DIM}·{RESET} {W}{user['preferred_currency']}{RESET}"),
        box_line(f"  {C}Earned{RESET}    {G}{fmt_usd(user['total_earned_usd'])}{RESET}"),
        box_bot() + RESET,
    ])
    print()
    print_box([
        C + box_top() + RESET,
        box_center(f"{W}⚙  SYSTEM STATUS{RESET}"),
        box_mid(),
        box_line(f"  🚰 {C}Faucet{RESET}    "
                 + (f"{G}SIAP{RESET}" if left <= 0 else f"{Y}{left}s{RESET}")
                 + f"   {progress_bar(1 - left / max(1, cooldown))}"),
        box_line(f"  🖱 {C}PTC{RESET}       {W}{sum(1 for c in ptc if c.get('can_view'))}{RESET}{DIM}/{len(ptc)} siap{RESET}"),
        box_line(f"  🎁 {C}Bonus{RESET}     {progress_bar(frac)}  {DIM}{fmt_usd(bonus['earned_today'])} / {fmt_usd(bonus['threshold'])}{RESET}"),
        box_line(f"  ⚡ {C}Aktivitas{RESET} {DIM}{clip(NOW['msg'], 30)}{RESET}"),
        box_bot() + RESET,
    ])
    print()
    lines = [C + box_top() + RESET,
             box_center(f"{W}📜  AKTIVITAS TERAKHIR{RESET}"),
             box_mid()]
    for lvl, msg in list(ACTIVITY)[-6:]:
        lines.append(box_line(f"  {clip(msg, BOX_WIDTH - 6)}"))
    lines.append(box_bot() + RESET)
    print_box(lines)
    print()


MENU = ["1 cek / refresh", "2 claim", "3 auto loop", "0 keluar"]


def menu():
    print_box([C + box_top() + RESET,
               box_center(f"{W}🎮  MENU{RESET}"),
               box_mid()]
              + [box_line(f"  {M}[{m[0]}]{RESET} {m[2:]}") for m in MENU]
              + [box_line(""), box_line(f"  {DIM}0 = keluar{RESET}"), box_bot() + RESET])
    print()


def auto_loop(snapshot_fn):
    global LIVE
    LIVE = True
    try:
        while True:
            snap = snapshot_fn()
            render(snap)
            print(margin() + f"{DIM}Ctrl+C untuk berhenti{RESET}")
            NOW["msg"] = "menunggu cooldown"
            time.sleep(2)
    except KeyboardInterrupt:
        LIVE = False
        print()
        log("INFO", "auto dihentikan")
    finally:
        LIVE = False


def main():
    log("SYS", "scaffold aktif")
    while True:
        render(fake_snapshot())
        menu()
        ch = prompt_line("Pilih", "1")
        if ch == "0":
            return 0
        if ch == "3":
            auto_loop(fake_snapshot)
        elif ch == "2":
            log("OK", "claim +$0.00010 (contoh)")
        time.sleep(0.3)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        sys.exit(130)
