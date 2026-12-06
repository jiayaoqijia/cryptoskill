#!/usr/bin/env python3
"""Add reviewer-verified findings to scan.json for crypto the scanner's rules cannot see
(a project's own crypto abstraction, compile-time defaults, crypto done inside dependencies, kernel/HSM/firmware).

usage: add_findings.py <repo> <scan.json> <additions.json> [--out scan.json]

additions.json is a list of objects:
  {"file": "lib/verity/verity.c",           # repo-relative path (required)
   "match": "Adding signature %s",          # literal substring that locates the line (or "line": 123)
   "algorithm": "RSA",                      # canonical name, e.g. AES-256-XTS, ML-DSA-87, Argon2id, SSH, TLSv1.2
   "crypto_function": "verify",             # keygen|sign|verify|encrypt|decrypt|keyderive|digest|encapsulate|other
   "category": "code",                      # code|config|protocol|dependency
   "note": "why it matters",                # shown in the report and CBOM
   "asset_id": "proto:ssh:tokens/ssh",      # optional; default alg:<algorithm>
   "asset": {"asset_type": "protocol", "name": "...", "observed": ["SSH"]}}   # optional extra asset fields
Every addition must locate a real line: the script fails rather than invent evidence. Key material is never read or copied.
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cryptodb import classify  # noqa: E402
from scan import load_codeowners, owner_for, path_context, redact  # noqa: E402


def locate(repo, rel, match=None, line=None):
    path = os.path.realpath(os.path.join(repo, rel))
    if os.path.commonpath([path, os.path.realpath(repo)]) != os.path.realpath(repo):
        raise SystemExit(f"{rel}: outside the repo")
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    if line:
        if not 1 <= line <= len(lines):
            raise SystemExit(f"{rel}: line {line} out of range")
        return line, redact(lines[line - 1].strip()[:200])
    for i, text in enumerate(lines, 1):
        if match in text:
            return i, redact(text.strip()[:200])
    raise SystemExit(f"{rel}: text not found: {match!r}")


def add_all(repo, scan, additions):
    assets = {a["id"]: a for a in scan["assets"]}
    findings = scan["findings"]
    used = {f["id"] for f in findings}
    _, co_rules = load_codeowners(repo)
    for ad in additions:
        if "PRIVATE KEY" in json.dumps(ad):
            raise SystemExit("additions must not contain key material")
        ln, snip = locate(repo, ad["file"], ad.get("match"), ad.get("line"))
        alg = ad["algorithm"]
        c = classify(alg)
        extra = ad.get("asset") or {}
        aid = ad.get("asset_id") or f"alg:{alg}"
        n, fid = 1, None
        while fid is None or fid in used:  # same content-hash scheme as scan.py, so ids survive re-runs
            fid = "F" + hashlib.sha1(f"{ad['file']}|manual|{alg}|{snip}|{n}".encode()).hexdigest()[:8]
            n += 1
        used.add(fid)
        f = dict(id=fid, rule_id="manual", file=ad["file"], line=ln, algorithm=alg, family=c["family"], primitive=c["primitive"],
                 quantum_status=extra.get("quantum_status", c["qs"]), crypto_function=ad.get("crypto_function", "other"),
                 category=ad.get("category", "code"), context=path_context(ad["file"]), snippet=snip, asset_id=aid,
                 owners=owner_for(ad["file"], co_rules), note=ad.get("note", ""), manual=True)
        findings.append(f)
        base = dict(id=aid, occurrences=[], asset_type="algorithm", name=alg, algorithm=alg, family=c["family"],
                    primitive=c["primitive"], quantum_status=c["qs"], nist_quantum_security_level=c["qsl"],
                    classical_security_bits=c["cbits"], oid=c["oid"])
        a = assets.setdefault(aid, {**base, **extra})
        a["occurrences"].append(fid)
    for a in assets.values():
        a["contexts"] = sorted({f["context"] for f in findings if f["asset_id"] == a["id"]})
    scan["assets"] = sorted(assets.values(), key=lambda a: a["id"])
    scan["stats"]["findings"], scan["stats"]["assets"] = len(findings), len(assets)
    scan["stats"]["manual_findings"] = sum(1 for f in findings if f.get("manual"))
    assert all(f["asset_id"] in assets for f in findings)
    return scan


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("repo")
    ap.add_argument("scan")
    ap.add_argument("additions")
    ap.add_argument("--out")
    a = ap.parse_args()
    scan = add_all(a.repo, json.load(open(a.scan)), json.load(open(a.additions)))
    out = a.out or a.scan
    json.dump(scan, open(out, "w"), indent=1)
    print(f"{scan['stats']['manual_findings']} manual findings; {scan['stats']['findings']} findings, {scan['stats']['assets']} assets -> {out}")


if __name__ == "__main__":
    main()
