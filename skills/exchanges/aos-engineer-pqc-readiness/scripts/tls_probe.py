#!/usr/bin/env python3
"""Ask one live TLS endpoint what it negotiates. Standard library plus the local openssl.

The static inventory cannot see what a deployed server accepts: defaults, the linked
TLS library, and the load balancer in front all change the answer. This makes about a
dozen ordinary handshakes (the same thing a browser does) and reports protocol versions,
the key exchange group chosen by default, which post-quantum groups the server accepts,
and the leaf certificate's algorithms. It is the validation step of advisory action 2.

Use it only on endpoints you own or are authorized to test.

Usage:
  tls_probe.py HOST[:PORT] [--sni NAME] [--starttls smtp|imap|postgres|...] [--format md|json]

Post-quantum group checks need a local OpenSSL 3.5 or later. With an older one those
checks are reported as not-testable, never as "not supported".
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crypto_inventory as ci  # noqa: E402

PQ_GROUPS = ["X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024", "MLKEM768", "MLKEM1024"]
VERSIONS = [("TLS 1.0", "-tls1"), ("TLS 1.1", "-tls1_1"), ("TLS 1.2", "-tls1_2"), ("TLS 1.3", "-tls1_3")]


def parse(text):
    """Pull the negotiated parameters out of 'openssl s_client' output."""
    res = {"ok": False, "protocol": "", "cipher": "", "group": "", "signature_type": "", "error": ""}
    m = re.search(r"New, (\S+), Cipher is (\S+)", text)
    if m and m.group(2) != "(NONE)":
        res.update(ok=True, protocol=m.group(1), cipher=m.group(2))
    m = re.search(r"Negotiated TLS1\.3 group:\s*(\S+)", text)
    if m and "NULL" not in m.group(1):
        res["group"] = m.group(1)
    else:
        m = re.search(r"(?:Peer|Server) Temp Key:\s*([^\n]+)", text)
        if m:
            res["group"] = m.group(1).strip()
    m = re.search(r"Peer signature type:\s*(\S+)", text)
    if m:
        res["signature_type"] = m.group(1)
    if not res["ok"]:
        if re.search(r"Call to SSL_CONF_cmd|[Uu]nknown option|no protocols available|unsupported protocol|Option unknown", text):
            res["error"] = "not-testable"
        elif re.search(r"alert protocol version|wrong version number|alert handshake failure|alert number \d+", text):
            res["error"] = "refused"
        elif re.search(r"connect:errno|Connection refused|timed out|Name or service not known|nodename nor servname|BIO_lookup", text):
            res["error"] = "unreachable"
        else:
            res["error"] = "failed"
    return res


def local_groups(openssl):
    try:
        out = subprocess.run([openssl, "list", "-tls-groups"], capture_output=True, text=True, timeout=15)
        if out.returncode == 0 and ":" in out.stdout:
            return {g.strip().lower() for g in out.stdout.strip().split(":")}
    except Exception:
        pass
    return None


def handshake(openssl, target, extra, sni, starttls, timeout):
    cmd = [openssl, "s_client", "-connect", target]
    if sni:
        cmd += ["-servername", sni]
    if starttls:
        cmd += ["-starttls", starttls]
    cmd += extra
    try:
        out = subprocess.run(cmd, input="", capture_output=True, text=True, timeout=timeout)
        return out.stdout + "\n" + out.stderr
    except subprocess.TimeoutExpired:
        return "timed out"
    except Exception as e:  # noqa: BLE001
        return "failed: %s" % e


def leaf_cert(text):
    m = re.search(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", text, re.S)
    return ci.openssl_cert(m.group(0)) if m else None


def probe(target, sni=None, starttls=None, timeout=10, pause=0.2):
    openssl = shutil.which("openssl")
    if not openssl:
        return {"error": "openssl not found on PATH"}
    if ":" not in target.rsplit("]", 1)[-1]:
        target += ":443"
    host = target.rsplit(":", 1)[0].strip("[]")
    sni = sni or (host if not re.fullmatch(r"[\d.]+|[0-9a-fA-F:]+", host) else None)
    ver = subprocess.run([openssl, "version"], capture_output=True, text=True).stdout.strip()
    groups = local_groups(openssl)
    rep = {"target": target, "sni": sni or "", "local_openssl": ver, "default": {}, "versions": {},
           "pq_groups": {}, "classical_only": {}, "certificate": None, "assessment": []}

    def go(extra):
        time.sleep(pause)
        return handshake(openssl, target, extra, sni, starttls, timeout)

    text = go([])
    rep["default"] = parse(text)
    if rep["default"]["error"] == "unreachable":
        rep["assessment"].append({"status": "error", "text": "Endpoint unreachable from here. Nothing was assessed."})
        return rep
    rep["certificate"] = leaf_cert(text)
    for label, flag in VERSIONS:
        extra = [flag] + (["-cipher", "DEFAULT@SECLEVEL=0"] if flag in ("-tls1", "-tls1_1") else [])
        r = parse(go(extra))
        rep["versions"][label] = "accepted" if r["ok"] else r["error"]
    for g in PQ_GROUPS:
        if groups is not None and g.lower() not in groups:
            rep["pq_groups"][g] = "not-testable"
            continue
        r = parse(go(["-tls1_3", "-groups", g]))
        rep["pq_groups"][g] = "accepted" if r["ok"] else r["error"]
    r = parse(go(["-tls1_3", "-groups", "X25519:P-256:P-384"]))
    rep["classical_only"] = {"result": "accepted" if r["ok"] else r["error"], "group": r["group"]}
    rep["assessment"] = assess(rep)
    return rep


def assess(rep):
    A = []
    v = rep["versions"]
    old = [k for k in ("TLS 1.0", "TLS 1.1") if v.get(k) == "accepted"]
    if old:
        A.append({"status": ci.FIX, "text": "Accepts %s: deprecated protocol versions." % " and ".join(old)})
    untest = [k for k in ("TLS 1.0", "TLS 1.1") if v.get(k) == "not-testable"]
    if untest:
        A.append({"status": ci.UNKNOWN, "text": "%s could not be tested with the local openssl build." % " and ".join(untest)})
    if v.get("TLS 1.3") != "accepted":
        A.append({"status": ci.REPLACE, "text": "TLS 1.3 is not accepted (%s). Post-quantum key exchange for TLS needs 1.3." % v.get("TLS 1.3")})
    elif v.get("TLS 1.2") == "accepted":
        A.append({"status": ci.INTERIM, "text": "TLS 1.2 is still accepted alongside 1.3. The advisory keeps 1.2 only where 1.3 is not possible, with CNSA 1.0 suites."})
    else:
        A.append({"status": ci.CNSA2, "text": "TLS 1.3 only."})
    d = rep["default"]
    if d.get("ok") and d.get("group"):
        f = ci.group(d["group"].split(",")[1].strip() if d["group"].startswith(("ECDH,", "DH,")) and "," in d["group"] else d["group"].split(",")[0])
        st = f["status"] if f else ci.UNKNOWN
        if st in (ci.PQC, ci.CNSA2):
            A.append({"status": st, "text": "Default handshake from this client negotiated %s, a post-quantum group." % d["group"]})
        else:
            A.append({"status": st, "text": "Default handshake from this client negotiated %s: classical key exchange, recordable now and decryptable later." % d["group"]})
    acc = [g for g, r in rep["pq_groups"].items() if r == "accepted"]
    nt = [g for g, r in rep["pq_groups"].items() if r == "not-testable"]
    if acc:
        A.append({"status": ci.CNSA2 if "MLKEM1024" in acc else ci.PQC, "text": "Post-quantum groups accepted: %s.%s" % (
            ", ".join(acc), "" if "MLKEM1024" in acc else " ML-KEM-1024 alone, the CNSA 2.0 TLS profile group, is not accepted.")})
    elif nt and len(nt) == len(rep["pq_groups"]):
        A.append({"status": ci.UNKNOWN, "text": "Post-quantum groups could not be tested: the local openssl (%s) does not offer them. Use OpenSSL 3.5 or later." % rep["local_openssl"]})
    else:
        A.append({"status": ci.REPLACE, "text": "No post-quantum group accepted."})
    if rep["classical_only"].get("result") == "accepted" and acc:
        A.append({"status": ci.INTERIM, "text": "A classical-only client is still accepted (%s). Expected during transition; clients that do not offer PQC stay exposed." % rep["classical_only"].get("group")})
    c = rep["certificate"]
    if c:
        for f in ci.cert_findings(c):
            A.append({"status": f["status"], "text": "Leaf certificate: %s %s, signed with %s, expires %s. %s" % (
                f["algorithm"], f["parameter"], c["signature_algorithm"], c["not_after"], f["note"])})
            break
    return A


def to_md(rep):
    if "error" in rep:
        return "tls_probe: " + rep["error"]
    L = ["# TLS probe: %s" % rep["target"], "", "Local client: %s" % rep["local_openssl"], ""]
    L.append("| Check | Result |")
    L.append("|---|---|")
    d = rep["default"]
    L.append("| Default handshake | %s |" % ("%s, %s, group %s" % (d["protocol"], d["cipher"], d["group"] or "not reported") if d.get("ok") else d.get("error")))
    for k, v in rep["versions"].items():
        L.append("| %s | %s |" % (k, v))
    for k, v in rep["pq_groups"].items():
        L.append("| group %s | %s |" % (k, v))
    L.append("| classical groups only | %s |" % rep["classical_only"].get("result", ""))
    L += ["", "## Assessment", ""]
    for a in rep["assessment"]:
        L.append("- **%s**: %s" % (a["status"], a["text"]))
    L += ["", "One client's view at one moment. A different client, region, or SNI can negotiate differently."]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report what one TLS endpoint negotiates (pqc-readiness).")
    ap.add_argument("target", help="HOST or HOST:PORT (port defaults to 443)")
    ap.add_argument("--sni")
    ap.add_argument("--starttls", help="protocol name for openssl -starttls (smtp, imap, postgres, ...)")
    ap.add_argument("--timeout", type=int, default=10)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    a = ap.parse_args(argv)
    rep = probe(a.target, a.sni, a.starttls, a.timeout)
    print(json.dumps(rep, indent=2) if a.format == "json" else to_md(rep))
    return 1 if "error" in rep else 0


if __name__ == "__main__":
    sys.exit(main())
