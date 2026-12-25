#!/usr/bin/env python3
"""Mock-server tests for solver_client.py — run: python3 tests/test_solver.py

No real network, no API keys: a local HTTP server emulates the HiraxGate,
2captcha and task-API (CapSolver / CapMonster / Anti-Captcha / YesCaptcha)
shapes, plus the custom-endpoint probe.
"""
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("solver_client", f"{ROOT}/scripts/solver_client.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

CALLS = []
RESULTS = {}   # taskId -> body
MODE = {"shape": "task", "expected_key": "GOOD"}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode() if n else ""
        try:
            return json.loads(raw) if raw else {}
        except ValueError:
            return {k: v[0] for k, v in parse_qs(raw).items()}

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        CALLS.append(("GET", u.path, q, dict(self.headers)))
        if u.path == "/result":
            self._send(200, {"status": "success", "value": "HX_TURNSTILE_TOKEN"})
        elif u.path == "/turnstile":
            if self.headers.get("X-API-Key") != MODE["expected_key"]:
                self._send(401, {"status": "error", "error": "unauthorized"})
            else:
                self._send(202, {"task_id": "t1"})
        elif u.path == "/res.php":
            if q.get("action") == "getbalance":
                if q.get("key") != MODE["expected_key"]:
                    self._send(200, {"status": 0, "request": "ERROR_WRONG_USER_KEY"})
                else:
                    self._send(200, {"status": 1, "request": "3.14"})
            elif q.get("key") != MODE["expected_key"]:
                self._send(200, {"status": 0, "request": "ERROR_WRONG_USER_KEY"})
            else:
                self._send(200, {"status": 1, "request": "2CAP_TOKEN"})
        else:
            self._send(404, {"detail": "Not Found"})

    def do_POST(self):
        u = urlparse(self.path)
        b = self._body()
        CALLS.append(("POST", u.path, b, dict(self.headers)))
        p = u.path
        if p == "/hcaptcha":
            if self.headers.get("X-API-Key") != MODE["expected_key"]:
                self._send(401, {"success": False, "error": "unauthorized"})
            else:
                self._send(200, {"success": True, "data": {"token": "HX_HCAPTCHA_TOKEN"}})
        elif p == "/recaptcha":
            if self.headers.get("X-API-Key") != MODE["expected_key"]:
                self._send(401, {"success": False, "error": "unauthorized"})
            else:
                self._send(200, {"success": True, "data": {"token": "HX_RECAPTCHA_TOKEN"}})
        elif p == "/solve":
            self._send(200, {"success": True, "data": {"token": "HX_SOLVE_TOKEN"}})
        elif p == "/in.php":
            if b.get("key") != MODE["expected_key"]:
                self._send(200, {"status": 0, "request": "ERROR_WRONG_USER_KEY"})
            else:
                self._send(200, {"status": 1, "request": "req123"})
        elif p == "/createTask":
            key = b.get("clientKey")
            if key != MODE["expected_key"]:
                self._send(200, {"errorId": 1, "errorCode": "ERROR_KEY_DOES_NOT_EXIST",
                                 "errorDescription": "bad key"})
                return
            if not (b.get("task") or {}).get("type"):
                self._send(200, {"errorId": 12, "errorCode": "ERROR_INVALID_TASK_DATA"})
                return
            self._send(200, {"errorId": 0, "taskId": "tid-1"})
        elif p == "/getTaskResult":
            sol = {"token": "TASK_TOKEN", "gRecaptchaResponse": "TASK_RECAPTCHA_TOKEN"}
            # token chosen by fixture
            sol = MODE.get("sol", sol)
            self._send(200, {"errorId": 0, "status": "ready", "solution": sol})
        elif p == "/getBalance":
            if b.get("clientKey") != MODE["expected_key"]:
                self._send(200, {"errorId": 1, "errorCode": "ERROR_KEY_DOES_NOT_EXIST"})
            else:
                self._send(200, {"errorId": 0, "balance": 1.5})
        else:
            self._send(404, {"detail": "Not Found"})


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        fails.append(name)


def last(path):
    for c in reversed(CALLS):
        if c[1] == path:
            return c
    return None


# --- resolve_provider / aliases / domains
for raw, want in [
    ("hiraxgate", "hiraxgate"), ("hxsolver", "hiraxgate"), ("hx", "hiraxgate"),
    ("https://hirax.my.id", "hiraxgate"),
    ("https://capsolver.com", "capsolver"), ("CAP", "capsolver"),
    ("https://2captcha.com/", "2captcha"), ("2captcha.com", "2captcha"),
    ("https://www.capmonster.cloud", "capmonster"), ("anti-captcha.com", "anticaptcha"),
    ("yescaptcha.com", "yescaptcha"),
    ("https://solver.example.com", "custom"), ("solver.example.com", "custom"),
]:
    check(f"resolve {raw!r}", sc.resolve_provider(raw) == want, sc.resolve_provider(raw))

# --- hiraxgate preset now works with kind hiraxgate
s = sc.Solver("hiraxgate", "GOOD")
check("Solver('hiraxgate').kind == hiraxgate", s.kind == "hiraxgate", s.kind)
check("Solver('hxsolver').kind alias", sc.Solver("hxsolver", "GOOD").provider == "hiraxgate")
check("kind override hxsolver accepted", sc.Solver("custom", "GOOD", endpoint=BASE, kind="hxsolver").kind == "hiraxgate")
try:
    sc.Solver("custom", "GOOD", endpoint=BASE, kind="bogus")
    check("bad kind raises", False)
except sc.SolverError:
    check("bad kind raises", True)

# auto(known domain) does not probe and uses preset api
s = sc.Solver.auto("https://capsolver.com", "GOOD")
check("auto(capsolver) preset", s.provider == "capsolver" and s.api == "https://api.capsolver.com" and s.kind == "task")
s = sc.Solver.auto("https://hirax.my.id", "GOOD")
check("auto(hirax.my.id) preset", s.provider == "hiraxgate" and s.kind == "hiraxgate" and s.api == "https://hirax.my.id", (s.provider, s.kind, s.api))
check("DOMAIN_MAP only has hirax.my.id host for hiraxgate",
      [h for h, p in sc.DOMAIN_MAP.items() if p == "hiraxgate"] == ["hirax.my.id"], sc.DOMAIN_MAP)
_sc = open(f"{ROOT}/scripts/solver_client.py").read()
_hx = open(f"{ROOT}/scripts/hx_client.py").read()
check("no old host strings in code",
      all(old not in _sc and old not in _hx for old in ("railway.app", "5a85ef89", "hiraxgate-production")))
check("hiraxgate preset + hx_client DEFAULT_BASE use hirax.my.id",
      sc.PRESETS["hiraxgate"]["api"] == "https://hirax.my.id"
      and sc.PRESETS["hiraxgate"]["site"] == "https://hirax.my.id"
      and __import__("re").search(r'DEFAULT_BASE = "https://hirax\.my\.id"', _hx) is not None)

# --- none / config
try:
    sc.Solver.from_config({"solver_provider": "none"})
    check("from_config none raises", False)
except sc.SolverError:
    check("from_config none raises", True)
cfg = {"solver_web": "https://capsolver.com", "solver_provider": "", "solver_api_key": "GOOD"}
check("from_config web capsolver", sc.Solver.from_config(cfg).provider == "capsolver")
cfg = {"solver_web": "https://hirax.my.id", "solver_api_key": "GOOD"}
s = sc.Solver.from_config(cfg)
check("from_config web hxsolver", s.provider == "hiraxgate" and s.kind == "hiraxgate")
cfg = {"solver_web": "https://my.solver.example.com", "solver_api_key": "GOOD", "solver_kind": "2captcha"}
s = sc.Solver.from_config(cfg)
check("from_config custom", s.provider == "custom" and s.api == "https://my.solver.example.com" and s.kind == "2captcha")
cfg = {"solver_provider": "hiraxgate", "solver_api_key": "GOOD", "solver_kind": "hxsolver"}
check("from_config kind hxsolver alias", sc.Solver.from_config(cfg).kind == "hiraxgate")

# --- hiraxgate solve paths against mock
s = sc.Solver("hiraxgate", "GOOD", endpoint=BASE, poll=0.01, solve_timeout=2)
tok = s.hcaptcha("sk", "https://site/faucet")
c = last("/hcaptcha")
check("hx hcaptcha token", tok == "HX_HCAPTCHA_TOKEN", tok)
check("hx hcaptcha payload", c[2] == {"sitekey": "sk", "url": "https://site/faucet", "real": 0} and c[3].get("X-API-Key") == "GOOD", c)
tok = s.recaptcha("sk", "https://site/login")
c = last("/recaptcha")
check("hx recaptcha v2 token", tok == "HX_RECAPTCHA_TOKEN", tok)
check("hx recaptcha v2 payload", c[2] == {"sitekey": "sk", "url": "https://site/login"}, c[2])
tok = s.recaptcha("sk", "https://site/login", action="login", version="v3", min_score=0.5)
c = last("/recaptcha")
check("hx recaptcha v3 token", tok == "HX_RECAPTCHA_TOKEN", tok)
check("hx recaptcha v3 payload", c[2] == {"sitekey": "sk", "url": "https://site/login", "type": "v3", "action": "login"}, c[2])
tok = s.turnstile("sk", "https://site/ptc", action="ptc")
c = last("/turnstile")
check("hx turnstile token", tok == "HX_TURNSTILE_TOKEN", tok)
check("hx turnstile query", c[2] == {"url": "https://site/ptc", "sitekey": "sk", "real": "0", "action": "ptc"}, c[2])
check("hx check() ok None", s.check()["ok"] is None)

# bad key → fatal, no retry storm (401 → HTTP error, not fatal clue? 401 is fatal clue → 1 attempt)
CALLS.clear()
s_bad = sc.Solver("hiraxgate", "BAD", endpoint=BASE, poll=0.01, solve_timeout=1)
tok = s_bad.hcaptcha("sk", "https://site/faucet", attempts=3)
check("hx bad key → None + fatal", tok is None and "401" in (s_bad.last_error or ""), s_bad.last_error)
check("hx bad key → 1 attempt", sum(1 for c in CALLS if c[1] == "/hcaptcha") == 1)

# --- 2captcha paths
s2 = sc.Solver("2captcha", "GOOD", endpoint=BASE, poll=0.01, solve_timeout=2)
CALLS.clear()
check("2cap check ok", s2.check()["ok"] is True and s2.check()["balance"] == "3.14", s2.check())
tok = s2.hcaptcha("sk", "https://site/faucet")
c = last("/in.php")
check("2cap hcaptcha token", tok == "2CAP_TOKEN", tok)
check("2cap hcaptcha form", c[2]["method"] == "hcaptcha" and c[2]["sitekey"] == "sk" and c[2]["pageurl"] == "https://site/faucet" and "action" not in c[2], c[2])
tok = s2.turnstile("sk", "https://site/ptc", action="ptc")
c = last("/in.php")
check("2cap turnstile form", c[2]["method"] == "turnstile" and c[2]["action"] == "ptc", c[2])
CALLS.clear()
tok = s2.recaptcha("sk", "https://site/login")
c = last("/in.php")
check("2cap recaptcha v2 form", c[2]["method"] == "userrecaptcha" and c[2]["googlekey"] == "sk" and "sitekey" not in c[2] and "action" not in c[2] and "version" not in c[2], c[2])
tok = s2.recaptcha("sk", "https://site/login", action="login", version="v3", min_score=0.4)
c = last("/in.php")
check("2cap recaptcha v3 form", c[2]["method"] == "userrecaptcha" and c[2]["googlekey"] == "sk" and c[2]["version"] == "v3" and c[2]["action"] == "login" and float(c[2]["min_score"]) == 0.4, c[2])
s2bad = sc.Solver("2captcha", "BAD", endpoint=BASE, poll=0.01, solve_timeout=1)
check("2cap bad key check false", s2bad.check()["ok"] is False)
check("2cap bad key fatal", s2bad.hcaptcha("sk", "https://x", attempts=3) is None)

# --- task providers
for pid, hcap, ts, rv2, rv3, mode in [
    ("capsolver", "HCaptchaTaskProxyLess", "AntiTurnstileTaskProxyLess", "ReCaptchaV2TaskProxyLess", "ReCaptchaV3TaskProxyLess", "metadata"),
    ("capmonster", "HCaptchaTaskProxyless", "TurnstileTaskProxyless", "RecaptchaV2TaskProxyless", "RecaptchaV3TaskProxyless", "task"),
    ("anticaptcha", "HCaptchaTaskProxyless", "TurnstileTaskProxyless", "RecaptchaV2TaskProxyless", "RecaptchaV3TaskProxyless", "task"),
    ("yescaptcha", "HCaptchaTaskProxyless", "TurnstileTaskProxyless", "RecaptchaV2TaskProxyless", "RecaptchaV3TaskProxyless", "task"),
]:
    MODE["sol"] = {"token": "TASK_TOKEN"}
    st = sc.Solver(pid, "GOOD", endpoint=BASE, poll=0.01, solve_timeout=2)
    check(f"{pid} check ok", st.check()["ok"] is True and st.check()["balance"] == 1.5)
    CALLS.clear()
    tok = st.hcaptcha("sk", "https://site/faucet")
    c = last("/createTask")
    check(f"{pid} hcaptcha type", tok == "TASK_TOKEN" and c[2]["task"]["type"] == hcap and c[2]["clientKey"] == "GOOD", c[2])
    tok = st.turnstile("sk", "https://site/ptc", action="ptc")
    c = last("/createTask")
    t = c[2]["task"]
    ok = t["type"] == ts and t["websiteURL"] == "https://site/ptc" and t["websiteKey"] == "sk"
    if mode == "metadata":
        ok = ok and t.get("metadata") == {"action": "ptc"} and "action" not in t
    else:
        ok = ok and t.get("action") == "ptc" and "metadata" not in t
    check(f"{pid} turnstile task payload", ok, t)
    MODE["sol"] = {"gRecaptchaResponse": "TASK_RECAPTCHA_TOKEN"}
    tok = st.recaptcha("sk", "https://site/login")
    c = last("/createTask")
    t = c[2]["task"]
    check(f"{pid} recaptcha v2", tok == "TASK_RECAPTCHA_TOKEN" and t["type"] == rv2 and "pageAction" not in t and "minScore" not in t, t)
    tok = st.recaptcha("sk", "https://site/login", action="login", version="v3", min_score=0.7)
    c = last("/createTask")
    t = c[2]["task"]
    check(f"{pid} recaptcha v3", tok == "TASK_RECAPTCHA_TOKEN" and t["type"] == rv3 and t.get("pageAction") == "login" and t.get("minScore") == 0.7 and "action" not in t, t)
    bad = sc.Solver(pid, "BAD", endpoint=BASE, poll=0.01, solve_timeout=1)
    res = bad.check()
    check(f"{pid} bad key check", res["ok"] is False and "ERROR_KEY_DOES_NOT_EXIST" in str(res["raw"]), res)
    CALLS.clear()
    tok = bad.hcaptcha("sk", "https://site/faucet", attempts=3)
    check(f"{pid} bad key fatal 1 attempt", tok is None and sum(1 for c in CALLS if c[1] == "/createTask") == 1, bad.last_error)

# --- probing (shape detection) against mock
# /createTask returns JSON for any POST (even empty task) in this mock → for "task" shape.
# Build a probe-specific behavior by controlling MODE
orig_post = H.do_POST


def make_shape(shape):
    """Return a handler class that only implements `shape`'s endpoints."""
    class P(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if shape == "hiraxgate" and urlparse(self.path).path == "/turnstile":
                self._send(422, {"detail": [{"type": "missing", "loc": ["query", "url"]}]})
            else:
                self._send(404, {"detail": "Not Found"})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                self.rfile.read(n)
            p = urlparse(self.path).path
            if shape == "task" and p == "/createTask":
                self._send(200, {"errorId": 12, "errorCode": "ERROR_INVALID_TASK_DATA"})
            elif shape == "2captcha" and p == "/in.php":
                self._send(200, {"status": 0, "request": "ERROR_WRONG_USER_KEY"})
            else:
                self._send(404, {"detail": "Not Found"})
    return P


for shape in ("task", "2captcha", "hiraxgate"):
    psrv = ThreadingHTTPServer(("127.0.0.1", 0), make_shape(shape))
    threading.Thread(target=psrv.serve_forever, daemon=True).start()
    pbase = f"http://127.0.0.1:{psrv.server_address[1]}"
    logs = []
    s = sc.Solver.auto(pbase, "GOOD", log=logs.append)
    check(f"probe {shape}", s.provider == "custom" and s.kind == shape and s.api == pbase, (s.kind, logs))
    s = sc.Solver.from_args(pbase, "GOOD", kind="task")
    check(f"explicit kind {shape}-server → task", s.kind == "task")
    # explicit kind skips probe
    logs.clear()
    s = sc.Solver.from_args(pbase, "GOOD", kind="2captcha", log=logs.append)
    check(f"explicit kind skips probe ({shape})", s.kind == "2captcha" and not logs, logs)
    psrv.shutdown()

# --- CLI smoke
def run_cli(*args, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run([sys.executable, f"{ROOT}/scripts/solver_client.py", *args],
                          capture_output=True, text=True, timeout=30, env=e)

r = run_cli("--list")
check("cli --list exit 0 + 7 providers", r.returncode == 0 and len([l for l in r.stdout.splitlines() if l.strip()]) == 7, r.stdout + r.stderr)
r = run_cli("--web", BASE, "--key", "GOOD", "--kind", "task", "--check")
check("cli --web mock --kind task --check", r.returncode == 0 and "'ok': True" in r.stdout, r.stdout + r.stderr)
r = run_cli("--web", BASE, "--key", "GOOD", "--kind", "2captcha", "--check")
check("cli --web mock --kind 2captcha --check", r.returncode == 0 and "3.14" in r.stdout, r.stdout + r.stderr)
r = run_cli("--web", BASE, "--key", "GOOD", "--kind", "2captcha", "--turnstile", "sk", "https://site/ptc", "ptc")
check("cli turnstile via explicit kind", r.returncode == 0 and r.stdout.strip() == "2CAP_TOKEN", r.stdout + r.stderr)
r = run_cli("--web", BASE, "--key", "GOOD", "--kind", "hiraxgate", "--recaptcha", "sk", "https://site/login", "login", "--version", "v3")
check("cli recaptcha v3 via hiraxgate", r.returncode == 0 and r.stdout.strip() == "HX_RECAPTCHA_TOKEN", r.stdout + r.stderr)
r = run_cli("--web", BASE, "--key", "GOOD", "--kind", "task", "--recaptcha", "sk", "https://site/login")
check("cli recaptcha v2 via task", r.returncode == 0 and r.stdout.strip() == "TASK_RECAPTCHA_TOKEN", r.stdout + r.stderr)
r = run_cli("--provider", "hiraxgate", "--key", "GOOD", "--check", env={"SOLVER_API_KEY": ""})
check("cli --provider hiraxgate --check (no network)", r.returncode == 0 and "'ok': None" in r.stdout, r.stdout + r.stderr)
r = run_cli("--provider", "custom", "--key", "GOOD")
check("cli --provider custom without URL fails cleanly", r.returncode == 2 and "butuh URL" in r.stderr, r.stdout + r.stderr)
r = run_cli("--provider", "bogusname", "--key", "GOOD")
check("cli unknown provider fails cleanly", r.returncode == 2 and "tidak dikenal" in r.stderr, r.stdout + r.stderr)
r = run_cli("--provider", "capsolver", "--web", "https://2captcha.com", "--key", "GOOD", "--check")
check("cli --provider overrides --web (capsolver)", r.returncode in (0, 1) and "CapSolver" in r.stderr and "diabaikan" in r.stderr, r.stdout + r.stderr)

srv.shutdown()
print()
print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
