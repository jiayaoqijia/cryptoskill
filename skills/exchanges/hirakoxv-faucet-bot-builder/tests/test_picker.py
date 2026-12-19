#!/usr/bin/env python3
"""Tests for templates/solver_setup.py — run: python3 tests/test_picker.py

Scripted answers (fake input/getpass) + a local mock HTTP server; no real
network and no API keys.
"""
import importlib.util
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
sys.path.insert(0, f"{ROOT}/templates")
import solver_client as sc  # noqa: E402
import solver_setup as ss  # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        fails.append(name)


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

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/res.php":
            ok = q.get("key") == "GOOD"
            self._send(200, {"status": 1, "request": "3.14"} if ok and q.get("action") == "getbalance"
                       else ({"status": 0, "request": "ERROR_WRONG_USER_KEY"} if not ok else {"status": 1, "request": "TOK"}))
        else:
            self._send(404, {"detail": "Not Found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        p = urlparse(self.path).path
        if p == "/createTask":
            self._send(404, {"detail": "Not Found"})  # no task API on this mock
        else:
            self._send(404, {"detail": "Not Found"})


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"


class MockHTTP(BaseHTTPRequestHandler):
    """A second server that speaks the task API (CapSolver/CapMonster shape)."""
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
        self._send(404, {"detail": "Not Found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode() if n else "{}"
        try:
            b = json.loads(raw or "{}")
        except ValueError:
            b = {k: v[0] for k, v in parse_qs(raw).items()}
        p = urlparse(self.path).path
        if p == "/createTask":
            if not (b.get("task") or {}).get("type"):
                self._send(200, {"errorId": 12, "errorCode": "ERROR_INVALID_TASK_DATA"})
            else:
                self._send(200, {"errorId": 0, "taskId": "x"})
        elif p == "/getBalance":
            if b.get("clientKey") == "GOOD":
                self._send(200, {"errorId": 0, "balance": 2.5})
            else:
                self._send(200, {"errorId": 1, "errorCode": "ERROR_KEY_DOES_NOT_EXIST"})
        else:
            self._send(404, {"detail": "Not Found"})


msrv = ThreadingHTTPServer(("127.0.0.1", 0), MockHTTP)
MBASE = f"http://127.0.0.1:{msrv.server_address[1]}"
threading.Thread(target=msrv.serve_forever, daemon=True).start()


def run_picker(answers, secrets, check_flag=True, current=None, log=None):
    answers = list(answers)
    secrets = list(secrets)
    out_lines = []
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        if not answers:
            raise EOFError
        return answers.pop(0)

    def secret(prompt):
        prompts.append(prompt)
        if not secrets:
            raise EOFError
        return secrets.pop(0)

    res = ss.ask_solver(ask=ask, secret=secret, out=out_lines.append,
                        check=check_flag, current=current, log=log)
    run_picker.prompts = prompts
    return res, "\n".join(out_lines), answers, secrets


# 1. none
res, out, a, s = run_picker(["8"], [])
check("menu → 8 none", res and res["solver_provider"] == "none" and res["solver_api_key"] == "", res)

# 2. hiraxgate (ok=None accepted; no network)
res, out, a, s = run_picker(["1"], ["HXKEY123456"])
check("menu → 1 hiraxgate", res == {"solver_provider": "hiraxgate",
                                    "solver_web": "https://hxsolver-production.up.railway.app",
                                    "solver_api_key": "HXKEY123456",
                                    "solver_endpoint": "", "solver_kind": ""}, res)
check("hiraxgate note shown", "belum bisa diverifikasi" in out or "terbukti saat solve" in out, out)

# 3. invalid menu choice then 8
res, out, a, s = run_picker(["9", "x", "8"], [])
check("invalid choice re-prompts", res and res["solver_provider"] == "none" and "Pilih angka 1-8" in out, out)

# 4. empty key then valid key (hiraxgate)
res, out, a, s = run_picker(["1"], ["", "KEY2"], check_flag=False)
check("empty key re-prompts", res and res["solver_api_key"] == "KEY2" and "tidak boleh kosong" in out, (res, out))

# 5. custom → probe detects task → check OK via /getBalance
res, out, a, s = run_picker(["7", MBASE], ["GOOD"])
check("custom probe → task + check ok", res == {"solver_provider": "custom", "solver_web": MBASE,
                                                "solver_api_key": "GOOD", "solver_endpoint": MBASE,
                                                "solver_kind": "task"}, (res, out))
check("custom detected message", "dikenali sebagai API 'task'" in out and "saldo: 2.5" in out, out)

# 6. custom with invalid URL then valid, bad key → retry key (URL not re-asked) → good
res, out, a, s = run_picker(["7", "not a url", MBASE, "1"], ["BAD", "GOOD"])
check("custom invalid URL re-prompt then bad key retry", res and res["solver_kind"] == "task"
      and res["solver_api_key"] == "GOOD" and "URL tidak valid" in out and "Validasi gagal" in out
      and sum("URL endpoint solver" in p for p in run_picker.prompts) == 2, (res, out, run_picker.prompts))
check("all answers consumed (retry key)", not a and not s, (a, s))

# 7. custom unknown shape → choose 2captcha → bad key → choose provider lain → 8
res, out, a, s = run_picker(["7", BASE, "2", "2", "8"], ["BAD"], check_flag=True)
# answers: "7", BASE, shape "2"(2captcha), after fail "[2]" pilih provider lain, then "8"
check("custom unknown shape → 2captcha → fail → back to menu → none",
      res and res["solver_provider"] == "none" and "tidak merespons seperti API solver" in out
      and "Validasi gagal" in out and not a and not s, (res, out, a, s))

# 7b. custom unknown shape → 2captcha → bad key → retry key with SAME shape (no re-probe)
res, out, a, s = run_picker(["7", BASE, "2", "1"], ["BAD", "GOOD"])
check("custom retry key keeps chosen shape + no re-probe",
      res and res["solver_provider"] == "custom" and res["solver_kind"] == "2captcha"
      and res["solver_api_key"] == "GOOD" and out.count("BENTUK API ENDPOINT CUSTOM") == 1
      and not a and not s, (res, out, a, s))

# 8. known provider 2captcha against patched preset
old_site, old_api = sc.PRESETS["2captcha"]["site"], sc.PRESETS["2captcha"]["api"]
sc.PRESETS["2captcha"]["site"] = BASE
sc.PRESETS["2captcha"]["api"] = BASE
try:
    res, out, a, s = run_picker(["2"], ["GOOD"])
finally:
    sc.PRESETS["2captcha"]["site"], sc.PRESETS["2captcha"]["api"] = old_site, old_api
check("known provider 2captcha ok", res == {"solver_provider": "2captcha", "solver_web": BASE,
                                            "solver_api_key": "GOOD", "solver_endpoint": "",
                                            "solver_kind": ""}, (res, out))

# 9. cancellation
res, out, a, s = run_picker([], [])
check("EOF → None + Dibatalkan", res is None and "Dibatalkan" in out, out)

# 10. apply_solver + solver_line + mask
cfg = {"email": "a@b.c"}
ss.apply_solver(cfg, {"solver_provider": "custom", "solver_web": MBASE,
                      "solver_api_key": "GOODKEY12345", "solver_endpoint": MBASE,
                      "solver_kind": "task"})
check("apply_solver writes keys", cfg["solver_provider"] == "custom" and cfg["solver_kind"] == "task"
      and cfg["solver_api_key"] == "GOODKEY12345" and cfg["email"] == "a@b.c", cfg)
line = ss.solver_line(cfg)
check("solver_line custom", "Custom" in line and MBASE in line and "task" in line, line)
check("solver_line none", "Lokal saja" in ss.solver_line({"solver_provider": "none"}))
check("solver_line hiraxgate via web", "HiraxGate" in ss.solver_line({"solver_web": "https://hxsolver-production.up.railway.app"}))
check("mask_key", ss.mask_key("ABCDEFGHIJK") == "ABCD…JK" and ss.mask_key("short") == "•••••" and ss.mask_key("") == "", ss.mask_key("ABCDEFGHIJK"))
cfg2 = {}
ss.apply_solver(cfg2, {"solver_provider": "hiraxgate", "solver_web": "w", "solver_api_key": "k",
                       "solver_endpoint": "", "solver_kind": ""}, prefix="hcaptcha")
check("apply_solver prefix", cfg2 == {"hcaptcha_provider": "hiraxgate", "hcaptcha_web": "w",
                                      "hcaptcha_api_key": "k", "hcaptcha_endpoint": "",
                                      "hcaptcha_kind": ""}, cfg2)

# 11. non-TTY main guard
r = subprocess.run([sys.executable, f"{ROOT}/templates/solver_setup.py"], capture_output=True,
                   text=True, timeout=30, stdin=subprocess.DEVNULL)
check("main non-TTY returns 2", r.returncode == 2 and "terminal interaktif" in r.stderr, (r.returncode, r.stderr))

# 12. rendering has all 8 choices numbered
out = []
ss.render_solver_menu("capsolver", out.append)
txt = "\n".join(out)
check("menu renders 1..8 incl custom & lokal",
      all(f"[{i}]" in txt for i in range(1, 9)) and "Custom" in txt and "Lokal saja" in txt and "CapSolver" in txt, txt)

srv.shutdown()
msrv.shutdown()
print()
print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
