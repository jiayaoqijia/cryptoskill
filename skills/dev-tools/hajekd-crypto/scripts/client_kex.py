"""client_kex.py — which TLS key exchange does each HTTP client of THIS interpreter really negotiate?

Run it with the PROJECT's interpreter, isolated, so the project's own OpenSSL and libraries are measured:
    <project>/.venv/bin/python -I <skill dir>/scripts/client_kex.py

Arbiter: Cloudflare's trace endpoint echoes the negotiated group (`kex=`) as the server saw it
(https://developers.cloudflare.com/ssl/post-quantum-cryptography/ — X25519MLKEM768 = hybrid PQ).
It also probes every curl binary found, because a project that shells out to curl uses curl's TLS
library (macOS /usr/bin/curl = LibreSSL, no ML-KEM), not Python's.
Prints a TSV: CLIENT, LIBRARY, KEX, TLS, VERDICT (PQ | CLASSICAL | ERROR | n/a).
A response that is not Cloudflare's trace (proxy error page, captive portal, TLS-inspecting middlebox)
is an ERROR, never CLASSICAL. Network: contacts www.cloudflare.com only.
"""
import os
import shutil
import ssl
import subprocess
import sys

URL = "https://www.cloudflare.com/cdn-cgi/trace"
PQ_MARK = "MLKEM"


def parse(text):
    kv = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    return kv.get("kex", "?"), kv.get("tls", "?")


def row(client, lib, fn):
    try:
        kex, tls = parse(fn())
        if kex in ("?", "") or tls in ("?", ""):
            kex, tls, verdict = "-", "-", "ERROR unexpected response (not the trace endpoint — proxy or captive portal?)"
        else:
            verdict = "PQ" if PQ_MARK in kex else "CLASSICAL"
    except ImportError:
        kex, tls, verdict = "-", "-", "n/a (not installed)"
    except Exception as e:  # report, never hide: an error is a finding, not a pass
        kex, tls, verdict = "-", "-", f"ERROR {type(e).__name__}: {str(e)[:80]}"
    clean = lambda x: "".join(ch if ch.isprintable() else " " for ch in str(x))[:120]   # one TSV row, always
    print("\t".join(clean(x) for x in (client, lib, kex, tls, verdict)))


def urllib_get():
    import urllib.request
    return urllib.request.urlopen(URL, timeout=10).read().decode(errors="replace")


def requests_get():
    import requests
    r = requests.get(URL, timeout=10)
    r.raise_for_status()
    return r.text


def httpx_get():
    import httpx
    r = httpx.get(URL, timeout=10)
    r.raise_for_status()
    return r.text


def aiohttp_get():
    import asyncio
    import aiohttp

    async def go():
        async with aiohttp.ClientSession() as s:
            async with s.get(URL, timeout=aiohttp.ClientTimeout(total=10)) as r:
                r.raise_for_status()
                return await r.text()
    return asyncio.run(go())


def curl_get(path):
    return lambda: subprocess.run([path, "-sf", "--max-time", "10", URL],
                                  capture_output=True, text=True, check=True).stdout


def curl_lib(path):
    try:
        first = subprocess.run([path, "--version"], capture_output=True, text=True).stdout.splitlines()[0]
        return " ".join(p for p in first.split() if "SSL" in p or "TLS" in p or "Secure" in p) or first
    except Exception:
        return "?"


if __name__ == "__main__":
    print(f"# interpreter: {sys.executable} {sys.version.split()[0]} — {ssl.OPENSSL_VERSION}", file=sys.stderr)
    print("CLIENT\tLIBRARY\tKEX\tTLS\tVERDICT")
    lib = ssl.OPENSSL_VERSION
    row("urllib (stdlib)", lib, urllib_get)
    row("requests", lib, requests_get)
    row("httpx", lib, httpx_get)
    row("aiohttp", lib, aiohttp_get)
    seen = set()
    for c in [shutil.which("curl"), "/usr/bin/curl", "/opt/homebrew/opt/curl/bin/curl",
              "/opt/homebrew/bin/curl", "/usr/local/opt/curl/bin/curl", "/usr/local/bin/curl"]:
        if c and os.path.exists(c) and os.path.realpath(c) not in seen:
            seen.add(os.path.realpath(c))
            row(f"curl {c}", curl_lib(c), curl_get(c))
