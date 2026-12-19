#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Provider-agnostic captcha solver client.

One interface, many providers. Adding a provider that follows an existing API
shape means adding one entry to `PRESETS`; a totally new API shape needs a
small `_solve_*` method.

    from solver_client import Solver

    s = Solver.from_config(cfg)          # provider/key/endpoint from config
    s = Solver("capsolver", "CAP-xxxx")  # or explicitly
    s = Solver.from_args("https://capsolver.com", "CAP-xxxx")  # web/domain/alias
    tok = s.hcaptcha(sitekey, "https://site/faucet")
    tok = s.turnstile(sitekey, "https://site/ptc", action="ptc")
    tok = s.recaptcha(sitekey, "https://site/login", version="v2")
    tok = s.recaptcha(sitekey, "https://site/login", action="login", version="v3")
    print(s.check())                     # balance / key validity

CLI:

    python3 solver_client.py --list
    python3 solver_client.py --web https://capsolver.com --key CAP-xxx --check
    python3 solver_client.py --provider capsolver --key CAP-xxx --check
    python3 solver_client.py --provider 2captcha --key xxx --turnstile SITEKEY URL ptc
    python3 solver_client.py --web https://capsolver.com --key CAP-xxx --recaptcha SITEKEY URL
    python3 solver_client.py --web https://capsolver.com --key CAP-xxx --recaptcha SITEKEY URL ACTION --version v3

Providers: hiraxgate, 2captcha, capsolver, capmonster, anticaptcha, yescaptcha,
plus "custom" for any endpoint that follows one of those shapes.

Credit: @hirakox.
"""

import argparse
import json
import os
import sys
import time

import requests

# ------------------------------------------------------------------
# presets
#
# kind:
#   hiraxgate  POST {api}/hcaptcha|/recaptcha (sync), GET {api}/turnstile -> task_id,
#              GET {api}/result?id=  (custom API, X-API-Key header)
#   2captcha   POST {api}/in.php    -> request id,  GET  {api}/res.php
#   task       POST {api}/createTask -> taskId,     POST {api}/getTaskResult
#
# "kind" values stay hiraxgate | 2captcha | task. The name "hxsolver" is only
# an alias for the hiraxgate kind (Hirax Solver / HiraxGate v2 host).
# ------------------------------------------------------------------
VALID_KINDS = ("hiraxgate", "2captcha", "task")

PRESETS = {
    "hiraxgate": {
        "label": "HiraxGate",
        "site": "https://hxsolver-production.up.railway.app",
        "api": "https://hxsolver-production.up.railway.app",
        "kind": "hiraxgate",
        "auth": "header",
        "note": "custom API, X-API-Key header, hCaptcha/ReCaptcha sinkron + Turnstile async",
    },
    "2captcha": {
        "label": "2Captcha",
        "site": "https://2captcha.com",
        "kind": "2captcha",
        "auth": "body",
        "api": "https://2captcha.com",
        "hcaptcha": "hcaptcha",
        "turnstile": "turnstile",
        "recaptcha": "userrecaptcha",
        "note": "key = API key 32 hex dari dashboard; method hcaptcha/turnstile/userrecaptcha",
    },
    "capsolver": {
        "label": "CapSolver",
        "site": "https://capsolver.com",
        "kind": "task",
        "auth": "body",
        "api": "https://api.capsolver.com",
        "hcaptcha": "HCaptchaTaskProxyLess",
        "turnstile": "AntiTurnstileTaskProxyLess",
        "recaptcha_v2": "ReCaptchaV2TaskProxyLess",
        "recaptcha_v3": "ReCaptchaV3TaskProxyLess",
        "action_in": "metadata",
        "note": "action Turnstile wajib di task.metadata.action",
    },
    "capmonster": {
        "label": "CapMonster Cloud",
        "site": "https://capmonster.cloud",
        "kind": "task",
        "auth": "body",
        "api": "https://api.capmonster.cloud",
        "hcaptcha": "HCaptchaTaskProxyless",
        "turnstile": "TurnstileTaskProxyless",
        "recaptcha_v2": "RecaptchaV2TaskProxyless",
        "recaptcha_v3": "RecaptchaV3TaskProxyless",
        "action_in": "task",
        "note": "kredensial = API key dari dashboard capmonster.cloud",
    },
    "anticaptcha": {
        "label": "Anti-Captcha",
        "site": "https://anti-captcha.com",
        "kind": "task",
        "auth": "body",
        "api": "https://api.anti-captcha.com",
        "hcaptcha": "HCaptchaTaskProxyless",
        "turnstile": "TurnstileTaskProxyless",
        "recaptcha_v2": "RecaptchaV2TaskProxyless",
        "recaptcha_v3": "RecaptchaV3TaskProxyless",
        "action_in": "task",
        "note": "butuh saldo > 0; errorCode ERROR_KEY_DOES_NOT_EXIST kalau salah",
    },
    "yescaptcha": {
        "label": "YesCaptcha",
        "site": "https://yescaptcha.com",
        "kind": "task",
        "auth": "body",
        "api": "https://api.yescaptcha.com",
        "hcaptcha": "HCaptchaTaskProxyless",
        "turnstile": "TurnstileTaskProxyless",
        "recaptcha_v2": "RecaptchaV2TaskProxyless",
        "recaptcha_v3": "RecaptchaV3TaskProxyless",
        "action_in": "task",
        "note": "mirip CapMonster; clientKey dari dashboard yescaptcha.com",
    },
    "custom": {
        "label": "Custom",
        "site": "",
        "kind": "task",
        "auth": "body",
        "api": "",
        "hcaptcha": "HCaptchaTaskProxyless",
        "turnstile": "TurnstileTaskProxyless",
        "recaptcha_v2": "RecaptchaV2TaskProxyless",
        "recaptcha_v3": "RecaptchaV3TaskProxyless",
        "action_in": "task",
        "note": "isi endpoint + pilih solver_kind (hiraxgate|2captcha|task)",
    },
}


# domain → provider id (input boleh nama, alias, domain, atau URL penuh)
DOMAIN_MAP = {
    "2captcha.com": "2captcha",
    "capsolver.com": "capsolver",
    "capmonster.cloud": "capmonster",
    "anti-captcha.com": "anticaptcha",
    "anticaptcha.com": "anticaptcha",
    "yescaptcha.com": "yescaptcha",
    "hxsolver-production.up.railway.app": "hiraxgate",
}

ALIASES = {
    "2cap": "2captcha", "twocaptcha": "2captcha",
    "cap": "capsolver", "caps": "capsolver", "capsolver.com": "capsolver",
    "capmonster": "capmonster", "capmonster.cloud": "capmonster",
    "anti": "anticaptcha", "anti-captcha": "anticaptcha", "anticaptcha": "anticaptcha",
    "yes": "yescaptcha", "yescaptcha": "yescaptcha",
    "hx": "hiraxgate", "gate": "hiraxgate", "hirax": "hiraxgate",
    "hxsolver": "hiraxgate", "hiraxgate": "hiraxgate",
}


def normalize_url(value):
    """'api.site.com/x/' → 'https://api.site.com/x' (tanpa slash akhir)."""
    v = (value or "").strip()
    if not v:
        return ""
    if "://" not in v:
        v = "https://" + v
    return v.rstrip("/")


def host_of(value):
    v = (value or "").strip().lower()
    if "://" in v:
        v = v.split("://", 1)[1]
    host = v.split("/")[0].split("?")[0].split("#")[0].split("@")[-1]
    host = host.split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def resolve_provider(value):
    """Nama provider, alias, domain, atau URL → provider id.

    Tidak dikenal → 'custom' (endpoint = nilai apa adanya).
    """
    v = (value or "").strip().lower()
    if not v:
        return "hiraxgate"
    if v in PRESETS:
        return v
    if v in ALIASES:
        return ALIASES[v]
    host = host_of(v)
    if host in DOMAIN_MAP:
        return DOMAIN_MAP[host]
    for domain, pid in DOMAIN_MAP.items():
        if host == domain or host.endswith("." + domain):
            return pid
    return "custom"


class SolverError(Exception):
    pass


class Solver:
    """Unified hCaptcha/Turnstile client."""

    def __init__(self, provider="hiraxgate", api_key="", endpoint=None,
                 timeout=60, log=None, poll=2.0, solve_timeout=180,
                 action_in=None, kind=None, hcaptcha_type=None,
                 turnstile_type=None, recaptcha_v2_type=None,
                 recaptcha_v3_type=None):
        raw_provider = (provider or "hiraxgate").strip()
        provider = resolve_provider(raw_provider)
        if provider == "custom" and not endpoint and raw_provider.lower() not in PRESETS:
            # user memberi domain/URL yang belum dikenal → pakai sebagai endpoint
            bare = raw_provider.lower()
            if "://" not in bare and "." not in bare:
                raise SolverError(
                    f"provider '{raw_provider}' tidak dikenal "
                    f"(pilih: {', '.join(PRESETS)}; atau beri URL/domain)")
            endpoint = normalize_url(raw_provider)
        if provider not in PRESETS:
            raise SolverError(f"provider '{raw_provider}' tidak dikenal "
                              f"(pilih: {', '.join(PRESETS)})")
        self.provider = provider
        self.preset = dict(PRESETS[provider])
        if api_key is not None:
            self.api_key = str(api_key).strip()
        else:
            self.api_key = ""
        self.api = (endpoint or self.preset.get("api") or "").rstrip("/")
        self.timeout = timeout
        self.poll = poll
        self.solve_timeout = solve_timeout
        self.log = log or (lambda msg: None)
        self.last_error = None
        # "hxsolver" is only an alias of the hiraxgate kind, never a kind itself
        resolved_kind = (kind or self.preset["kind"]).strip().lower()
        if resolved_kind == "hxsolver":
            resolved_kind = "hiraxgate"
        if resolved_kind not in VALID_KINDS:
            raise SolverError(
                f"solver_kind '{kind}' tidak dikenal "
                f"(pilih: {' | '.join(VALID_KINDS)})")
        # overrides for custom endpoints
        self.kind = resolved_kind
        self.action_in = action_in or self.preset.get("action_in", "task")
        self.hcaptcha_type = hcaptcha_type or self.preset.get("hcaptcha")
        self.turnstile_type = turnstile_type or self.preset.get("turnstile")
        self.recaptcha_v2_type = (recaptcha_v2_type
                                  or self.preset.get("recaptcha_v2")
                                  or "RecaptchaV2TaskProxyless")
        self.recaptcha_v3_type = (recaptcha_v3_type
                                  or self.preset.get("recaptcha_v3")
                                  or "RecaptchaV3TaskProxyless")

    # ------------------------------------------------------------
    # construction helpers
    # ------------------------------------------------------------
    @classmethod
    def auto(cls, web, api_key="", log=None):
        """Dari 'web solver + API key' saja.

        Domain dikenal → langsung pakai preset-nya. Domain asing → endpoint
        dipakai apa adanya lalu bentuk API-nya diprobe (task / 2captcha /
        hiraxgate) tanpa membuat task berbayar.
        """
        return cls.from_args(web, api_key, log=log)

    @classmethod
    def from_args(cls, target, api_key="", endpoint=None, kind=None, log=None):
        """Build from a provider name / alias / domain / URL (+ optional overrides).

        Known provider → preset. Unknown URL/domain (or provider="custom") →
        custom endpoint, probed when `kind` is not given.
        """
        raw = (target or "hiraxgate").strip()
        log = log or (lambda msg: None)
        provider = resolve_provider(raw)
        if provider == "custom":
            low = raw.lower()
            if not endpoint and low in ("custom", "none"):
                raise SolverError(
                    "provider 'custom' butuh URL/domain (mis. https://solver.example.com) atau endpoint")
            if (not endpoint and "://" not in low and "." not in low
                    and not low.startswith("localhost")):
                raise SolverError(
                    f"provider '{raw}' tidak dikenal "
                    f"(pilih: {', '.join(PRESETS)}; atau beri URL/domain)")
            ep = endpoint or normalize_url(raw)
            s = cls("custom", api_key, endpoint=ep, kind=kind, log=log)
            if kind:
                return s
            found = s.probe()
            if len(found) == 1:
                s.kind = found[0]
                log(f"endpoint dikenali sebagai API '{s.kind}'")
            elif not found:
                log("endpoint tidak merespons seperti API solver; "
                    "isi solver_kind manual (hiraxgate|2captcha|task)")
            else:
                log(f"bentuk API ambigu ({', '.join(found)}); "
                    "isi solver_kind manual")
            return s
        return cls(provider, api_key, endpoint=endpoint, kind=kind, log=log)

    def probe(self):
        """Tebak bentuk API endpoint tanpa membuat task. Return list of kinds."""
        found = []
        try:
            r = requests.post(f"{self.api}/createTask",
                              json={"clientKey": self.api_key, "task": {}},
                              headers=self._headers(), timeout=15)
            if self._looks_json(r) and r.status_code != 404:
                found.append("task")
        except requests.RequestException:
            pass
        try:
            r = requests.post(f"{self.api}/in.php",
                              data={"key": self.api_key or "x",
                                    "method": "hcaptcha", "json": 1},
                              timeout=15)
            body = (r.text or "").upper()
            if r.status_code != 404 and ("ERROR_" in body or self._looks_json(r)):
                found.append("2captcha")
        except requests.RequestException:
            pass
        try:
            r = requests.get(f"{self.api}/turnstile",
                             headers=self._headers(), timeout=15)
            if r.status_code in (200, 202, 400, 401, 422) and self._looks_json(r):
                found.append("hiraxgate")
        except requests.RequestException:
            pass
        return found

    @staticmethod
    def _looks_json(r):
        try:
            r.json()
            return True
        except ValueError:
            return False

    @classmethod
    def from_config(cls, cfg, prefix="solver", log=None):
        """Build from a bot config dict.

        Reads <prefix>_provider, <prefix>_api_key, <prefix>_endpoint and the
        optional <prefix>_kind / <prefix>_action_in / <prefix>_timeout.
        """
        web = (cfg.get(f"{prefix}_web") or "").strip()
        provider = (cfg.get(f"{prefix}_provider") or "").strip()
        if provider.lower() == "none":
            raise SolverError(
                "solver dinonaktifkan (solver_provider='none' / lokal saja); "
                "bot harus mengecek ini sebelum memanggil Solver")
        if not provider and web:
            provider = resolve_provider(web)
        return cls(
            provider=provider or "hiraxgate",
            api_key=cfg.get(f"{prefix}_api_key") or "",
            endpoint=(cfg.get(f"{prefix}_endpoint")
                      or (normalize_url(web) if web and resolve_provider(web) == "custom" else None)),
            kind=cfg.get(f"{prefix}_kind") or None,
            action_in=cfg.get(f"{prefix}_action_in") or None,
            hcaptcha_type=cfg.get(f"{prefix}_hcaptcha_type") or None,
            turnstile_type=cfg.get(f"{prefix}_turnstile_type") or None,
            recaptcha_v2_type=cfg.get(f"{prefix}_recaptcha_v2_type") or None,
            recaptcha_v3_type=cfg.get(f"{prefix}_recaptcha_v3_type") or None,
            timeout=cfg.get(f"{prefix}_timeout") or 60,
            log=log,
        )

    @property
    def configured(self):
        return bool(self.api_key)

    def describe(self):
        label = self.preset["label"]
        if self.provider == "custom":
            return f"{label} ({self.api or 'endpoint belum diisi'})"
        return f"{label} ({self.api})"

    def _headers(self):
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        # HiraxGate-style auth is decided by the API *kind*, so a custom
        # endpoint with solver_kind=hiraxgate sends X-API-Key too.
        if (self.preset["auth"] == "header" or self.kind == "hiraxgate") and self.api_key:
            h["X-API-Key"] = self.api_key
        return h

    def _require(self):
        if not self.api_key:
            raise SolverError(f"API key {self.preset['label']} belum diisi")
        if not self.api:
            raise SolverError("endpoint solver belum diisi (provider custom)")

    # ------------------------------------------------------------
    # key / balance check
    # ------------------------------------------------------------
    def check(self):
        """Return {'ok': bool|None, 'balance': ..., 'raw': ...} without solving."""
        try:
            self._require()
        except SolverError as e:
            return {"ok": False, "balance": None, "raw": str(e)}
        try:
            if self.kind == "2captcha":
                r = requests.get(f"{self.api}/res.php",
                                 params={"key": self.api_key,
                                         "action": "getbalance", "json": 1},
                                 timeout=30)
                d = self._json(r)
                ok = d.get("status") == 1
                return {"ok": ok, "balance": d.get("request") if ok else None,
                        "raw": d}
            if self.kind in ("task", "hiraxgate"):
                if self.kind == "hiraxgate":
                    # HiraxGate has no balance endpoint; do not burn a solve just
                    # to validate the key.
                    return {"ok": None, "balance": None,
                            "note": "HiraxGate tidak punya endpoint saldo; "
                                    "key hanya terbukti saat solve berhasil"}
                r = requests.post(f"{self.api}/getBalance",
                                  json={"clientKey": self.api_key},
                                  headers=self._headers(), timeout=30)
                d = self._json(r)
                err = d.get("errorCode") or d.get("errorId")
                ok = not err
                return {"ok": ok, "balance": d.get("balance"),
                        "raw": d}
        except requests.RequestException as e:
            return {"ok": False, "balance": None, "raw": f"koneksi: {e}"}
        except SolverError as e:
            return {"ok": False, "balance": None, "raw": str(e)}
        return {"ok": False, "balance": None, "raw": "kind tidak dikenal"}

    # ------------------------------------------------------------
    # public solve API
    # ------------------------------------------------------------
    def hcaptcha(self, sitekey, url, action=None, attempts=3):
        return self._solve("hcaptcha", sitekey, url, action, attempts)

    def turnstile(self, sitekey, url, action=None, attempts=3):
        return self._solve("turnstile", sitekey, url, action, attempts)

    def recaptcha(self, sitekey, url, action=None, version="v2",
                  min_score=None, attempts=3):
        """reCAPTCHA v2 (default) or v3 (version='v3', + action/min_score)."""
        version = (version or "v2").lower()
        if version not in ("v2", "v3"):
            raise SolverError("versi reCAPTCHA harus 'v2' atau 'v3'")
        return self._solve("recaptcha", sitekey, url, action, attempts,
                           version=version, min_score=min_score)

    def _solve(self, kind, sitekey, url, action, attempts,
               version="v2", min_score=None):
        self._require()
        self.last_error = None
        for i in range(1, max(1, attempts) + 1):
            try:
                if self.kind == "hiraxgate":
                    tok = self._solve_hiraxgate(kind, sitekey, url, action,
                                                version=version, min_score=min_score)
                elif self.kind == "2captcha":
                    tok = self._solve_2captcha(kind, sitekey, url, action,
                                               version=version, min_score=min_score)
                else:
                    tok = self._solve_task(kind, sitekey, url, action,
                                           version=version, min_score=min_score)
            except SolverError as e:
                self.last_error = str(e)
                self.log(f"{self.preset['label']} {kind}: {e}")
                if self._fatal(e):
                    return None
                tok = None
            except requests.RequestException as e:
                self.last_error = f"koneksi: {e}"
                self.log(f"{self.preset['label']} {kind}: koneksi error, ulang…")
                tok = None
            if tok:
                return tok
            if i < attempts:
                time.sleep(3 * i)
        return None

    @staticmethod
    def _fatal(err):
        """Errors that retrying cannot fix (bad key / no balance)."""
        e = str(err).upper()
        clues = ("ERROR_KEY", "ERROR_WRONG_USER_KEY", "ACCOUNT", "BALANCE",
                 "ZERO_BALANCE", "KEY_DOES_NOT_EXIST", "IP_NOT_ALLOWED",
                 "KEY IS INVALID", "CLIENTKEY", "AUTH", "UNAUTHORIZED",
                 "401", "403")
        return any(c in e for c in clues)

    # ------------------------------------------------------------
    # hiraxgate (custom)
    # ------------------------------------------------------------
    def _solve_hiraxgate(self, kind, sitekey, url, action,
                         version="v2", min_score=None):
        if kind in ("hcaptcha", "recaptcha"):
            payload = {"sitekey": sitekey, "url": url}
            if kind == "hcaptcha":
                payload["real"] = 0
            else:
                if version == "v3":
                    payload["type"] = "v3"
                if action:
                    payload["action"] = action
            r = requests.post(f"{self.api}/{kind}", json=payload,
                              headers=self._headers(), timeout=self.timeout + 60)
            if r.status_code != 200:
                raise SolverError(f"HTTP {r.status_code}: {r.text[:120]}")
            d = self._json(r)
            tok = ((d.get("data") or {}).get("token")) or d.get("token")
            if not tok:
                raise SolverError(f"respons tanpa token: {str(d)[:120]}")
            return tok

        params = {"url": url, "sitekey": sitekey, "real": 0}
        if action:
            params["action"] = action
        r = requests.get(f"{self.api}/turnstile", params=params,
                         headers=self._headers(), timeout=self.timeout)
        if r.status_code == 429:
            raise SolverError("solver sibuk (429)")
        if r.status_code != 202:
            raise SolverError(f"HTTP {r.status_code}: {r.text[:120]}")
        tid = self._json(r).get("task_id")
        if not tid:
            raise SolverError("tidak ada task_id")

        t0 = time.time()
        while time.time() - t0 < self.solve_timeout:
            time.sleep(self.poll)
            d = self._json(requests.get(f"{self.api}/result",
                                        params={"id": tid},
                                        headers=self._headers(), timeout=30))
            status = d.get("status")
            if status == "success":
                tok = d.get("value")
                if not tok:
                    raise SolverError("status success tanpa value")
                return tok
            if status in ("error", "failed"):
                raise SolverError(f"gagal: {d.get('value')}")
        raise SolverError(f"timeout {self.solve_timeout}s")

    # ------------------------------------------------------------
    # 2captcha
    # ------------------------------------------------------------
    def _solve_2captcha(self, kind, sitekey, url, action,
                        version="v2", min_score=None):
        method = self.preset[kind]  # hcaptcha | turnstile | userrecaptcha
        form = {"key": self.api_key, "method": method,
                "sitekey": sitekey, "pageurl": url, "json": 1}
        if kind == "recaptcha":
            # 2Captcha names the reCAPTCHA sitekey "googlekey"
            form.pop("sitekey")
            form["googlekey"] = sitekey
            if version == "v3":
                form["version"] = "v3"
                if action:
                    form["action"] = action
                if min_score is not None:
                    form["min_score"] = min_score
        elif action:
            form["action"] = action
        r = requests.post(f"{self.api}/in.php", data=form, timeout=60)
        d = self._json(r, raw_ok=False)
        if str(d.get("status")) != "1":
            raise SolverError(f"in.php: {d.get('request')}")
        tid = d.get("request")
        if not tid:
            raise SolverError("in.php tanpa request id")

        t0 = time.time()
        while time.time() - t0 < self.solve_timeout:
            time.sleep(max(3.0, self.poll))
            d = self._json(requests.get(f"{self.api}/res.php",
                                        params={"key": self.api_key,
                                                "action": "get", "id": tid,
                                                "json": 1}, timeout=30))
            if str(d.get("status")) == "1":
                return d.get("request")
            req = str(d.get("request") or "")
            if "NOT_READY" in req:
                continue
            raise SolverError(f"res.php: {req}")
        raise SolverError(f"timeout {self.solve_timeout}s")

    # ------------------------------------------------------------
    # generic task API (capsolver / capmonster / anticaptcha / yescaptcha)
    # ------------------------------------------------------------
    def _solve_task(self, kind, sitekey, url, action,
                    version="v2", min_score=None):
        if kind == "hcaptcha":
            ttype = self.hcaptcha_type
        elif kind == "turnstile":
            ttype = self.turnstile_type
        elif version == "v3":
            ttype = self.recaptcha_v3_type
        else:
            ttype = self.recaptcha_v2_type
        task = {"type": ttype, "websiteURL": url, "websiteKey": sitekey}
        if kind == "recaptcha":
            # v3: action → pageAction, score → minScore (CapSolver/CapMonster/
            # Anti-Captcha/YesCaptcha share these task field names)
            if version == "v3":
                if action:
                    task["pageAction"] = action
                if min_score is not None:
                    task["minScore"] = min_score
        elif action:
            if self.action_in == "metadata":
                task["metadata"] = {"action": action}
            else:
                task["action"] = action
        r = requests.post(f"{self.api}/createTask",
                          json={"clientKey": self.api_key, "task": task},
                          headers=self._headers(), timeout=60)
        d = self._json(r)
        if d.get("errorId"):
            raise SolverError(self._task_err("createTask", d))
        tid = d.get("taskId")
        if not tid:
            raise SolverError(f"createTask tanpa taskId: {str(d)[:120]}")

        t0 = time.time()
        while time.time() - t0 < self.solve_timeout:
            time.sleep(self.poll)
            d = self._json(requests.post(f"{self.api}/getTaskResult",
                                         json={"clientKey": self.api_key,
                                               "taskId": tid},
                                         headers=self._headers(), timeout=30))
            if d.get("errorId"):
                raise SolverError(self._task_err("getTaskResult", d))
            status = d.get("status")
            if status == "ready":
                tok = self._extract(d.get("solution") or {})
                if not tok:
                    raise SolverError("solution tanpa token")
                return tok
            if status == "failed":
                raise SolverError(self._task_err("task failed", d))
        raise SolverError(f"timeout {self.solve_timeout}s")

    # ------------------------------------------------------------
    @staticmethod
    def _task_err(where, d):
        code = d.get("errorCode") or d.get("errorId") or ""
        desc = d.get("errorDescription") or ""
        return f"{where}: {code}" + (f" ({desc})" if desc else "")

    @staticmethod
    def _extract(sol):
        for k in ("token", "gRecaptchaResponse", "text", "response"):
            if sol.get(k):
                return sol[k]
        return None

    @staticmethod
    def _json(r, raw_ok=True):
        try:
            return r.json()
        except ValueError:
            if raw_ok:
                raise SolverError(f"respons bukan JSON: {r.text[:120]}")
            return {"status": 0, "request": r.text[:120]}


def list_providers():
    return [(k, v["label"], v["site"], v["kind"]) for k, v in PRESETS.items()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Provider-agnostic captcha solver")
    ap.add_argument("--list", action="store_true", help="tampilkan provider")
    ap.add_argument("--web", default=None,
                    help="website solver (mis. https://capsolver.com) — auto-deteksi")
    ap.add_argument("--provider", default="",
                    help="nama provider / domain / URL (opsional; override --web)")
    ap.add_argument("--key", default="",
                    help="API key (atau set env SOLVER_API_KEY agar tidak masuk riwayat shell)")
    ap.add_argument("--endpoint", default=None)
    ap.add_argument("--kind", default=None,
                    help="hiraxgate | 2captcha | task (untuk endpoint custom)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--hcaptcha", nargs=2, metavar=("SITEKEY", "URL"))
    ap.add_argument("--turnstile", nargs="+", metavar="SITEKEY URL [ACTION]")
    ap.add_argument("--recaptcha", nargs="+", metavar="SITEKEY URL [ACTION]",
                    help="reCAPTCHA; tambah --version v3 untuk v3 (ACTION = pageAction)")
    ap.add_argument("--version", default="v2", choices=("v2", "v3"))
    ap.add_argument("--min-score", type=float, default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.list:
        for k, label, site, kind in list_providers():
            print(f"{k:12s} {label:16s} {kind:8s} {site}")
        return 0

    log = lambda m: print(m, file=sys.stderr)
    key = a.key or os.environ.get("SOLVER_API_KEY", "")
    target = a.web or a.provider or a.endpoint or "hiraxgate"
    if a.provider:
        # --provider overrides --web unless it is the literal "custom", in
        # which case --web (or --endpoint) supplies the custom base URL.
        pv = (a.provider or "").strip().lower()
        if pv != "custom" or not a.web:
            target = a.provider
    try:
        s = Solver.from_args(target, key, endpoint=a.endpoint, kind=a.kind, log=log)
        if a.web and a.provider and resolve_provider(a.provider) != "custom":
            web_provider = resolve_provider(a.web)
            if web_provider != s.provider:
                log(f"provider {s.provider} dipilih; --web {a.web} diabaikan")
    except SolverError as e:
        print(f"FAILED ({e})", file=sys.stderr)
        return 2
    print(f"# {s.describe()}", file=sys.stderr)
    if a.check:
        res = s.check()
        print(json.dumps(res, indent=2, ensure_ascii=False) if a.json else res)
        if res["ok"] is None:
            print(res.get("note", "tidak bisa diverifikasi"))
            return 0
        return 0 if res["ok"] else 1

    if a.hcaptcha:
        try:
            tok = s.hcaptcha(a.hcaptcha[0], a.hcaptcha[1])
        except SolverError as e:
            print(f"FAILED ({e})")
            return 1
        print(tok or f"FAILED ({s.last_error})")
        return 0 if tok else 1

    if a.turnstile:
        args = a.turnstile
        try:
            tok = s.turnstile(args[0], args[1],
                              action=(args[2] if len(args) > 2 else None))
        except SolverError as e:
            print(f"FAILED ({e})")
            return 1
        print(tok or f"FAILED ({s.last_error})")
        return 0 if tok else 1

    if a.recaptcha:
        args = a.recaptcha
        try:
            tok = s.recaptcha(args[0], args[1],
                              action=(args[2] if len(args) > 2 else None),
                              version=a.version, min_score=a.min_score)
        except SolverError as e:
            print(f"FAILED ({e})")
            return 1
        print(tok or f"FAILED ({s.last_error})")
        return 0 if tok else 1

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
