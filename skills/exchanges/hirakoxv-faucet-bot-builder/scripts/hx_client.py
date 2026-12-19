#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal HiraxGate (Hirax Solver) client for hCaptcha, reCAPTCHA and Turnstile.

Key is never hardcoded: pass it in or set HX_API_KEY.

    hx = HiraxGate(os.environ["HX_API_KEY"])
    tok = hx.hcaptcha(sitekey, "https://site/faucet")
    tok = hx.turnstile(sitekey, "https://site/ptc", action="ptc")
    tok = hx.recaptcha(sitekey, "https://site/login")                 # v2
    tok = hx.recaptcha(sitekey, "https://site/login", action="login", version="v3")

Base URL: https://hxsolver-production.up.railway.app (hardcoded in DEFAULT_BASE).

Credit: @hirakox.
"""

import os
import time

import requests

DEFAULT_BASE = "https://hxsolver-production.up.railway.app"


class HiraxGate:
    def __init__(self, api_key=None, base=DEFAULT_BASE, timeout=60):
        self.api_key = (api_key or os.environ.get("HX_API_KEY") or "").strip()
        self.base = base.rstrip("/")
        self.timeout = timeout

    @property
    def headers(self):
        return {"X-API-Key": self.api_key, "Content-Type": "application/json"}

    def _require_key(self):
        if not self.api_key:
            raise RuntimeError("HiraxGate API key belum diisi")

    def hcaptcha(self, sitekey, url, real=True, attempts=6):
        """Synchronous hCaptcha solve → token or None."""
        self._require_key()
        for i in range(1, attempts + 1):
            try:
                r = requests.post(f"{self.base}/hcaptcha",
                                  json={"sitekey": sitekey, "url": url, "real": real},
                                  headers=self.headers, timeout=200)
            except requests.RequestException:
                time.sleep(4)
                continue
            if r.status_code == 200:
                try:
                    tok = ((r.json() or {}).get("data") or {}).get("token")
                except ValueError:
                    tok = None
                if tok:
                    return tok
            elif r.status_code == 429:
                time.sleep(8)
            else:
                time.sleep(3)
        return None

    def recaptcha(self, sitekey, url, action=None, version="v2", attempts=6):
        """Synchronous reCAPTCHA solve → token or None.

        v2: version="v2" (action ignored). v3: version="v3" + action=pageAction.
        """
        self._require_key()
        payload = {"sitekey": sitekey, "url": url}
        if (version or "v2").lower() == "v3":
            payload["type"] = "v3"
            if action:
                payload["action"] = action
        for i in range(1, attempts + 1):
            try:
                r = requests.post(f"{self.base}/recaptcha", json=payload,
                                  headers=self.headers, timeout=200)
            except requests.RequestException:
                time.sleep(4)
                continue
            if r.status_code == 200:
                try:
                    d = r.json() or {}
                    tok = (d.get("data") or {}).get("token") or d.get("token")
                except ValueError:
                    tok = None
                if tok:
                    return tok
            elif r.status_code == 429:
                time.sleep(8)
            else:
                time.sleep(3)
        return None

    def turnstile(self, sitekey, url, action=None, real=0, attempts=6, poll=2, timeout=150):
        """Async Turnstile solve → token or None.

        `action` must match the widget action in the target page, else the site
        will reject the token as invalid/expired.
        """
        self._require_key()
        for _ in range(attempts):
            params = {"url": url, "sitekey": sitekey, "real": int(real)}
            if action:
                params["action"] = action
            try:
                r = requests.get(f"{self.base}/turnstile", params=params,
                                 headers=self.headers, timeout=self.timeout)
            except requests.RequestException:
                time.sleep(4)
                continue
            if r.status_code == 429:
                time.sleep(8)
                continue
            if r.status_code != 202:
                time.sleep(5)
                continue
            try:
                tid = (r.json() or {}).get("task_id")
            except ValueError:
                tid = None
            if not tid:
                time.sleep(3)
                continue

            started = time.time()
            while time.time() - started < timeout:
                time.sleep(poll)
                try:
                    j = requests.get(f"{self.base}/result",
                                     params={"id": tid}, headers=self.headers,
                                     timeout=30).json()
                except (requests.RequestException, ValueError):
                    continue
                status = j.get("status")
                if status == "success":
                    tok = j.get("value")
                    if tok:
                        return tok
                    break
                if status in ("error", "failed"):
                    break
        return None


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 4:
        print("usage: hx_client.py hcaptcha|turnstile|recaptcha SITEKEY URL [ACTION]")
        print("       hx_client.py recaptcha SITEKEY URL ACTION --v3")
        raise SystemExit(2)
    kind, sitekey, url = sys.argv[1:4]
    action = sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else None
    hx = HiraxGate()
    if kind == "hcaptcha":
        tok = hx.hcaptcha(sitekey, url)
    elif kind == "recaptcha":
        version = "v3" if "--v3" in sys.argv[5:] else "v2"
        tok = hx.recaptcha(sitekey, url, action=action, version=version)
    else:
        tok = hx.turnstile(sitekey, url, action=action)
    print(tok or "FAILED")
