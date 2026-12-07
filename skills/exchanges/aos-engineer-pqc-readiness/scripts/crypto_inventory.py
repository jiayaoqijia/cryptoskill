#!/usr/bin/env python3
"""Inventory where a repository uses cryptography. Standard library only.

A deterministic first pass for the pqc-readiness skill. It covers action 1 of
NSA's "Immediate Actions to Push Toward Post-Quantum" (PP-26-4956): where is
cryptography used, and with which algorithms and parameters. It finds
candidates and gives the report its numbers. It does not decide what matters:
whether a hit protects long-lived data, faces the internet, or is only a cache
key is a judgment the reader makes from the surrounding code.

Usage:
  crypto_inventory.py ROOT --out pqc                 # inventory.json + inventory.csv, summary on stdout
  crypto_inventory.py ROOT --format json             # JSON on stdout, writes nothing
  crypto_inventory.py ROOT --out pqc --baseline OLD.json   # also print resolved / new / remaining
  crypto_inventory.py ROOT --profile nss --fail-on P1      # exit 2 when a P1 finding exists
  crypto_inventory.py ROOT --since main --fail-on P2       # count only findings new since a ref
  pqc-scan --gate                                          # CI gate, see below

pqc-scan is this script under a stable command name. --gate means --since auto --fail-on P1:
the baseline is the tree at the merge base of HEAD with the first of origin/HEAD, origin/main,
origin/master, main, or master, copied with git archive to a temporary directory outside the
repository. A finding is new when its stable id is absent from that baseline, so legacy debt
never fails the gate and a new fix-now finding, committed or not, does. Without a git
repository, a commit, or a base branch the baseline is empty, and the output says which.
Findings that triage.json accepts or dismisses do not fail it. Without --out, triage comes
from ROOT/pqc/triage.json when that file exists, and nothing is written.

OUT/triage.json, when present, is merged in: dispositions by finding id and items found by
hand. See references/classification.md for its format. Exit 3 means triage.json has errors.
Exit 4 means a file under OUT repeats a key or secret value found in the repo (a report that
quotes one, or a saved patch whose removed line carries one). The message names the file.

Statuses (one per finding):
  fix-now           weak or deprecated today, quantum or not (TLS 1.0, SHA-1 signatures, 1024-bit DH)
  replace           quantum-vulnerable and not approved even as an interim under CNSA 1.0
                    (P-256, X25519, Ed25519, DSA, RSA or DH under 3072 bits)
  interim           CNSA 1.0 approved classical (P-384, RSA or DH 3072 and up, TLS 1.2): acceptable
                    while PQC is unavailable, still quantum-vulnerable
  pqc               quantum-resistant, but hybrid or below the CNSA 2.0 parameter set
  cnsa2             meets CNSA 2.0 (ML-KEM-1024, ML-DSA-87, LMS/XMSS, AES-256, SHA-384/512, TLS 1.3)
  symmetric-review  symmetric or hash below CNSA parameters (AES-128, SHA-256, ChaCha20)
  unknown           cryptography is used but the algorithm or size is not visible statically

Safety: values are never copied. .env files are listed, not opened. Lines inside
PEM blocks are never matched or emitted, so a committed private key is reported
by its header line only. Evidence snippets are cut and long encoded strings are
replaced with [redacted].
"""
from __future__ import annotations

import argparse
import base64
import csv
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "pqc-readiness/inventory@1"
ADVISORY = {
    "id": "PP-26-4956",
    "title": "Immediate Actions to Push Toward Post-Quantum",
    "publisher": "National Security Agency",
    "version": "1.0",
    "date": "2026-12",
}

FIX, REPLACE, INTERIM, PQC, CNSA2, SYM, UNKNOWN, PRACTICE = (
    "fix-now", "replace", "interim", "pqc", "cnsa2", "symmetric-review", "unknown", "practice")
STATUS_ORDER = [FIX, REPLACE, INTERIM, UNKNOWN, PRACTICE, SYM, PQC, CNSA2]
KE, SIG, PROTO, HASH, SYMF, CERT, AUTH, ASYM = (
    "key-establishment", "signature", "protocol", "hash", "symmetric", "certificate",
    "authentication", "asymmetric")

OWN_FILES = {"inventory.json", "inventory.csv", "components.csv", "triage.json", "REPORT.md", "TRANSITION-PLAN.md",
             "MITIGATION-REGISTER.md", "VENDOR-QUESTIONS.md", "CHANGES.md"}
SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor", "third_party",
    "third-party", "Pods", ".venv", "venv", "env", "__pycache__", "target", "dist", "build",
    "out", ".next", ".nuxt", ".svelte-kit", ".astro", ".turbo", ".cache", "coverage",
    ".terraform", ".gradle", ".idea", ".vscode", ".worktrees", ".tox", ".mypy_cache",
    ".pytest_cache", "site-packages", "DerivedData", ".dart_tool", "graphify-out",
}
VENDORED = {"node_modules", "vendor", "third_party", "third-party", "bower_components", "Pods"}
SKILL_NAME = re.compile(r"^name:\s*[\"']?pqc-readiness[\"']?\s*$")
COPIES_NOTE = "copies of the pqc-readiness skill not scanned: %s"
LOCKFILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "Cargo.lock",
    "go.sum", "poetry.lock", "uv.lock", "composer.lock", "Gemfile.lock", "Pipfile.lock",
    "packages.lock.json", "gradle.lockfile", "flake.lock",
}
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".pdf", ".zip", ".gz", ".tgz",
    ".bz2", ".xz", ".7z", ".jar", ".war", ".class", ".so", ".dylib", ".dll", ".exe", ".bin",
    ".wasm", ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".mp4", ".mov", ".avi", ".pyc",
    ".o", ".a", ".db", ".sqlite", ".parquet", ".map", ".lock",
}
KEYSTORE_EXT = {".p12", ".pfx", ".jks", ".keystore", ".bks", ".truststore"}
DOC_EXT = {".md", ".mdx", ".rst", ".adoc", ".txt"}
MAX_BYTES = 1_000_000
MAX_LINE = 2000

JS = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".mts", ".cts", ".vue", ".svelte"}
PY = {".py"}
GO = {".go"}
JV = {".java", ".kt", ".kts", ".scala", ".groovy"}
CS = {".cs", ".fs", ".vb"}
RS = {".rs"}
RB = {".rb"}
PHP = {".php"}
CC = {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".m", ".mm"}
CODE = JS | PY | GO | JV | CS | RS | RB | PHP | CC | {".swift", ".dart", ".ex", ".exs", ".lua", ".pl"}

TEST_PARTS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "fixtures", "__fixtures__",
              "e2e", "mocks", "__mocks__", "testing", "integration-tests"}
EXAMPLE_PARTS = {"example", "examples", "sample", "samples", "demo", "demos", "docs", "doc"}
TEST_NAME = re.compile(r"(_test\.go|\.test\.[cm]?[jt]sx?|\.spec\.[cm]?[jt]sx?|^test_.*\.py|_test\.py|Tests?\.(java|kt|cs)|_spec\.rb)$")

SECRETISH = re.compile(r"(?i)\b(pass(?:word|wd)?|secret|token|api[_-]?key|private[_-]?key|preshared[_-]?key|psk)\b(\s*[:=]\s*)(\S+)")
LONGBLOB = re.compile(r"[A-Za-z0-9+/=_-]{28,}")
PEM_BEGIN = re.compile(r"-----BEGIN ([A-Z0-9 ]+)-----")
PEM_END = re.compile(r"-----END ([A-Z0-9 ]+)-----")


# ---------------------------------------------------------------- classification

def mk(function, algorithm, parameter, status, note="", qv=None, conf="medium", surface=None):
    return {"function": function, "algorithm": algorithm, "parameter": parameter or "",
            "status": status, "note": note, "quantum_vulnerable": qv, "confidence": conf,
            "surface": surface}


def to_int(v):
    try:
        return int(str(v).replace("_", ""))
    except (TypeError, ValueError):
        return None


def rsa(bits, function=SIG, conf="medium"):
    b = to_int(bits)
    if b is None:
        return mk(function, "RSA", "size not visible", UNKNOWN,
                  "Quantum-vulnerable at any size. The key size decides replace (under 3072) or interim.",
                  True, "low")
    if b < 2048:
        return mk(function, "RSA", "%d-bit" % b, FIX, "Below 2048 bits: weak today.", True, conf)
    if b < 3072:
        return mk(function, "RSA", "%d-bit" % b, REPLACE, "Below the CNSA 1.0 minimum of 3072 bits.", True, conf)
    return mk(function, "RSA", "%d-bit" % b, INTERIM, "Meets the CNSA 1.0 minimum. Still quantum-vulnerable.", True, conf)


def dsa(bits, function=SIG, conf="medium"):
    b = to_int(bits)
    if b is not None and b < 2048:
        return mk(function, "DSA", "%d-bit" % b, FIX,
                  "Below 2048 bits: weak today. The advisory also names DSA as not approved in CNSA 1.0 or 2.0.", True, conf)
    return mk(function, "DSA", ("%d-bit" % b) if b else "", REPLACE,
              "The advisory names DSA among algorithms not approved in CNSA 1.0 or 2.0.", True, conf)


def dh(bits, extra="", conf="medium"):
    b = to_int(bits)
    label = ("%d-bit" % b if b else "size not visible") + ((", " + extra) if extra else "")
    if b is None:
        return mk(KE, "DH", label, UNKNOWN, "Finite-field DH is quantum-vulnerable at any size.", True, "low")
    if b < 2048:
        return mk(KE, "DH", label, FIX, "Below 2048 bits: breakable today with enough resources.", True, conf)
    if b < 3072:
        return mk(KE, "DH", label, REPLACE, "Below the CNSA 1.0 minimum of 3072 bits.", True, conf)
    return mk(KE, "DH", label, INTERIM, "Meets the CNSA 1.0 minimum. Still quantum-vulnerable.", True, conf)


IKE_GROUPS = {1: 768, 2: 1024, 5: 1536, 14: 2048, 15: 3072, 16: 4096, 17: 6144, 18: 8192}
IKE_EC = {19: "P-256", 20: "P-384", 21: "P-521", 25: "P-192", 26: "P-224", 31: "X25519", 32: "X448"}


def ike_group(n):
    n = to_int(n)
    if n in (22, 23, 24):
        return mk(KE, "DH", "IKE group %d" % n, FIX,
                  "The advisory names IKE groups 22 to 24 as deprecated DH options to remove.", True)
    if n in IKE_GROUPS:
        return dh(IKE_GROUPS[n], "IKE group %d" % n)
    if n in IKE_EC:
        f = curve(IKE_EC[n], KE)
        f["parameter"] += ", IKE group %d" % n
        return f
    return None


CURVES = {}
for _names, _canon, _status, _note in [
    (("prime256v1", "secp256r1", "p256", "nistp256", "curvep256", "ecp256", "nist256p1"), "P-256", REPLACE,
     "Not a CNSA curve. The advisory flags elliptic curves other than P-384 or P-521."),
    (("secp384r1", "p384", "nistp384", "curvep384", "ecp384", "ansip384r1"), "P-384", INTERIM,
     "The CNSA 1.0 curve. Acceptable interim, still quantum-vulnerable."),
    (("secp521r1", "p521", "nistp521", "curvep521", "ecp521", "ansip521r1"), "P-521", INTERIM,
     "The advisory does not flag P-521; the CNSA 1.0 table names P-384. Still quantum-vulnerable."),
    (("secp224r1", "p224", "nistp224"), "P-224", REPLACE, "Not a CNSA curve."),
    (("prime192v1", "secp192r1", "p192", "nistp192"), "P-192", FIX, "Under 112-bit strength: weak today."),
    (("secp256k1",), "secp256k1", REPLACE, "Not a CNSA curve."),
    (("x25519", "curve25519"), "X25519", REPLACE, "Not a CNSA curve. Quantum-vulnerable."),
    (("x448", "curve448"), "X448", REPLACE, "Not a CNSA curve. Quantum-vulnerable."),
    (("ed25519",), "Ed25519", REPLACE, "The advisory names EdDSA among algorithms not approved in CNSA 1.0 or 2.0."),
    (("ed448",), "Ed448", REPLACE, "The advisory names EdDSA among algorithms not approved in CNSA 1.0 or 2.0."),
]:
    for _n in _names:
        CURVES[_n] = (_canon, _status, _note)

NOT_CNSA2 = "Quantum-resistant. Not a CNSA 2.0 parameter set: CNSA 2.0 names ML-KEM-1024."
PQ_GROUPS = {
    "x25519mlkem768": ("X25519MLKEM768", PQC, "Hybrid per RFC 10024. " + NOT_CNSA2),
    "secp256r1mlkem768": ("SecP256r1MLKEM768", PQC, "Hybrid per RFC 10024. " + NOT_CNSA2),
    "secp384r1mlkem1024": ("SecP384r1MLKEM1024", PQC,
                           "Hybrid per RFC 10024 with ML-KEM-1024. The CNSA 2.0 TLS profile draft names ML-KEM-1024 alone."),
    "x448mlkem1024": ("X448MLKEM1024", PQC, "Hybrid with ML-KEM-1024. Not one of the RFC 10024 groups."),
    "mlkem1024": ("ML-KEM-1024", CNSA2, "The CNSA 2.0 key establishment parameter set (FIPS 203)."),
    "mlkem768": ("ML-KEM-768", PQC, NOT_CNSA2),
    "mlkem512": ("ML-KEM-512", PQC, NOT_CNSA2),
    "x25519kyber768draft00": ("X25519Kyber768Draft00", PQC,
                              "Pre-standard draft hybrid. Move to X25519MLKEM768 (RFC 10024)."),
    "sntrup761x25519sha512": ("sntrup761x25519-sha512", PQC,
                              "Hybrid. Streamlined NTRU Prime is not a NIST or CNSA algorithm."),
    "mlkem768x25519sha256": ("mlkem768x25519-sha256", PQC, "Hybrid SSH key exchange. " + NOT_CNSA2),
    "mlkem768nistp256sha256": ("mlkem768nistp256-sha256", PQC, "Hybrid SSH key exchange. " + NOT_CNSA2),
    "mlkem1024nistp384sha384": ("mlkem1024nistp384-sha384", PQC, "Hybrid SSH key exchange with ML-KEM-1024."),
}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def curve(name, function=ASYM, conf="medium"):
    k = norm(name)
    if k in CURVES:
        canon, status, note = CURVES[k]
        if canon.startswith("Ed"):
            return mk(SIG, "EdDSA", canon, status, note, True, conf)
        if canon.startswith("X"):
            return mk(KE, "ECDH", canon, status, note, True, conf)
        alg = {KE: "ECDH", SIG: "ECDSA", CERT: "ECDSA"}.get(function, "EC")
        return mk(function, alg, canon, status, note, True, conf)
    if k.startswith("brainpool") or k.startswith("sect") or k.startswith("frp"):
        return mk(function, "EC", str(name), REPLACE, "Not a CNSA curve.", True, conf)
    return None


def group(name, conf="medium"):
    """A TLS, SSH, or IKE named group used for key establishment."""
    k = norm(name).replace("opensshcom", "").replace("libsshorg", "")
    if k in PQ_GROUPS:
        canon, status, note = PQ_GROUPS[k]
        return mk(KE, canon, "", status, note, False, conf)
    m = re.fullmatch(r"ffdhe(\d+)", k)
    if m:
        return dh(m.group(1), "ffdhe" + m.group(1), conf)
    m = re.fullmatch(r"modp(\d+)(s\d+)?", k)
    if m:
        if m.group(2):
            return mk(KE, "DH", "modp%s%s" % (m.group(1), m.group(2)), FIX,
                      "A group 22 to 24 style DH group. The advisory names these for removal.", True, conf)
        return dh(m.group(1), "modp" + m.group(1), conf)
    return curve(name, KE, conf)


def pq_sig(name):
    k = norm(name)
    m = re.search(r"(?:mldsa|dilithium)(\d+)", k)
    if m:
        lvl = {"2": "44", "3": "65", "5": "87"}.get(m.group(1), m.group(1))
        pre = "dilithium" in k
        if lvl == "87" and not pre:
            return mk(SIG, "ML-DSA-87", "", CNSA2, "The CNSA 2.0 signature parameter set (FIPS 204).", False)
        return mk(SIG, "ML-DSA-" + lvl if not pre else "Dilithium" + m.group(1), "", PQC,
                  "Pre-standard Dilithium: move to ML-DSA (FIPS 204)." if pre else
                  "Quantum-resistant. Not a CNSA 2.0 parameter set: CNSA 2.0 names ML-DSA-87.", False)
    if "slhdsa" in k or "sphincs" in k:
        return mk(SIG, "SLH-DSA", str(name), PQC, "Quantum-resistant (FIPS 205). Not in CNSA 2.0.", False)
    if "falcon" in k or "fndsa" in k:
        return mk(SIG, "FN-DSA", str(name), PQC, "Quantum-resistant. Not in CNSA 2.0; FIPS 206 status must be checked.", False)
    if "xmss" in k or "lms" in k or "hss" in k:
        return mk(SIG, "LMS/XMSS", str(name), CNSA2,
                  "Stateful hash-based signature (SP 800-208). CNSA 2.0 allows it for firmware and software signing only.", False)
    return None


def pq_kem(name):
    k = norm(name)
    m = re.search(r"(mlkem|kyber)(512|768|1024)", k)
    if not m:
        return None
    if m.group(1) == "kyber":
        return mk(KE, "Kyber" + m.group(2), "", PQC, "Pre-standard Kyber: move to ML-KEM (FIPS 203).", False)
    return group("mlkem" + m.group(2))


HASHES = {
    "md2": FIX, "md4": FIX, "md5": FIX, "sha1": FIX, "sha": FIX, "ripemd160": FIX, "ripemd": FIX,
    "sha224": SYM, "sha256": SYM, "sha512256": SYM, "sha3256": SYM, "sha3224": SYM,
    "blake2b": SYM, "blake2s": SYM, "blake3": SYM, "sm3": SYM,
    "sha384": CNSA2, "sha512": CNSA2, "sha3384": SYM, "sha3512": SYM,
}
HASH_LABEL = {"sha1": "SHA-1", "sha": "SHA-1", "md5": "MD5", "md4": "MD4", "md2": "MD2",
              "sha224": "SHA-224", "sha256": "SHA-256", "sha384": "SHA-384", "sha512": "SHA-512",
              "sha3256": "SHA3-256", "sha3384": "SHA3-384", "sha3512": "SHA3-512",
              "ripemd160": "RIPEMD-160", "sha512256": "SHA-512/256"}


def hashalg(name, use="", conf="low"):
    k = norm(name)
    m = re.fullmatch(r"sha2(224|256|384|512)", k)  # sha2-256, sha2_384
    if m:
        k = "sha" + m.group(1)
    if k not in HASHES:
        return None
    status = HASHES[k]
    label = HASH_LABEL.get(k, str(name).upper())
    if status == FIX:
        note = "Broken for signatures and integrity. A non-security use (cache key, ETag, checksum of public data) is not a finding: check the use."
    elif status == CNSA2:
        note = "Meets CNSA 1.0 and 2.0."
    elif k.startswith("sha3"):
        note = "CNSA 2.0 allows SHA-3 only for internal hardware functions."
    else:
        note = "Not quantum-broken. Below the CNSA hash size (SHA-384 or SHA-512)."
    return mk(HASH, label, use, status, note, False, conf)


def symalg(name, conf="medium"):
    k = norm(name)
    if re.search(r"(^|[^a-z])(rc4|arcfour|rc2)|3des|tripledes|desede|descbc|^des$|^des[^a-z]|blowfish|^bf|cast5|cast128|idea|seed|null", k):
        return mk(SYMF, str(name).upper(), "", FIX, "Broken or deprecated cipher.", False, conf)
    m = re.search(r"aes[^0-9]{0,3}(128|192|256)", k)
    if m:
        ecb = "ecb" in k
        if ecb:
            return mk(SYMF, "AES-" + m.group(1), "ECB mode", FIX, "ECB mode leaks plaintext structure.", False, conf)
        if m.group(1) == "256":
            return mk(SYMF, "AES-256", "", CNSA2, "Meets CNSA 1.0 and 2.0.", False, conf)
        return mk(SYMF, "AES-" + m.group(1), "", SYM, "Not quantum-broken. CNSA requires 256-bit AES keys.", False, conf)
    if "chacha" in k:
        return mk(SYMF, "ChaCha20-Poly1305", "", SYM, "Sound, 256-bit key, but not a CNSA algorithm.", False, conf)
    if "camellia" in k or "aria" in k or "sm4" in k:
        return mk(SYMF, str(name).upper(), "", SYM, "Not a CNSA algorithm.", False, conf)
    if k.startswith("aes"):
        if "ecb" in k:
            return mk(SYMF, "AES", "ECB mode", FIX, "ECB mode leaks plaintext structure.", False, conf)
        return mk(SYMF, "AES", "key size not visible", UNKNOWN, "CNSA requires 256-bit keys.", False, "low")
    return None


def tls_ver(tok):
    """Return (label, rank) for a TLS/SSL version token, rank None when it means 'negotiate'."""
    t = str(tok).strip().strip("\"'").lower()
    if not t:
        return None
    if "sslv23" in t or t in ("tls", "ssl", "default", "tls_method", "sslv23_method", "auto", "tls_client", "tls_server"):
        return ("negotiated", None)
    m = re.search(r"ssl[a-z_]*?v?(\d)", t)
    if m:
        return ("SSL %s.0" % m.group(1), 0.0)
    m = re.search(r"tls[a-z_]*?_?(\d)(?:[._]?(\d))?", t)
    if m and m.group(1) == "1":
        minor = int(m.group(2) or 0)
        if minor <= 3:
            return ("TLS 1.%d" % minor, 1.0 + minor / 10.0)
    m = re.fullmatch(r"1\.([0-3])", t)
    if m:
        return ("TLS 1." + m.group(1), 1.0 + int(m.group(1)) / 10.0)
    return None


TLS12_NOTE = "The advisory moves TLS services to 1.3. TLS 1.2 stays only where 1.3 is not possible, with CNSA 1.0 suites."
TLS13_NOTE = "Protocol meets the target. The key exchange group, configured separately in TLS 1.3, decides quantum resistance."


def tls_enabled(v, how="enabled"):
    label, rank = v
    if rank is None:
        return mk(PROTO, "TLS", "version negotiated by library default", UNKNOWN,
                  "The enabled versions depend on the runtime and its defaults.", None, "low")
    if rank < 1.2:
        return mk(PROTO, label, how, FIX, "Deprecated protocol version (RFC 8996 for TLS 1.0 and 1.1).", True)
    if rank < 1.3:
        return mk(PROTO, label, how, INTERIM, TLS12_NOTE, True)
    return mk(PROTO, label, how, CNSA2, TLS13_NOTE, None)


CNSA1_SUITES = {
    "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384", "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
    "TLS_DHE_RSA_WITH_AES_256_GCM_SHA384", "ECDHE-ECDSA-AES256-GCM-SHA384",
    "ECDHE-RSA-AES256-GCM-SHA384", "DHE-RSA-AES256-GCM-SHA384",
}
SUITE_RE = re.compile(
    r"(?<![A-Za-z0-9_-])("
    r"TLS_(?:AES_(?:128|256)_(?:GCM|CCM)(?:_8)?_SHA(?:256|384)|CHACHA20_POLY1305_SHA256)"
    r"|(?:TLS|SSL)_[A-Z0-9_]+_WITH_[A-Z0-9_]+"
    r"|(?:ECDHE|DHE|EDH|ECDH|ADH|AECDH|PSK|SRP)-[A-Z0-9]+(?:-[A-Z0-9]+)+"
    r"|(?:AES(?:128|256)|DES-CBC3|DES-CBC|RC4|CAMELLIA(?:128|256)|SEED|IDEA|NULL)-(?:[A-Z0-9]+-)*(?:SHA(?:256|384)?|MD5)"
    r")(?![A-Za-z0-9_-])")


def suite(name):
    u = name.upper()
    c = u.replace("_", "-")
    if re.fullmatch(r"TLS-(AES|CHACHA20)-[A-Z0-9-]+", c) and "-WITH-" not in c:
        if u == "TLS_AES_256_GCM_SHA384":
            return mk(SYMF, u, "TLS 1.3 suite", CNSA2, "The TLS 1.3 suite the CNSA profiles require.", None)
        return mk(SYMF, u, "TLS 1.3 suite", SYM, "Sound, but CNSA requires TLS_AES_256_GCM_SHA384.", None)
    if re.search(r"RC4|DES|NULL|EXPORT|EXP-|MD5|ANON|ADH|AECDH|IDEA|SEED|RC2", c):
        return mk(KE, u, "TLS 1.2 or earlier suite", FIX, "Contains a broken, anonymous, or export-grade component.", True)
    if re.search(r"-SHA$", c):
        return mk(KE, u, "TLS 1.2 or earlier suite", FIX, "Legacy CBC suite with HMAC-SHA1.", True)
    static_rsa = u.startswith(("TLS_RSA_WITH", "SSL_RSA_WITH")) or not re.match(
        r"(TLS_|SSL_)?(ECDHE|DHE|EDH|ECDH|DH|PSK|SRP)", u)
    if static_rsa:
        return mk(KE, u, "TLS 1.2 suite", REPLACE,
                  "Static RSA key exchange: no forward secrecy, so recorded traffic falls to one key.", True)
    if u in CNSA1_SUITES:
        return mk(KE, u, "TLS 1.2 suite", INTERIM,
                  "A CNSA 1.0 TLS 1.2 suite when paired with P-384 or keys of 3072 bits and up. Quantum-vulnerable.", True)
    return mk(KE, u, "TLS 1.2 suite", SYM,
              "Forward-secret classical suite below CNSA parameters (AES-128, SHA-256, CBC, or ChaCha20). Key exchange is quantum-vulnerable.", True)


CIPHER_KEYWORDS = {
    "ALL": FIX, "COMPLEMENTOFALL": FIX, "LOW": FIX, "MEDIUM": FIX, "EXP": FIX, "EXPORT": FIX,
    "EXPORT40": FIX, "EXPORT56": FIX, "ANULL": FIX, "ENULL": FIX, "NULL": FIX, "RC4": FIX,
    "3DES": FIX, "DES": FIX, "MD5": FIX, "ADH": FIX, "AECDH": FIX, "KRSA": REPLACE, "RSA": REPLACE,
    "SHA1": FIX, "SHA": FIX, "HIGH": UNKNOWN, "DEFAULT": UNKNOWN,
}

SSH_KEX = {
    "diffie-hellman-group1-sha1": lambda: mk(KE, "DH", "1024-bit, SHA-1", FIX, "Weak today.", True),
    "diffie-hellman-group14-sha1": lambda: mk(KE, "DH", "2048-bit, SHA-1", FIX, "SHA-1 key exchange hash.", True),
    "diffie-hellman-group-exchange-sha1": lambda: mk(KE, "DH", "group exchange, SHA-1", FIX, "SHA-1 key exchange hash.", True),
    "diffie-hellman-group14-sha256": lambda: dh(2048, "group14"),
    "diffie-hellman-group15-sha512": lambda: dh(3072, "group15"),
    "diffie-hellman-group16-sha512": lambda: dh(4096, "group16"),
    "diffie-hellman-group17-sha512": lambda: dh(6144, "group17"),
    "diffie-hellman-group18-sha512": lambda: dh(8192, "group18"),
    "diffie-hellman-group-exchange-sha256": lambda: dh(None, "group exchange, size set by the moduli file"),
    "ecdh-sha2-nistp256": lambda: curve("P-256", KE),
    "ecdh-sha2-nistp384": lambda: curve("P-384", KE),
    "ecdh-sha2-nistp521": lambda: curve("P-521", KE),
    "curve25519-sha256": lambda: curve("X25519", KE),
    "sntrup761x25519-sha512": lambda: group("sntrup761x25519-sha512"),
    "mlkem768x25519-sha256": lambda: group("mlkem768x25519-sha256"),
    "mlkem768nistp256-sha256": lambda: group("mlkem768nistp256-sha256"),
    "mlkem1024nistp384-sha384": lambda: group("mlkem1024nistp384-sha384"),
}
SSH_KEY = {
    "ssh-rsa": lambda: mk(SIG, "RSA", "SHA-1 signature (ssh-rsa)", FIX, "The ssh-rsa signature scheme uses SHA-1.", True),
    "rsa-sha2-256": lambda: rsa(None, SIG),
    "rsa-sha2-512": lambda: rsa(None, SIG),
    "ssh-dss": lambda: mk(SIG, "DSA", "1024-bit", FIX, "DSA is removed from current OpenSSH and named in the advisory.", True),
    "ecdsa-sha2-nistp256": lambda: curve("P-256", SIG),
    "ecdsa-sha2-nistp384": lambda: curve("P-384", SIG),
    "ecdsa-sha2-nistp521": lambda: curve("P-521", SIG),
    "ssh-ed25519": lambda: curve("Ed25519", SIG),
}
SSH_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9-])(" + "|".join(
    re.escape(k) for k in sorted(list(SSH_KEX) + list(SSH_KEY), key=len, reverse=True)) + r")(?![A-Za-z0-9-])")


def ssh_cipher(t):
    k = t.lower().split("@")[0]
    if re.search(r"3des|arcfour|blowfish|cast128|rijndael|-cbc$", k):
        return mk(SYMF, t, "SSH cipher", FIX, "Deprecated SSH cipher or CBC mode.", False)
    return symalg(k) or None


def ssh_mac(t):
    k = t.lower().split("@")[0].replace("-etm", "")
    if re.search(r"md5|sha1|ripemd|umac-64", k):
        return mk(HASH, t, "SSH MAC", FIX, "Deprecated SSH MAC.", False)
    if "sha2-512" in k:
        return mk(HASH, "HMAC-SHA-512", "SSH MAC", CNSA2, "Meets CNSA.", False)
    if "sha2-256" in k or "umac-128" in k:
        return mk(HASH, t, "SSH MAC", SYM, "Not quantum-broken. Below the CNSA hash size.", False)
    return None


JOSE = {"RS": "RSA PKCS#1 v1.5", "PS": "RSA-PSS"}


def jose(alg):
    a = alg.strip()
    m = re.fullmatch(r"(RS|PS)(256|384|512)", a)
    if m:
        f = rsa(None, SIG)
        f["algorithm"] = "RSA (%s)" % a
        return f
    m = re.fullmatch(r"ES(256|384|512)(K)?", a)
    if m:
        f = curve("secp256k1" if m.group(2) else {"256": "P-256", "384": "P-384", "512": "P-521"}[m.group(1)], SIG)
        f["algorithm"] = "ECDSA (%s)" % a
        return f
    if a == "EdDSA":
        return mk(SIG, "EdDSA", "JOSE EdDSA", REPLACE, CURVES["ed25519"][2], True)
    m = re.fullmatch(r"HS(256|384|512)", a)
    if m:
        if m.group(1) == "256":
            return mk(SIG, "HMAC-SHA-256 (HS256)", "", SYM, "Symmetric, not quantum-broken. Below the CNSA hash size.", False)
        return mk(SIG, "HMAC-SHA-%s (%s)" % (m.group(1), a), "", CNSA2, "Symmetric MAC at a CNSA hash size.", False)
    if a.lower() == "none":
        return mk(SIG, "none", "unsigned tokens accepted", FIX, "Tokens with alg none carry no signature.", False)
    return None


def sig_name(name):
    """Java, OpenSSL, X.509 style names: SHA256withRSA, ecdsa-with-SHA384, RSA-SHA1, Ed25519."""
    out = []
    k = norm(name)
    pq = pq_sig(name) if re.search(r"mldsa|dilithium|slhdsa|sphincs|falcon|fndsa|xmss|hsslms|lmssha", k) else None
    if pq:
        return [pq]
    hm = re.search(r"(md2|md4|md5|sha512256|sha3384|sha3512|sha3256|sha1|sha224|sha256|sha384|sha512)", k)
    if hm and HASHES.get(hm.group(1)) == FIX:
        h = hashalg(hm.group(1), "signature hash", "medium")
        h["note"] = "Broken hash inside a signature."
        out.append(h)
    if "ecdsa" in k:
        out.append(mk(SIG, "ECDSA", "curve not visible", UNKNOWN, "Quantum-vulnerable. The curve decides replace (not P-384) or interim.", True, "low"))
    elif "eddsa" in k or "ed25519" in k or "ed448" in k:
        out.append(curve("Ed448" if "448" in k else "Ed25519", SIG))
    elif "dsa" in k:
        out.append(mk(SIG, "DSA", "", REPLACE, "The advisory names DSA among algorithms not approved in CNSA 1.0 or 2.0.", True))
    elif "rsa" in k:
        out.append(rsa(None, SIG))
    return out


# ---------------------------------------------------------------- handlers

def split_tokens(s):
    return [t for t in re.split(r"[\s,:;|\[\]{}()\"']+", s) if t]


def look(ctx, pattern, ahead=6, behind=0):
    lo = max(0, ctx["i"] - behind)
    hi = min(len(ctx["lines"]), ctx["i"] + ahead + 1)
    for j in range(lo, hi):
        if len(ctx["lines"][j]) > MAX_LINE:
            continue
        mm = re.search(pattern, ctx["lines"][j])
        if mm:
            return mm
    return None


def h_tls_list(m, ctx):
    out, seen13, real = [], False, False
    for t in split_tokens(m.group(1)):
        if t[0] in "-!":
            continue
        v = tls_ver(t.lstrip("+"))
        if not v:
            continue
        if v[1] is not None:
            real = True
            seen13 = seen13 or v[1] >= 1.3
        out.append(tls_enabled(v))
    if real and not seen13:
        out.append(mk(PROTO, "TLS 1.3", "not in the enabled list", INTERIM,
                      "TLS 1.3 is not enabled here. Post-quantum key exchange for TLS exists only in 1.3.", True))
    return out


def h_apache_protocol(m, ctx):
    toks = split_tokens(m.group(1))
    out = h_tls_list(m, ctx)
    if any(t.lower() == "all" for t in toks):
        off = {tls_ver(t[1:])[0] for t in toks if t[0] == "-" and tls_ver(t[1:])}
        for label in ("TLS 1.0", "TLS 1.1"):
            if label not in off:
                out.append(mk(PROTO, label, "enabled by 'all'", FIX, "Deprecated protocol version left on by SSLProtocol all.", True))
        if "TLS 1.2" not in off:
            out.append(mk(PROTO, "TLS 1.2", "enabled by 'all'", INTERIM, TLS12_NOTE, True))
    return out


def h_tls_min(m, ctx):
    v = tls_ver(m.group(1))
    if not v or v[1] is None:
        return []
    f = tls_enabled(v, "minimum version")
    if v[1] >= 1.3:
        f["note"] = "TLS 1.3 only. " + TLS13_NOTE
    elif v[1] >= 1.2:
        f["note"] = "TLS 1.2 is still accepted. " + TLS12_NOTE
    else:
        f["note"] = "Minimum allows a deprecated protocol version."
    return [f]


def h_tls_max(m, ctx):
    v = tls_ver(m.group(1))
    if not v or v[1] is None or v[1] >= 1.3:
        return []
    f = tls_enabled(v, "maximum version")
    f["note"] = "TLS 1.3 is capped off here. Post-quantum key exchange for TLS exists only in 1.3."
    if f["status"] == INTERIM:
        f["status"] = REPLACE
    return [f]


def h_tls_pinned(m, ctx):
    v = tls_ver(m.group(1))
    if not v:
        return []
    f = tls_enabled(v, "pinned version")
    if v[1] is not None and 1.2 <= v[1] < 1.3:
        f["note"] = "Pinned to TLS 1.2, so 1.3 and its PQC key exchange are unavailable. " + TLS12_NOTE
    return [f]


def h_dotnet_proto(m, ctx):
    name = m.group(1)
    table = {"Ssl2": ("SSL 2.0", 0.0), "Ssl3": ("SSL 3.0", 0.0), "Tls": ("TLS 1.0", 1.0), "Tls11": ("TLS 1.1", 1.1),
             "Tls12": ("TLS 1.2", 1.2), "Tls13": ("TLS 1.3", 1.3)}
    return [tls_enabled(table[name])] if name in table else []


def h_cipher_keywords(m, ctx):
    out = []
    for t in split_tokens(m.group(1)):
        if t[0] in "!-" or "+" in t.strip("+") and False:
            continue
        key = t.lstrip("+").upper()
        if key in CIPHER_KEYWORDS and not SUITE_RE.fullmatch(t):
            st = CIPHER_KEYWORDS[key]
            note = {FIX: "Cipher string keyword that admits weak suites.",
                    REPLACE: "Admits static RSA key exchange: no forward secrecy.",
                    UNKNOWN: "Expands to whatever the linked OpenSSL defines: resolve with 'openssl ciphers -v'."}[st]
            out.append(mk(KE, "cipher keyword " + key, "", st, note, True if st != UNKNOWN else None, "low" if st == UNKNOWN else "medium"))
    return out


def h_suites(m, ctx):
    return [suite(m.group(1))]


def h_groups(m, ctx):
    out = []
    for t in split_tokens(m.group(1)):
        t = t.lstrip("?*/").split(".")[-1]
        if t.lower() in ("auto", "tls", "curveid"):
            continue
        f = group(t)
        if f:
            out.append(f)
    if any(f["status"] in (PQC, CNSA2) for f in out):
        # A classical group listed behind a post-quantum one is an interoperability fallback.
        # TLS 1.3 authenticates the negotiation, so it is not a silent downgrade path.
        for f in out:
            if f["status"] not in (PQC, CNSA2):
                f["fallback"] = True
                f["parameter"] = (f["parameter"] + ", fallback behind a PQ group").strip(", ")
                f["note"] = ("Classical fallback for peers without PQC. Sessions that negotiate it are still "
                             "quantum-vulnerable: track how many do, and drop it when they stop. " + f["note"])
    return out


def h_group_token(m, ctx):
    f = group(m.group(1))
    return [f] if f else []


def h_curve_token(m, ctx):
    f = curve(m.group(1), ASYM, "low")
    return [f] if f else []


def h_curve_ke(m, ctx):
    f = curve(m.group(1), KE)
    return [f] if f else []


def h_curve_sig(m, ctx):
    f = curve(m.group(1), SIG)
    return [f] if f else []


def h_go_elliptic(m, ctx):
    fn = SIG if "ecdsa" in ctx["line"] else (KE if "ecdh" in ctx["line"] else ASYM)
    f = curve(m.group(1), fn)
    return [f] if f else []


def h_dhparam(m, ctx):
    bits = re.search(r"(\d{3,5})", os.path.basename(m.group(1)))
    f = dh(bits.group(1) if bits else None, "dhparam file")
    if not bits:
        f["note"] += " Size is in the referenced file: read it with 'openssl dhparam -in FILE -text -noout'."
    return [f]


def h_dh_bits(m, ctx):
    return [dh(m.group(1))]


def h_rsa_bits(m, ctx):
    return [rsa(m.group(1), ASYM)]


def h_rsa_unknown(m, ctx):
    mm = look(ctx, r"(?:key_size|modulusLength|bits|keysize|key_bits|initialize)\W{1,4}(\d{3,5})", 5)
    return [rsa(mm.group(1) if mm else None, ASYM)]


def h_ssh_directive(m, ctx):
    kind, val = m.group(1).lower(), m.group(2)
    out = []
    for t in val.split(","):
        t = t.strip().strip("\"'")
        if not t or t[0] in "-!":
            continue
        t = t.lstrip("+^")
        base = t.replace("-cert-v01@openssh.com", "").replace("sk-", "")
        short = base.split("@")[0]
        f = None
        if kind == "kexalgorithms":
            f = (SSH_KEX.get(base) or SSH_KEX.get(short) or (lambda: None))()
        elif kind == "ciphers":
            f = ssh_cipher(t)
        elif kind == "macs":
            f = ssh_mac(t)
        else:
            f = (SSH_KEY.get(base) or SSH_KEY.get(short) or (lambda: None))()
        if f:
            out.append(f)
    return out


def ssh_pub_bits(blob):
    try:
        raw = base64.b64decode(blob + "=" * (-len(blob) % 4))
        parts, off = [], 0
        while off + 4 <= len(raw) and len(parts) < 3:
            n = int.from_bytes(raw[off:off + 4], "big")
            parts.append(raw[off + 4:off + 4 + n])
            off += 4 + n
        if parts and parts[0] == b"ssh-rsa" and len(parts) == 3:
            return int.from_bytes(parts[2], "big").bit_length()
    except Exception:
        return None
    return None


def h_ssh_token(m, ctx):
    tok = m.group(1)
    rest = ctx["line"][m.end():]
    pub = re.match(r"\s+(AAAA[A-Za-z0-9+/=]+)", rest)
    if pub:
        if tok == "ssh-rsa":
            f = rsa(ssh_pub_bits(pub.group(1)), SIG)
        else:
            f = (SSH_KEY.get(tok) or (lambda: None))()
        if f:
            f["surface"] = "key-material"
            f["parameter"] = (f["parameter"] + ", SSH public key").strip(", ")
        return [f] if f else []
    if re.match(r"\s*(?:kexalgorithms|hostkeyalgorithms|pubkeyaccepted|ciphers|macs)", ctx["line"], re.I):
        return []
    f = (SSH_KEX.get(tok) or SSH_KEY.get(tok) or (lambda: None))()
    if f:
        f["confidence"] = "low"
    return [f] if f else []


def h_ssh_keygen(m, ctx):
    line = ctx["line"]
    t = re.search(r"-t\s+([\w-]+)", line)
    b = re.search(r"-b\s+(\d+)", line)
    typ = (t.group(1) if t else "default").lower()
    if typ == "rsa":
        f = rsa(b.group(1) if b else 3072, SIG)
        if not b:
            f["note"] = "No -b given: current ssh-keygen defaults to 3072 bits, older builds to 2048. " + f["note"]
            f["confidence"] = "low"
    elif typ == "dsa":
        f = mk(SIG, "DSA", "1024-bit", FIX, "DSA is removed from current OpenSSH.", True)
    elif typ.startswith("ecdsa"):
        f = curve({"256": "P-256", "384": "P-384", "521": "P-521"}.get(b.group(1) if b else "256", "P-256"), SIG)
    elif typ.startswith("ed25519") or typ == "default":
        f = curve("Ed25519", SIG)
        if typ == "default":
            f["confidence"] = "low"
            f["note"] = "No -t given: current ssh-keygen defaults to Ed25519. " + f["note"]
    else:
        return []
    f["surface"] = "ssh"
    return [f]


def h_hostkey(m, ctx):
    name = os.path.basename(m.group(1)).lower()
    if "ed25519" in name:
        return [curve("Ed25519", SIG)]
    if "ecdsa" in name:
        f = mk(SIG, "ECDSA", "curve not visible", UNKNOWN, "Host key curve is in the key file: 'ssh-keygen -lf FILE.pub'.", True, "low")
        return [f]
    if "dsa" in name:
        return [mk(SIG, "DSA", "1024-bit", FIX, "DSA host key.", True)]
    if "rsa" in name:
        f = rsa(None, SIG)
        f["note"] += " Read it with 'ssh-keygen -lf FILE.pub'."
        return [f]
    return []


def ipsec_component(c):
    k = c.lower().strip("!\"'")
    if not k:
        return None
    m = re.fullmatch(r"modp(\d+)(s\d+)?", k)
    if m:
        return group(k)
    m = re.fullmatch(r"ecp(\d+)(bp)?", k)
    if m:
        return mk(KE, "ECDH", "brainpool P-%s" % m.group(1), REPLACE, "Not a CNSA curve.", True) if m.group(2) else curve("P-" + m.group(1), KE)
    if k in ("curve25519", "x25519", "curve448", "x448"):
        return curve(k, KE)
    m = re.fullmatch(r"(?:ke\d_)?mlkem(512|768|1024)", k)
    if m:
        return group("mlkem" + m.group(1))
    m = re.fullmatch(r"(?:prf)?(md5|sha1|sha|sha256|sha384|sha512|sha2_256|sha2_384|sha2_512)(?:_\d+)?", k)
    if m:
        f = hashalg(m.group(1).replace("sha2_", "sha"), "IPsec integrity or PRF", "medium")
        if f and f["status"] == FIX:
            f["note"] = "Deprecated hash in an IPsec proposal."
        return f
    if re.match(r"(3des|des|null|blowfish|cast|aes|chacha|camellia)", k):
        return symalg(k)
    return None


def h_ipsec(m, ctx):
    out = []
    for prop in re.split(r"[,\s]+", m.group(1).split("#")[0]):
        for comp in prop.split("-"):
            f = ipsec_component(comp)
            if f:
                out.append(f)
    return out


def h_ike_numbers(m, ctx):
    return [f for f in (ike_group(n) for n in re.findall(r"\d+", m.group(1))) if f]


def h_ike_algs(m, ctx):
    out = []
    for t in re.findall(r"[A-Za-z0-9_-]+", m.group(1)):
        k = t.lower()
        f = symalg(k) if re.match(r"(aes|3des|des)", k) else hashalg(k.replace("sha2-", "sha"), "IPsec integrity", "medium")
        if f:
            out.append(f)
    return out


def h_wifi(m, ctx):
    out = []
    for t in split_tokens(m.group(2).split("#")[0]):
        k = t.upper()
        if k in ("NONE", "IEEE8021X") or "WEP" in k:
            out.append(mk(AUTH, "Wi-Fi " + k, "", FIX, "Open or WEP-era Wi-Fi security.", False))
        elif k in ("WPA-PSK", "WPA-PSK-SHA256", "FT-PSK"):
            out.append(mk(KE, "WPA2-PSK", k, SYM, "Pre-shared-key handshake: symmetric, strength rests on the passphrase. Not a CNSA profile.", False))
        elif k in ("SAE", "FT-SAE", "OWE"):
            out.append(mk(KE, "WPA3 " + k, "ECC group 19 (P-256) unless sae_groups says otherwise", REPLACE,
                          "SAE and OWE run an elliptic-curve exchange, which is quantum-vulnerable.", True, "low"))
        elif "SUITE-B-192" in k:
            out.append(mk(KE, "WPA3-Enterprise 192-bit", k, INTERIM, "The CNSA 1.0 aligned Wi-Fi mode (P-384). Quantum-vulnerable.", True))
        elif k.startswith("WPA-EAP") or k == "FT-EAP":
            out.append(mk(AUTH, "WPA-Enterprise", k, UNKNOWN, "Strength depends on the EAP method and its certificates.", True, "low"))
    return out


def h_wifi_weak(m, ctx):
    return [mk(SYMF, "Wi-Fi " + m.group(1).upper(), "", FIX, "TKIP, WEP, or WPA1 is deprecated.", False)]


def h_yaml_keyalg(m, ctx):
    alg = m.group(1).lower()
    size = look(ctx, r"\b(?:size|keySize|key_size)\s*:\s*[\"']?(\d+)", 4, 4)
    if alg == "rsa":
        return [rsa(size.group(1) if size else 2048, CERT)] if size else [rsa(None, CERT)]
    if alg in ("ecdsa", "ec"):
        bits = size.group(1) if size else "256"
        f = curve({"256": "P-256", "384": "P-384", "521": "P-521"}.get(bits, "P-256"), CERT)
        if f and not size:
            f["confidence"] = "low"
            f["note"] = "No size given: the usual default is P-256. " + f["note"]
        return [f] if f else []
    if alg == "ed25519":
        return [curve("Ed25519", SIG)]
    return []


def h_json_keyalg(m, ctx):
    alg = m.group(1).lower()
    size = m.group(2) if m.lastindex and m.lastindex >= 2 and m.group(2) else None
    if not size:
        mm = look(ctx, r"[\"']size[\"']\s*:\s*(\d+)", 3)
        size = mm.group(1) if mm else None
    if alg == "rsa":
        return [rsa(size, CERT)]
    f = curve({"256": "P-256", "384": "P-384", "521": "P-521"}.get(str(size), "P-256"), CERT)
    return [f] if f else []


def h_openssl_genpkey(m, ctx):
    line = ctx["line"]
    alg = m.group(1).lower()
    if alg in ("rsa", "rsa-pss"):
        b = re.search(r"rsa_keygen_bits:(\d+)", line)
        f = rsa(b.group(1) if b else 2048, ASYM)
        if not b:
            f["confidence"] = "low"
            f["note"] = "No rsa_keygen_bits given: the OpenSSL default is 2048. " + f["note"]
        return [f]
    if alg == "ec":
        c = re.search(r"ec_paramgen_curve:([\w-]+)", line)
        f = curve(c.group(1), ASYM) if c else mk(ASYM, "EC", "curve not visible", UNKNOWN, "Quantum-vulnerable.", True, "low")
        return [f] if f else []
    f = curve(alg, ASYM) or pq_kem(alg) or pq_sig(alg)
    if not f and alg in ("dsa", "dh"):
        f = mk(SIG, "DSA", "", REPLACE, "The advisory names DSA.", True) if alg == "dsa" else dh(None)
    return [f] if f else []


def h_openssl_newkey(m, ctx):
    spec = m.group(1).lower()
    mm = re.fullmatch(r"rsa:(\d+)", spec)
    if mm:
        return [rsa(mm.group(1), CERT)]
    if spec.startswith("ec"):
        c = re.search(r"ec_paramgen_curve:([\w-]+)", ctx["line"])
        f = curve(c.group(1), CERT) if c else None
        return [f] if f else [mk(CERT, "EC", "curve not visible", UNKNOWN, "Quantum-vulnerable.", True, "low")]
    f = curve(spec, CERT) or pq_sig(spec)
    return [f] if f else []


def h_openssl_digest_flag(m, ctx):
    f = hashalg(m.group(1), "signature hash", "medium")
    if f and f["status"] == FIX:
        f["note"] = "Broken hash used for a signature or certificate."
    return [f] if f else []


def h_keytool(m, ctx):
    line = ctx["line"]
    alg = m.group(1).upper()
    size = re.search(r"-keysize\s+(\d+)", line)
    out = []
    if alg == "RSA":
        f = rsa(size.group(1) if size else None, CERT)
        if not size:
            f["note"] = "No -keysize given: the keytool default depends on the JDK version. " + f["note"]
        out.append(f)
    elif alg == "DSA":
        out.append(dsa(size.group(1) if size else None, CERT))
    elif alg == "EC":
        out.append(curve({"256": "P-256", "384": "P-384", "521": "P-521"}.get(size.group(1) if size else "256", "P-256"), CERT))
    else:
        f = pq_sig(alg) or pq_kem(alg)
        if f:
            out.append(f)
    sa = re.search(r"-sigalg\s+([\w-]+)", line)
    if sa:
        out += sig_name(sa.group(1))
    return [f for f in out if f]


def h_certbot(m, ctx):
    line = ctx["line"]
    if re.search(r"--key-type[= ]ecdsa", line):
        c = re.search(r"--elliptic-curve[= ]([\w-]+)", line)
        f = curve(c.group(1) if c else "secp256r1", CERT)
        return [f] if f else []
    b = re.search(r"--rsa-key-size[= ](\d+)", line)
    if b:
        return [rsa(b.group(1), CERT)]
    return []


SIGN_TOOLS = [
    (r"\bcosign\s+(?:sign|sign-blob|attest)\b|sigstore/cosign-installer", "cosign",
     "cosign keyless and generated keys default to ECDSA P-256; a KMS or supplied key decides otherwise."),
    (r"\bgpg2?\b[^\n#]*(?:--detach-sign|--clearsign|--sign\b|\s-[a-z]*s[a-z]*b?\b)|ghaction-import-gpg|\bdebsign\b|\bdpkg-sig\b|\brpm(?:sign)?\b[^\n]*--(?:add|re)sign", "OpenPGP",
     "Algorithm lives in the signing key, not the command: 'gpg --list-keys --with-colons' shows it."),
    (r"\bcodesign\s+(?:-[a-zA-Z]*s|--sign)\b|import-codesign-certs", "Apple codesign", "Algorithm comes from the Apple-issued certificate."),
    (r"\bsigntool(?:\.exe)?\s+sign\b|\bosslsigncode\s+sign\b|AzureSignTool", "Authenticode", "Algorithm comes from the code-signing certificate; /fd sets the digest."),
    (r"\bjarsigner\b|\bapksigner\s+sign\b", "JAR/APK signing", "Algorithm comes from the keystore key and -sigalg."),
    (r"\bminisign\s+-[A-Za-z]*S|\bsignify\s+-S", "minisign/signify", "Ed25519 by design."),
    (r"\bnotation\s+sign\b", "Notation", "Algorithm comes from the signing certificate."),
    (r"\bsbsign\b|\bpesign\b", "UEFI Secure Boot signing", "Algorithm comes from the signing certificate. Firmware trust chains are the slowest to change."),
    (r"\bopenssl\s+(?:dgst|cms|smime|pkeyutl)\b[^\n#]*\s-sign\b", "openssl signing", "Algorithm comes from the key passed with -sign or -inkey."),
]


def h_sign_tool(m, ctx):
    line = ctx["line"]
    for pat, name, note in SIGN_TOOLS:
        if re.search(pat, line):
            if name == "minisign/signify":
                f = curve("Ed25519", SIG)
                f["note"] = "minisign and signify sign with Ed25519. " + f["note"]
                return [f]
            return [mk(SIG, name, "algorithm set by the key or certificate", UNKNOWN,
                       note + " Software and firmware signing is advisory action 4.", True, "low")]
    return []


def h_cloud_policy(m, ctx):
    p = m.group(1)
    u = p.upper()
    note = " Policy contents are defined by the provider: confirm against its current documentation."
    if "PQ" in re.split(r"[-_]", u):
        return [mk(PROTO, "TLS policy " + p, "post-quantum hybrid policy", PQC, "Named as a post-quantum policy." + note, False, "low")]
    if re.search(r"TLS13-1-3|TLS-1-3|TLS_1_3|TLSV1\.3", u):
        return [mk(PROTO, "TLS policy " + p, "TLS 1.3 only", CNSA2, TLS13_NOTE + note, None, "low")]
    if re.search(r"TLS13-1-2|TLS-1-2|TLS_1_2|TLSV1\.2|FS-1-2|TLS12", u):
        return [mk(PROTO, "TLS policy " + p, "TLS 1.2 minimum", INTERIM, TLS12_NOTE + note, True, "low")]
    if re.search(r"2016-08|2015-05|TLS-1-0|TLS-1-1|TLS_1_0|TLS_1_1|TLSV1($|_2016|\.1)|SSLV3|COMPATIBLE", u):
        return [mk(PROTO, "TLS policy " + p, "allows TLS 1.0 or 1.1", FIX, "Legacy policy that still accepts deprecated protocol versions." + note, True, "low")]
    return [mk(PROTO, "TLS policy " + p, "", UNKNOWN, "Unrecognized policy name." + note, None, "low")]


def h_sslmode(m, ctx):
    v = m.group(1).lower()
    if v in ("disable", "allow", "prefer", "false"):
        return [mk(PROTO, "transport encryption not enforced", "sslmode=" + v, FIX,
                   "The connection can run in cleartext. Not a PQC item, but there is nothing to migrate until it is encrypted.", False)]
    return [mk(AUTH, "server certificate not verified", "sslmode=" + v, FIX,
               "Encrypted without verifying the server: use verify-full.", False, "low")]


def h_verify_off(m, ctx):
    return [mk(AUTH, "certificate or host key verification disabled", m.group(0).strip()[:40], FIX,
               "Verification is off, so the algorithms in use protect nothing against an active attacker.", False)]


def h_node_keypair(m, ctx):
    typ = m.group(1).lower()
    if typ in ("rsa", "rsa-pss"):
        mm = look(ctx, r"modulusLength\s*:\s*(\d+)", 6)
        return [rsa(mm.group(1) if mm else None, ASYM)]
    if typ == "ec":
        mm = look(ctx, r"namedCurve\s*:\s*[\"']([^\"']+)", 6)
        f = curve(mm.group(1), ASYM) if mm else mk(ASYM, "EC", "curve not visible", UNKNOWN, "Quantum-vulnerable.", True, "low")
        return [f] if f else []
    if typ == "dsa":
        return [mk(SIG, "DSA", "", REPLACE, "The advisory names DSA.", True)]
    if typ == "dh":
        return [dh(None)]
    f = curve(typ, ASYM) or pq_kem(typ) or pq_sig(typ)
    return [f] if f else []


def h_named_curve(m, ctx):
    f = curve(m.group(1), ASYM)
    return [f] if f else []


def h_node_sign(m, ctx):
    return sig_name(m.group(1)) or [f for f in [hashalg(m.group(1), "signature hash", "medium")] if f]


def h_hash(m, ctx):
    f = hashalg(m.group(1))
    return [f] if f else []


def h_hmac(m, ctx):
    f = hashalg(m.group(1), "HMAC")
    if f and f["status"] == FIX:
        f["note"] = "HMAC with a deprecated hash. HMAC-SHA1 is not practically broken, but it is below every current profile."
    return [f] if f else []


def h_sym(m, ctx):
    f = symalg(m.group(1))
    return [f] if f else []


def h_jose(m, ctx):
    f = jose(m.group(1))
    if f:
        f["confidence"] = "medium" if re.search(r"(?i)alg|jwt|jws|jose|sign|verify|token", ctx["line"]) else "low"
    return [f] if f else []


def h_jose_none(m, ctx):
    return [jose("none")]


def h_go_jwt(m, ctx):
    f = jose("EdDSA" if m.group(1) == "EdDSA" else m.group(1) + m.group(2))
    return [f] if f else []


def h_java_kpg(m, ctx):
    alg = m.group(1)
    k = alg.upper()
    if k == "RSA" or k == "RSASSA-PSS":
        mm = look(ctx, r"\.initialize\(\s*(\d{3,5})", 6)
        return [rsa(mm.group(1) if mm else None, ASYM)]
    if k in ("EC", "ECDSA", "ECDH"):
        mm = look(ctx, r"ECGenParameterSpec\(\s*\"([^\"]+)\"", 6) or look(ctx, r"\.initialize\(\s*(\d{3})\b", 6)
        if mm:
            v = mm.group(1)
            f = curve({"256": "P-256", "384": "P-384", "521": "P-521"}.get(v, v), ASYM)
            return [f] if f else []
        return [mk(ASYM, "EC", "curve not visible", UNKNOWN, "Quantum-vulnerable. The curve decides replace or interim.", True, "low")]
    if k == "DSA":
        mm = look(ctx, r"\.initialize\(\s*(\d{3,5})", 6)
        return [dsa(mm.group(1) if mm else None)]
    if k in ("DH", "DIFFIEHELLMAN"):
        mm = look(ctx, r"\.initialize\(\s*(\d{3,5})", 6)
        return [dh(mm.group(1) if mm else None)]
    f = curve(alg, ASYM) or pq_kem(alg) or pq_sig(alg)
    if not f and k in ("XDH", "EDDSA"):
        f = curve("X25519" if k == "XDH" else "Ed25519", ASYM)
    return [f] if f else []


def h_java_sig(m, ctx):
    return sig_name(m.group(1))


def h_java_ka(m, ctx):
    k = m.group(1).upper()
    if k in ("ECDH", "ECMQV"):
        return [mk(KE, "ECDH", "curve not visible", UNKNOWN, "Quantum-vulnerable. The curve decides replace or interim.", True, "low")]
    if k in ("DH", "DIFFIEHELLMAN"):
        return [dh(None)]
    f = curve("X25519" if k == "XDH" else k, KE) or pq_kem(k)
    return [f] if f else []


def h_java_kem(m, ctx):
    f = pq_kem(m.group(1)) or (mk(KE, m.group(1), "", UNKNOWN, "A KEM API call: confirm the algorithm.", None, "low"))
    return [f]


def h_java_cipher(m, ctx):
    t = m.group(1)
    k = t.upper()
    if k.startswith("RSA"):
        f = rsa(None, KE)
        f["note"] = "RSA encryption or key transport. " + f["note"]
        return [f]
    f = symalg(t.replace("/", "-"))
    return [f] if f else []


def h_dotnet_rsa(m, ctx):
    f = rsa(m.group(1) if m.lastindex and m.group(1) else None, ASYM)
    return [f]


def h_fixed(function, algorithm, parameter, status, note, qv, conf="medium"):
    def handler(m, ctx):
        return [mk(function, algorithm, parameter, status, note, qv, conf)]
    return handler


def h_pq_token(m, ctx):
    f = pq_kem(m.group(1)) or pq_sig(m.group(1))
    if not f and re.search(r"(?i)oqs|frodo|mceliece|hqc", m.group(1)):
        f = mk(ASYM, m.group(1), "", PQC, "A post-quantum library or algorithm outside FIPS 203/204/205: confirm what it is used for.", False, "low")
    return [f] if f else []


def h_ring(m, ctx):
    t = m.group(1)
    k = t.upper()
    if k.startswith("ED25519"):
        return [curve("Ed25519", SIG)]
    if k.startswith("ECDSA_P256"):
        return [curve("P-256", SIG)]
    if k.startswith("ECDSA_P384"):
        return [curve("P-384", SIG)]
    if k.startswith("ECDH_P256"):
        return [curve("P-256", KE)]
    if k.startswith("ECDH_P384"):
        return [curve("P-384", KE)]
    mm = re.match(r"RSA_(?:PKCS1|PSS)_(\d{4})", k)
    if mm:
        return [rsa(mm.group(1), SIG)]
    if k.startswith("RSA_"):
        return [rsa(None, SIG)]
    return []


def h_rust_crate(m, ctx):
    c = m.group(1)
    table = {"x25519_dalek": ("X25519", KE), "ed25519_dalek": ("Ed25519", SIG), "p256": ("P-256", ASYM),
             "p384": ("P-384", ASYM), "k256": ("secp256k1", ASYM), "p521": ("P-521", ASYM)}
    if c in table:
        f = curve(*table[c])
        return [f] if f else []
    return h_pq_token(m, ctx)


def h_tls_endpoint(m, ctx):
    return [mk(PROTO, "TLS", "versions and groups left to runtime defaults unless set nearby", UNKNOWN,
               "A TLS endpoint or context. What it negotiates depends on settings near this line and on the runtime version: see components.",
               None, "low")]


def h_cert_ref(m, ctx):
    return [mk(CERT, "certificate", "file referenced: " + os.path.basename(m.group(1).strip("\"';")), UNKNOWN,
               "The certificate is deployed, not in this file. Inspect the deployed one (tls_probe.py or 'openssl x509 -noout -text').",
               None, "low")]


def h_php_bits(m, ctx):
    return [rsa(m.group(1), ASYM)]


def h_c_groups(m, ctx):
    return h_groups(m, ctx)


def h_nid(m, ctx):
    t = m.group(1).replace("X9_62_", "")
    f = curve(t, ASYM)
    return [f] if f else []


# ---------------------------------------------------------------- rules

RULES = []


def R(rid, surface, pattern, handler, exts=None, hint=None, flags=0, names=None):
    RULES.append({"id": rid, "surface": surface, "re": re.compile(pattern, flags), "h": handler,
                  "exts": exts, "hint": tuple(h.lower() for h in (hint or ())), "names": names})


I = re.IGNORECASE
MIN_VER = (r"(?:min(?:imum)?[_-]?(?:tls[_-]?|protocol[_-]?|proto[_-]?|ssl[_-]?)*ver(?:sion)?"
           r"|tls[_-]?(?:version[_-]?)?min(?:imum)?(?:[_-]?version)?|minprotocol(?:version)?|ssl-min-ver)")
MAX_VER = (r"(?:max(?:imum)?[_-]?(?:tls[_-]?|protocol[_-]?|proto[_-]?|ssl[_-]?)*ver(?:sion)?"
           r"|tls[_-]?(?:version[_-]?)?max(?:imum)?(?:[_-]?version)?|maxprotocol(?:version)?|ssl-max-ver|tls-max)")
VER_VAL = r"[\"']?\s*[:=(,\s]\s*(?:\w+\s*,\s*)?[\"']?(?:tls\.|ssl\.TLSVersion\.|TlsVersion\.|SslProtocols\.|TlsProtocolVersion\.)?[\"']?((?:TLS|SSL|Version(?:TLS|SSL))[A-Za-z0-9._]*|1\.[0-3])"

# TLS: protocol versions
R("tls-protocol-list", "tls", r"\b(?:proxy_|grpc_|uwsgi_|mail_)?ssl_protocols\s+([^;#\n]+)", h_tls_list, hint=("ssl_protocols",))
R("tls-protocol-list", "tls", r"ssl-protocols[\"']?\s*[:=]\s*[\"']?([^\"'\n#]+)", h_tls_list, hint=("ssl-protocols",))
R("tls-protocol-list", "tls", r"(?i)\b(?:server\.ssl\.enabled-protocols|enabled[_-]?protocols|sslEnabledProtocols|ssl\.enabled\.protocols|ssl_versions)\b[\"']?\s*[:=]\s*(.+)", h_tls_list, hint=("protocols", "ssl_versions"))
R("tls-apache-protocol", "tls", r"^\s*SSLProtocol\s+(.+)", h_apache_protocol, hint=("sslprotocol",))
R("tls-min-version", "tls", r"(?i)\b" + MIN_VER + VER_VAL, h_tls_min, hint=("min",))
R("tls-max-version", "tls", r"(?i)\b" + MAX_VER + VER_VAL, h_tls_max, hint=("max",))
R("tls-pinned-version", "tls", r"ssl\.PROTOCOL_(SSLv2|SSLv3|SSLv23|TLSv1_1|TLSv1_2|TLSv1|TLS)\b", h_tls_pinned, exts=PY, hint=("protocol_",))
R("tls-pinned-version", "tls", r"SSLContext\.getInstance\(\s*\"(TLSv1(?:\.[0-3])?|SSLv3|SSL|TLS)\"", h_tls_pinned, exts=JV, hint=("sslcontext",))
R("tls-pinned-version", "tls", r"secureProtocol\s*:\s*[\"'](\w+?)_(?:client_|server_)?method", h_tls_pinned, exts=JS, hint=("secureprotocol",))
R("tls-pinned-version", "tls", r"\bcurl\b[^\n|;&]*\s--(tlsv1(?:\.[0-3])?|sslv[23])\b", h_tls_pinned, hint=("curl",))
R("tls-pinned-version", "tls", r"\bssl_version\s*[:=]\s*:?[\"']?(\w+)", h_tls_pinned, exts=RB | PY, hint=("ssl_version",))
R("tls-dotnet-protocol", "tls", r"SslProtocols\.(Ssl2|Ssl3|Tls11|Tls12|Tls13|Tls)\b", h_dotnet_proto, exts=CS, hint=("sslprotocols",))
R("tls-dotnet-protocol", "tls", r"SecurityProtocolType\.(Ssl3|Tls11|Tls12|Tls13|Tls)\b", h_dotnet_proto, exts=CS | {".ps1"}, hint=("securityprotocoltype",))

# TLS: cipher suites and groups
R("tls-cipher-keywords", "tls", r"(?i)\b(?:ssl_ciphers|proxy_ssl_ciphers|SSLCipherSuite|ssl-default-(?:bind|server)-ciphers|CipherString|ssl-ciphers[\"']?\s*[:=]|set_ciphers\(|set_cipher_list\(\s*\w+\s*,|ciphers\s*[:=])\s*[\"']?([^;\n\"']+)", h_cipher_keywords, hint=("cipher",))
R("tls-cipher-suite", "tls", SUITE_RE.pattern, h_suites, hint=("-sha", "_sha", "-md5", "_with_"))
R("tls-groups", "tls", r"\bssl_ecdh_curve\s+([^;#\n]+)", h_groups, hint=("ssl_ecdh_curve",))
R("tls-groups", "tls", r"(?i)\bSSLOpenSSLConfCmd\s+(?:Groups|Curves|ECDHParameters)\s+(.+)", h_groups, hint=("sslopensslconfcmd",))
R("tls-groups", "tls", r"(?:ssl-default-(?:bind|server)-curves|\scurves)\s+(\S+)", h_groups, hint=("curves",))
R("tls-groups", "tls", r"^\s*(?:Groups|Curves)\s*=\s*(.+)", h_groups, hint=("groups", "curves"))
R("tls-groups", "tls", r"CurvePreferences\s*:\s*\[\]tls\.CurveID\{([^}]*)", h_groups, exts=GO, hint=("curvepreferences",))
R("tls-groups", "tls", r"(?i)\b(?:ecdhCurve|ecdh_curves?|curvePreferences|tls[_-]?groups|named[_-]?groups|supported[_-]?groups|set_ecdh_curve|set_groups|kx[_-]?groups)\b[\"']?\s*[:=(]\s*\[?\s*(.+)", h_groups, hint=("curve", "groups"))
R("tls-groups", "tls", r"jdk\.tls\.namedGroups\s*[=:,]\s*[\"']?([^\"'\n]+)", h_groups, hint=("jdk.tls.namedgroups",))
R("tls-groups", "tls", r"SSL_CTX_set1_(?:groups|curves)_list\(\s*\w+\s*,\s*\"([^\"]+)\"", h_c_groups, exts=CC, hint=("ssl_ctx_set1",))
R("tls-go-curve", "tls", r"\btls\.(CurveP256|CurveP384|CurveP521|X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024|X25519Kyber768Draft00|X25519)\b", h_group_token, exts=GO, hint=("tls.",))
R("pq-group-token", "tls", r"(?<![A-Za-z0-9_])(X25519MLKEM768|SecP256r1MLKEM768|SecP384r1MLKEM1024|X25519Kyber768Draft00|X448MLKEM1024|MLKEM(?:512|768|1024))(?![A-Za-z0-9])", h_group_token, hint=("mlkem", "kyber768"))
R("tls-dhparam", "tls", r"\bssl_dhparam\s+([^;\s]+)", h_dhparam, hint=("ssl_dhparam",))
R("tls-dhparam", "tls", r"\bopenssl\s+dhparam\b[^\n|;&]*?\s(\d{3,5})\b", h_dh_bits, hint=("dhparam",))
R("tls-cloud-policy", "tls", r"\b(?:ssl_policy|security_policy|tls_policy|SslPolicy|SecurityPolicy)\b[\"']?\s*[:=]\s*[\"']([A-Za-z0-9._-]+)[\"']", h_cloud_policy, hint=("policy",))
R("tls-cert-ref", "pki-cert", r"^\s*(?:ssl_certificate|ssl_trusted_certificate|ssl_client_certificate|SSLCertificateFile|SSLCACertificateFile)\s+([^;\s]+)", h_cert_ref, hint=("ssl_certificate", "sslcertificatefile", "sslcacertificatefile", "ssl_trusted", "ssl_client"))
R("tls-endpoint", "tls", r"\b(?:https|tls|http2)\.create(?:Secure)?Server\(", h_tls_endpoint, exts=JS, hint=("createserver", "createsecureserver"))
R("tls-endpoint", "tls", r"\b(?:ListenAndServeTLS|tls\.Listen|tls\.NewListener|credentials\.NewTLS|tls\.Server)\(", h_tls_endpoint, exts=GO, hint=("tls",))
R("tls-endpoint", "tls", r"\bssl\.(?:create_default_context|SSLContext)\(|\bssl_(?:keyfile|certfile)\s*=", h_tls_endpoint, exts=PY, hint=("ssl",))
R("tls-endpoint", "tls", r"SSLContext\.getDefault\(|SSLServerSocketFactory|SslContextBuilder\.forServer", h_tls_endpoint, exts=JV, hint=("ssl",))
R("tls-endpoint", "tls", r"(?i)^\s*server\.ssl\.(?:enabled\s*[=:]\s*true|key-store\s*[=:])", h_tls_endpoint, hint=("server.ssl",))
R("tls-endpoint", "tls", r"\.UseHttps\(|new\s+SslStream\(", h_tls_endpoint, exts=CS, hint=("usehttps", "sslstream"))

# Verification switched off, cleartext links
R("verify-disabled", "tls", r"rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED[\"'\]]*\s*[:=]\s*[\"']?0", h_verify_off, hint=("rejectunauthorized", "node_tls_reject"))
R("verify-disabled", "tls", r"InsecureSkipVerify\s*:\s*true", h_verify_off, exts=GO, hint=("insecureskipverify",))
R("verify-disabled", "tls", r"\bverify\s*=\s*False\b|ssl\._create_unverified_context|\bCERT_NONE\b|check_hostname\s*=\s*False", h_verify_off, exts=PY, hint=("verify", "cert_none", "check_hostname", "unverified"))
R("verify-disabled", "tls", r"\bcurl\b[^\n|;&]*\s(?:-[a-zA-Z]*k[a-zA-Z]*|--insecure)(?=\s|$)|\bwget\b[^\n]*--no-check-certificate", h_verify_off, hint=("curl", "wget"))
R("verify-disabled", "tls", r"(?i)\b(?:proxy_ssl_verify\s+off|ssl[_-]?verify(?:[_-]?peer)?\s*[:=]\s*(?:false|off|0)\b|VERIFY_NONE|TrustServerCertificate\s*=\s*true|ServerCertificateValidationCallback\s*\+?=[^;\n]*true)", h_verify_off, hint=("verify", "trustservercertificate", "validationcallback"))
R("verify-disabled", "ssh", r"StrictHostKeyChecking[ =]+no\b|InsecureIgnoreHostKey\(|AutoAddPolicy\(", h_verify_off, hint=("stricthostkeychecking", "insecureignorehostkey", "autoaddpolicy"))
R("link-cleartext", "datastore-link", r"(?i)\bsslmode\s*[=:]\s*[\"']?(disable|allow|prefer|require)\b", h_sslmode, hint=("sslmode",))
R("link-cleartext", "datastore-link", r"(?i)\buseSSL\s*=\s*(false)\b", h_sslmode, hint=("usessl",))

# SSH
R("ssh-directive", "ssh", r"(?i)^\s*(KexAlgorithms|HostKeyAlgorithms|PubkeyAcceptedAlgorithms|PubkeyAcceptedKeyTypes|HostbasedAcceptedAlgorithms|CASignatureAlgorithms|Ciphers|MACs)[\s=]+(\S+)", h_ssh_directive, hint=("kexalgorithms", "hostkeyalgorithms", "pubkeyaccepted", "hostbasedaccepted", "casignature", "ciphers", "macs"))
R("ssh-hostkey", "ssh", r"(?i)^\s*HostKey\s+(\S+)", h_hostkey, hint=("hostkey",))
R("ssh-token", "ssh", SSH_TOKEN_RE.pattern, h_ssh_token, hint=("ssh-", "sha2-", "diffie-hellman", "curve25519-sha256", "sntrup", "mlkem"))
R("ssh-keygen", "ssh", r"\bssh-keygen\b(?=[^\n|;&]*\s-(?:t|b)\s)(?![^\n|;&]*\s-(?:l|R|F|y|H)\b)", h_ssh_keygen, hint=("ssh-keygen",))

# IPsec, VPN, Wi-Fi
R("ipsec-proposal", "ipsec-vpn", r"^\s*(?:ike|esp|ah|phase2alg|proposals|esp_proposals|ike_proposals)\s*=\s*(.+)", h_ipsec, hint=("ike", "esp", "proposals", "phase2alg", "ah"))
R("ipsec-dh-group", "ipsec-vpn", r"(?i)(?<![A-Za-z])dh[_-]?group(?:[_-]?numbers?)?s?\b[\"']?\s*[:=]?\s*\[?([0-9,\s\"']+)\]?", h_ike_numbers, hint=("dh_group", "dh-group", "dhgroup"))
R("ipsec-algorithms", "ipsec-vpn", r"(?i)(?<![A-Za-z])phase[12]_(?:encryption|integrity)_algorithms\s*=\s*\[([^\]]+)\]", h_ike_algs, hint=("phase1_", "phase2_"))
R("vpn-openvpn", "ipsec-vpn", r"^\s*(?:cipher|data-ciphers(?:-fallback)?)\s+(\S+)", h_sym, names=("*.ovpn", "*openvpn*"), hint=("cipher",))
R("vpn-openvpn", "ipsec-vpn", r"^\s*auth\s+(\S+)", h_hmac, names=("*.ovpn", "*openvpn*"), hint=("auth",))
R("vpn-openvpn", "ipsec-vpn", r"^\s*(?:ecdh-curve|tls-groups)\s+(\S+)", h_groups, names=("*.ovpn", "*openvpn*"), hint=("ecdh-curve", "tls-groups"))
R("vpn-openvpn", "ipsec-vpn", r"^\s*dh\s+(\S+)", h_dhparam, names=("*.ovpn", "*openvpn*"), hint=("dh ",))
R("wifi-key-mgmt", "wifi", r"^\s*(wpa_key_mgmt|key_mgmt)\s*=\s*(.+)", h_wifi, hint=("key_mgmt",))
R("wifi-weak", "wifi", r"^\s*(?:pairwise|rsn_pairwise|wpa_pairwise|group)\s*=\s*[^#\n]*\b(TKIP|WEP40|WEP104)\b", h_wifi_weak, hint=("tkip", "wep"))

# Certificates, PKI tooling, signing
R("pki-key-algorithm", "pki-cert", r"^\s*(?:algorithm|keyAlgorithm|key_algorithm)\s*:\s*[\"']?(RSA|ECDSA|EC|Ed25519)[\"']?\s*$", h_yaml_keyalg, exts={".yaml", ".yml"}, hint=("algorithm",), flags=I)
R("pki-key-algorithm", "pki-cert", r"[\"']algo[\"']\s*:\s*[\"'](rsa|ecdsa)[\"'](?:\s*,\s*[\"']size[\"']\s*:\s*(\d+))?", h_json_keyalg, hint=("algo",))
R("pki-openssl-keygen", "pki-cert", r"\bopenssl\s+genrsa\b(?:[^\n|;&]*?\s(\d{3,5})\b)?", lambda m, c: [rsa(m.group(1) or 2048, CERT, "medium" if m.group(1) else "low")], hint=("genrsa",))
R("pki-openssl-keygen", "pki-cert", r"-newkey\s+([\w:.-]+)", h_openssl_newkey, hint=("-newkey",))
R("pki-openssl-keygen", "pki-cert", r"\bopenssl\s+ecparam\b[^\n|;&]*?-name\s+([\w-]+)", lambda m, c: [f for f in [curve(m.group(1), CERT)] if f], hint=("ecparam",))
R("pki-openssl-keygen", "pki-cert", r"\bopenssl\s+genpkey\b[^\n|;&]*?-algorithm\s+([\w-]+)", h_openssl_genpkey, hint=("genpkey",))
R("pki-openssl-digest", "pki-cert", r"\bopenssl\s+(?:dgst|req|x509|ca|cms|smime)\b[^\n|;&]*?\s-(md5|sha1|sha256|sha384|sha512)\b", h_openssl_digest_flag, hint=("openssl",))
R("pki-openssl-config", "pki-cert", r"^\s*default_bits\s*=\s*(\d+)", lambda m, c: [rsa(m.group(1), CERT)], hint=("default_bits",))
R("pki-openssl-config", "pki-cert", r"^\s*default_md\s*=\s*(\w+)", h_openssl_digest_flag, hint=("default_md",))
R("pki-keytool", "pki-cert", r"\bkeytool\b[^\n|;&]*?-keyalg\s+([\w-]+)", h_keytool, hint=("keytool",))
R("pki-certbot", "pki-cert", r"\bcertbot\b[^\n|;&]*--(?:key-type|rsa-key-size)", h_certbot, hint=("certbot",))
R("code-signing", "code-signing", "|".join("(?:%s)" % p for p, _, _ in SIGN_TOOLS), h_sign_tool,
  hint=("cosign", "gpg", "codesign", "signtool", "osslsigncode", "jarsigner", "apksigner", "minisign", "signify", "notation", "sbsign", "pesign", "debsign", "dpkg-sig", "rpm", "-sign"))

# Tokens and identity
R("jose-alg", "token-signing", r"[\"'](RS256|RS384|RS512|PS256|PS384|PS512|ES256K|ES256|ES384|ES512|EdDSA|HS256|HS384|HS512)[\"']", h_jose, hint=("256", "384", "512", "eddsa"))
R("jose-alg-none", "token-signing", r"(?i)\balg(?:orithm)?s?[\"']?\s*[:=]\s*\[?\s*[\"']none[\"']", h_jose_none, hint=("none",))
R("jose-alg", "token-signing", r"\bSigningMethod(RS|ES|PS|HS)(256|384|512)\b", h_go_jwt, exts=GO, hint=("signingmethod",))
R("jose-alg", "token-signing", r"\bSigningMethod(EdDSA)()\b", h_go_jwt, exts=GO, hint=("signingmethodeddsa",))
R("jose-alg", "token-signing", r"\bAlgorithm::(RS|ES|PS|HS)(256|384|512)\b", h_go_jwt, exts=RS, hint=("algorithm::",))
R("jose-alg", "token-signing", r"\bSecurityAlgorithms\.(?:Rsa(?:SsaPss)?Sha(256|384|512))\b", lambda m, c: [rsa(None, SIG)], exts=CS, hint=("securityalgorithms",))
R("jose-alg", "token-signing", r"\bSecurityAlgorithms\.EcdsaSha(256|384|512)\b", lambda m, c: [jose("ES" + m.group(1))], exts=CS, hint=("securityalgorithms",))

# Post-quantum names anywhere
R("pq-algorithm", "app-crypto", r"(?i)(?<![A-Za-z0-9])(ml[-_]?kem[-_]?(?:512|768|1024)|ml[-_]?dsa[-_]?(?:44|65|87)|slh[-_]?dsa[-_a-z0-9]*|kyber[-_]?(?:512|768|1024)|dilithium[-_]?[235]|sphincs\+[-_a-z0-9]*|xmss[-_a-z0-9]*|hss[-_/]lms|lms[-_]sha256[-_a-z0-9]*|falcon[-_]?(?:512|1024)|fn[-_]dsa[-_a-z0-9]*|liboqs|frodokem[-_a-z0-9]*|classic[-_]mceliece[-_a-z0-9]*)", h_pq_token,
  hint=("kem", "dsa", "kyber", "dilithium", "sphincs", "xmss", "lms", "falcon", "oqs", "mceliece"))

# Application crypto APIs
R("node-keypair", "app-crypto", r"generateKeyPair(?:Sync)?\(\s*[\"']([\w-]+)[\"']", h_node_keypair, exts=JS, hint=("generatekeypair",))
R("node-keypair", "app-crypto", r"\bmodulusLength\s*:\s*(\d{3,5})", h_rsa_bits, exts=JS, hint=("moduluslength",))
R("node-keypair", "app-crypto", r"\bnamedCurve\s*:\s*[\"']([^\"']+)[\"']", h_named_curve, exts=JS, hint=("namedcurve",))
R("node-ecdh", "app-crypto", r"createECDH\(\s*[\"']([^\"']+)[\"']", h_curve_ke, exts=JS, hint=("createecdh",))
R("node-dh", "app-crypto", r"createDiffieHellman\(\s*(\d{3,5})", h_dh_bits, exts=JS, hint=("creatediffiehellman",))
R("node-dh", "app-crypto", r"(?:getDiffieHellman|createDiffieHellmanGroup)\(\s*[\"'](modp\d+)[\"']", h_group_token, exts=JS, hint=("diffiehellman",))
R("node-sign", "app-crypto", r"create(?:Sign|Verify)\(\s*[\"']([^\"']+)[\"']", h_node_sign, exts=JS, hint=("createsign", "createverify"))
R("node-rsa-transport", "app-crypto", r"\b(?:publicEncrypt|privateDecrypt)\(", lambda m, c: [rsa(None, KE)], exts=JS, hint=("publicencrypt", "privatedecrypt"))
R("hash", "app-crypto", r"createHash\(\s*[\"']([^\"']+)[\"']", h_hash, exts=JS, hint=("createhash",))
R("hmac", "app-crypto", r"createHmac\(\s*[\"']([^\"']+)[\"']", h_hmac, exts=JS, hint=("createhmac",))
R("symmetric", "app-crypto", r"create(?:Cipher|Decipher)(?:iv)?\(\s*[\"']([^\"']+)[\"']", h_sym, exts=JS, hint=("createcipher", "createdecipher"))

R("py-rsa", "app-crypto", r"\brsa\.generate_private_key\(", h_rsa_unknown, exts=PY, hint=("generate_private_key",))
R("py-rsa", "app-crypto", r"\bRSA\.generate\(\s*(\d{3,5})", h_rsa_bits, exts=PY, hint=("rsa.generate",))
R("py-dsa", "app-crypto", r"\bdsa\.generate_private_key\(|\bDSA\.generate\(", h_fixed(SIG, "DSA", "", REPLACE, "The advisory names DSA among algorithms not approved in CNSA 1.0 or 2.0.", True), exts=PY, hint=("dsa",))
R("py-ec", "app-crypto", r"\bec\.(SECP\d+[RK]1|SECT\d+[RK]1|BrainpoolP\d+R1)\b", h_named_curve, exts=PY, hint=("ec.sec", "ec.brainpool"))
R("py-ec", "app-crypto", r"\bECC\.generate\(\s*curve\s*=\s*[\"']([^\"']+)", h_named_curve, exts=PY, hint=("ecc.generate",))
R("py-ec", "app-crypto", r"\b(Ed25519|Ed448|X25519|X448)(?:Private|Public)Key\b", h_named_curve, exts=PY, hint=("25519", "448"))
R("py-dh", "app-crypto", r"\bdh\.generate_parameters\([^)\n]*key_size\s*=\s*(\d+)", h_dh_bits, exts=PY, hint=("generate_parameters",))
R("py-paramiko", "ssh", r"\bparamiko\.(RSAKey|DSSKey|ECDSAKey|Ed25519Key)\b", lambda m, c: [{"RSAKey": lambda: rsa(None, SIG), "DSSKey": lambda: mk(SIG, "DSA", "1024-bit", FIX, "DSA SSH key.", True), "ECDSAKey": lambda: mk(SIG, "ECDSA", "curve not visible", UNKNOWN, "Quantum-vulnerable.", True, "low"), "Ed25519Key": lambda: curve("Ed25519", SIG)}[m.group(1)]()], exts=PY, hint=("paramiko",))
R("hash", "app-crypto", r"\bhashlib\.(md5|sha1|sha224|sha256|sha384|sha512|sha3_256|sha3_384|sha3_512|blake2b|blake2s)\b", h_hash, exts=PY, hint=("hashlib",))
R("hash", "app-crypto", r"\bhashes\.(MD5|SHA1|SHA224|SHA256|SHA384|SHA512|SHA3_256|SHA3_384|SHA3_512)\(", h_hash, exts=PY, hint=("hashes.",))
R("symmetric", "app-crypto", r"\balgorithms\.(TripleDES|ARC4|Blowfish|CAST5|IDEA|ChaCha20|AES128|AES256)\b", h_sym, exts=PY, hint=("algorithms.",))

R("go-rsa", "app-crypto", r"\brsa\.GenerateKey\([^,\n]+,\s*(\d{3,5})", h_rsa_bits, exts=GO, hint=("rsa.generatekey",))
R("go-ec", "app-crypto", r"\belliptic\.(P224|P256|P384|P521)\(\)", h_go_elliptic, exts=GO, hint=("elliptic.",))
R("go-ec", "app-crypto", r"\becdh\.(P256|P384|P521|X25519)\(\)", h_curve_ke, exts=GO, hint=("ecdh.",))
R("go-ed25519", "app-crypto", r"\b(ed25519)\.(?:GenerateKey|Sign|NewKeyFromSeed|Verify)\b", h_curve_sig, exts=GO, hint=("ed25519.",))
R("go-x25519", "app-crypto", r"\b(curve25519)\.(?:X25519|ScalarMult|ScalarBaseMult)\b", h_curve_ke, exts=GO, hint=("curve25519.",))
R("go-dsa", "app-crypto", r"\bdsa\.Generate(?:Parameters|Key)\(", h_fixed(SIG, "DSA", "", REPLACE, "The advisory names DSA.", True), exts=GO, hint=("dsa.generate",))
R("go-mlkem", "app-crypto", r"\bmlkem\.(?:GenerateKey|NewDecapsulationKey|NewEncapsulationKey)(768|1024)\b", lambda m, c: [group("mlkem" + m.group(1))], exts=GO, hint=("mlkem.",))
R("go-x509-sigalg", "pki-cert", r"\bx509\.(MD5WithRSA|SHA1WithRSA|DSAWithSHA1|DSAWithSHA256|ECDSAWithSHA1|SHA256WithRSA(?:PSS)?|SHA384WithRSA(?:PSS)?|SHA512WithRSA(?:PSS)?|ECDSAWithSHA256|ECDSAWithSHA384|ECDSAWithSHA512|PureEd25519)\b", h_java_sig, exts=GO, hint=("x509.",))
R("hash", "app-crypto", r"\b(md5|sha1)\.(?:New|Sum)\b", h_hash, exts=GO, hint=("md5.", "sha1."))

R("java-keypairgen", "app-crypto", r"KeyPairGenerator\.getInstance\(\s*\"([\w-]+)\"", h_java_kpg, exts=JV, hint=("keypairgenerator",))
R("java-signature", "app-crypto", r"Signature\.getInstance\(\s*\"([\w/-]+)\"", h_java_sig, exts=JV, hint=("signature.getinstance",))
R("java-keyagreement", "app-crypto", r"KeyAgreement\.getInstance\(\s*\"([\w-]+)\"", h_java_ka, exts=JV, hint=("keyagreement",))
R("java-kem", "app-crypto", r"\bKEM\.getInstance\(\s*\"([\w-]+)\"", h_java_kem, exts=JV, hint=("kem.getinstance",))
R("java-cipher", "app-crypto", r"Cipher\.getInstance\(\s*\"([\w/-]+)\"", h_java_cipher, exts=JV, hint=("cipher.getinstance",))
R("java-ecspec", "app-crypto", r"ECGenParameterSpec\(\s*\"([^\"]+)\"", h_named_curve, exts=JV, hint=("ecgenparameterspec",))
R("hash", "app-crypto", r"MessageDigest\.getInstance\(\s*\"([\w-]+)\"", h_hash, exts=JV, hint=("messagedigest",))
R("hmac", "app-crypto", r"Mac\.getInstance\(\s*\"Hmac(\w+)\"", h_hmac, exts=JV, hint=("mac.getinstance",))

R("dotnet-rsa", "app-crypto", r"\bRSA\.Create\(\s*(\d{3,5})?|new\s+RSACryptoServiceProvider\(\s*(\d{3,5})?", lambda m, c: [rsa(m.group(1) or m.group(2), ASYM)], exts=CS, hint=("rsa.create", "rsacryptoserviceprovider"))
R("dotnet-ec", "app-crypto", r"ECCurve\.NamedCurves\.(nistP256|nistP384|nistP521|brainpool\w+)", h_named_curve, exts=CS, hint=("namedcurves",))
R("dotnet-dsa", "app-crypto", r"\bDSA\.Create\(|new\s+DSACryptoServiceProvider\(", h_fixed(SIG, "DSA", "", REPLACE, "The advisory names DSA.", True), exts=CS, hint=("dsa",))
R("dotnet-pq", "app-crypto", r"\b(MLKem|MLDsa|SlhDsa)(?:Algorithm)?\.(?:MLKem|MLDsa|SlhDsa)?(\w*)", lambda m, c: [f for f in [pq_kem("mlkem" + re.sub(r"\D", "", m.group(2))) if m.group(1) == "MLKem" else pq_sig(("mldsa" if m.group(1) == "MLDsa" else "slhdsa") + re.sub(r"\D", "", m.group(2)))] if f], exts=CS, hint=("mlkem", "mldsa", "slhdsa"))
R("hash", "app-crypto", r"\b(MD5|SHA1|SHA256|SHA384|SHA512)\.(?:Create|HashData)\(", h_hash, exts=CS, hint=(".create(", ".hashdata("))

R("rust-rsa", "app-crypto", r"\bRsa::generate\(\s*(\d{3,5})|RsaPrivateKey::new\([^,\n]+,\s*(\d{3,5})", lambda m, c: [rsa(m.group(1) or m.group(2), ASYM)], exts=RS, hint=("rsa",))
R("rust-ring", "app-crypto", r"\b(ED25519|ECDSA_P256_SHA256_\w+|ECDSA_P384_SHA384_\w+|RSA_PKCS1_\d+_\d+_SHA\d+|RSA_PSS_\w+|ECDH_P256|ECDH_P384)\b", h_ring, exts=RS, hint=("ed25519", "ecdsa_", "rsa_", "ecdh_"))
R("rust-crate", "app-crypto", r"\b(x25519_dalek|ed25519_dalek|p256|p384|p521|k256)::", h_rust_crate, exts=RS, hint=("::",))

R("ruby-rsa", "app-crypto", r"OpenSSL::PKey::RSA\.(?:new|generate)\(\s*(\d{3,5})", h_rsa_bits, exts=RB, hint=("pkey::rsa",))
R("ruby-ec", "app-crypto", r"OpenSSL::PKey::EC\.(?:new|generate)\(\s*[\"']([^\"']+)", h_named_curve, exts=RB, hint=("pkey::ec",))
R("hash", "app-crypto", r"(?:OpenSSL::)?Digest::(MD5|SHA1|SHA256|SHA384|SHA512)\b", h_hash, exts=RB, hint=("digest::",))
R("php-rsa", "app-crypto", r"[\"']private_key_bits[\"']\s*=>\s*(\d{3,5})", h_php_bits, exts=PHP, hint=("private_key_bits",))
R("php-ec", "app-crypto", r"[\"']curve_name[\"']\s*=>\s*[\"']([^\"']+)", h_named_curve, exts=PHP, hint=("curve_name",))
R("hash", "app-crypto", r"\b(md5|sha1)\(", h_hash, exts=PHP, hint=("md5(", "sha1("))

R("c-rsa", "app-crypto", r"EVP_PKEY_CTX_set_rsa_keygen_bits\(\s*\w+\s*,\s*(\d{3,5})|RSA_generate_key(?:_ex)?\([^,\n]+,\s*(\d{3,5})", lambda m, c: [rsa(m.group(1) or m.group(2), ASYM)], exts=CC, hint=("rsa_",))
R("c-curve", "app-crypto", r"\bNID_(X9_62_prime256v1|secp384r1|secp521r1|secp256k1|secp224r1|X25519|ED25519|X448|ED448)\b", h_nid, exts=CC, hint=("nid_",))
R("hash", "app-crypto", r"\bEVP_(md5|sha1|sha256|sha384|sha512)\(\)", h_hash, exts=CC, hint=("evp_",))

# Curve names quoted anywhere in code or config (lowest precedence)
R("curve-name", "app-crypto", r"[\"'](prime256v1|secp256r1|secp384r1|secp521r1|secp256k1|secp224r1|prime192v1|P-256|P-384|P-521|X25519|x25519|X448|Ed25519|ed25519|Ed448|brainpoolP\d+r1)[\"']", h_curve_token, hint=("256", "384", "521", "25519", "448", "brainpool", "224", "192"))


# ---------------------------------------------------------------- practice areas
# Custody, implementation, and agility: findings about how cryptography is held and wired
# into the system, not about which algorithm it is. They carry a "practice" field. A key in
# the wrong place is weak today (fix-now); the rest have status "practice".

def practice(f, kind, evidence=None):
    f["practice"] = kind
    if evidence is not None:
        f["evidence"] = evidence
    return f


STRLIT = re.compile(r"([\"'\x60])((?:\\.|(?!\1)[^\n\\])*)\1")


def no_literals(line):
    """Evidence for a hardcoded-key hit: the line with its string literals blanked.

    Every literal is matched in order, short ones included, so the quotes pair up correctly;
    only the ones long enough to be a key are replaced."""
    blank = lambda m: m.group(0) if len(m.group(2)) < 4 else m.group(1) + "[redacted]" + m.group(1)
    return redact(STRLIT.sub(blank, line.strip()))


CUSTODY_NOTE = ("A key written into source is known to everyone who can read the repository and cannot be rotated "
                "without a release. Load it from a secret manager, KMS, or HSM, then rotate it: the committed value "
                "stays compromised. The value was not copied into this inventory.")
PLACEHOLDER = re.compile(r"(?i)^(?:x+|\*+|\.+|<.*>|\$\{.*\}|\{\{.*\}\}|%\(.*\)s|your[-_ ].*|todo.*|example.*|placeholder.*)$")
NOT_A_SECRET = re.compile(r"(?i)^(?:arn:|[a-z]+://|/|\./|\.\./|~/)|\.(?:pem|key|json|ya?ml)$|^[A-Z][A-Z0-9_]{3,}$")


def h_hardcoded_key(m, ctx):
    val = next((g for g in m.groups() if g), "")
    if PLACEHOLDER.match(val) or NOT_A_SECRET.search(val):
        return []
    ctx["secrets"].append(val)
    return [practice(mk(AUTH, "symmetric key or signing secret", "hardcoded in source", FIX, CUSTODY_NOTE, False,
                        "medium", "key-material"), "custody", no_literals(ctx["line"]))]


def h_b64_key(m, ctx):
    blob = m.group(1)[:80]
    try:
        head = base64.b64decode(blob + "=" * (-len(blob) % 4)).decode("ascii", "replace")
    except ValueError:
        return []
    if "PRIVATE KEY" not in head:
        return []
    ctx["secrets"].append(m.group(1)[60:100])
    return [practice(mk(ASYM, "private key", "base64 in a committed manifest", FIX,
                        "A private key is embedded, base64-encoded, in a committed file. Base64 is an encoding, not "
                        "protection. Rotate the key and deliver it through a secret manager, an external secret, or a "
                        "sealed secret. Read from the decoded header only.", None, "high", "key-material"),
                     "custody", re.sub(r":.*", ": [redacted]", ctx["line"].strip())[:200])]


IMPL_NOTE = ("A wrapper around a maintained library is fine. An implementation of the cipher, hash, or public-key math "
             "is not: it has had no review or side-channel hardening, and it has no upgrade path to post-quantum "
             "algorithms. Read it; if it is the math, replace it with the library call.")
CONST_TABLES = [
    (r"0x63\s*,\s*0x7c\s*,\s*0x77\s*,\s*0x7b", SYMF, "AES"),
    (r"0x6a09e667f3bcc908", HASH, "SHA-512"),
    (r"0x428a2f98", HASH, "SHA-256"),
    (r"0xd76aa478", HASH, "MD5"),
    (r"0x5a827999", HASH, "SHA-1"),
    (r"0x243f6a88", SYMF, "Blowfish"),
    (r"expand 32-byte k", SYMF, "ChaCha or Salsa20"),
]


def h_const_table(m, ctx):
    low = ctx["line"].lower()
    for pat, fn, name in CONST_TABLES:
        if re.search(pat, low):
            return [practice(mk(fn, name + " implemented in this file", "constant table", PRACTICE, IMPL_NOTE, False,
                                "medium"), "implementation")]
    return []


ROLLED = (r"(\w*(?:xor_?(?:encrypt|decrypt|cipher|crypt|obfuscat)|(?:my|custom|simple|basic|home_?made|homebrew|own)_?"
          r"(?:encrypt|decrypt|cipher|hash|crypt|kdf)|rc4|caesar|vigenere|rot13|textbook_?rsa|raw_?rsa|mod_?exp|mod_?pow"
          r"|mod_?inv(?:erse)?|feistel|sbox|key_?schedule)\w*)")
ROLLED_HINT = ("xor", "encrypt", "decrypt", "cipher", "crypt", "hash", "kdf", "rc4", "caesar", "vigenere", "rot13", "rsa",
               "mod", "feistel", "sbox", "schedule")


def h_rolled_name(m, ctx):
    return [practice(mk(SYMF, "custom cipher or primitive", m.group(1)[:60], PRACTICE, IMPL_NOTE, False, "low"),
                     "implementation")]


def h_modexp(m, ctx):
    if not re.search(r"rsa|diffie|\bdh\b|encrypt|decrypt|signature|private|cipher", ctx["lowtext"]):
        return []
    return [practice(mk(ASYM, "modular exponentiation in application code", "possible textbook RSA or DH", PRACTICE,
                        "Raw modular exponentiation beside encryption or signing code usually means RSA or "
                        "Diffie-Hellman without padding or parameter checks. " + IMPL_NOTE, True, "low"),
                     "implementation")]


# Sizes in bytes, in the usual encodings (FIPS 203, 204, 205; DER for classical public keys).
SIZES = {
    "signature": [(72, "ECDSA P-256"), (104, "ECDSA P-384"), (256, "RSA-2048"), (384, "RSA-3072"), (512, "RSA-4096"),
                  (2420, "ML-DSA-44"), (3309, "ML-DSA-65"), (4627, "ML-DSA-87"), (7856, "SLH-DSA-128s")],
    "public key": [(32, "X25519 or Ed25519"), (65, "P-256 (raw point)"), (97, "P-384 (raw point)"), (294, "RSA-2048"), (422, "RSA-3072"),
                   (550, "RSA-4096"), (1184, "ML-KEM-768"), (1568, "ML-KEM-1024"), (1952, "ML-DSA-65"),
                   (2592, "ML-DSA-87")],
    "KEM ciphertext or wrapped key": [(256, "RSA-2048"), (384, "RSA-3072"), (512, "RSA-4096"), (1088, "ML-KEM-768"),
                                      (1568, "ML-KEM-1024")],
}
SIZE_TARGET = {"signature": ("ML-DSA-87", 4627), "public key": ("ML-DSA-87", 2592),
               "KEM ciphertext or wrapped key": ("ML-KEM-1024", 1568)}
SIZE_EXTRA = {
    "signature": " SLH-DSA signatures run from 7,856 to 49,856 bytes.",
    "public key": "",
    "KEM ciphertext or wrapped key": " HQC and FrodoKEM, the usual fallbacks named for ML-KEM, are larger again: "
                                     "ciphertexts of roughly 4.4 KB to 21.7 KB.",
}
FIELD_KINDS = [
    ("fingerprint", HASH, r"(?:^|_)(?:fingerprint|thumbprint|key_hash|pin_sha256|spki_hash)(?:$|_)"),
    ("signature", SIG, r"(?:^|_)(?:signature|signatures|sig|sigs)(?:$|_)"),
    ("public key", ASYM, r"(?:^|_)(?:public_key|pub_key|pubkey|publickey|verify_key|verifying_key|spki)(?:$|_)"),
    ("KEM ciphertext or wrapped key", KE, r"(?:^|_)(?:ciphertext|wrapped_key|wrapped_dek|encrypted_key|encrypted_dek|enc_key"
                                          r"|kem_ct|kem_ciphertext|key_share|encapsulated_key|encapsulation)(?:$|_)"),
    ("certificate", CERT, r"(?:^|_)(?:certificate|cert|csr|x509|cert_chain)(?:$|_)"),
    ("signed token", SIG, r"(?:^|_)(?:jwt|jws|id_token|access_token)(?:$|_)"),
]
NOT_A_VALUE = re.compile(r"_(?:id|at|on|by|count|name|type|alg|algorithm|algo|url|uri|path|file|status|version|expires?"
                         r"|expiry|ttl|format|encoding|kind)$")
WIDEN = " Widen or unbound it before anything that writes here changes algorithm, and check every reader."


def snake(ident):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", ident)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def field_kind(ident):
    s = re.sub(r"_(?:max_)?(?:len|length|size|bytes)$", "", snake(ident))
    if NOT_A_VALUE.search(s):
        return None, None
    for kind, fn, pat in FIELD_KINDS:
        if re.search(pat, s):
            return kind, fn
    return None, None


def fixed_field(ident, n, text, shape, surface):
    """A field, column, buffer, or length check that fixes the size of a cryptographic value.

    text: the size counts characters (base64 or hex), not bytes."""
    ident = ident.split(".")[-1]
    kind, fn = field_kind(ident)
    n = to_int(n)
    if not kind or not n or n < 8:
        return []
    unit = "characters" if text else "bytes"
    raw = n * 3 // 4 if text else n
    held = "%s %s" % (format(n, ","), unit) + (" (about %s bytes of base64)" % format(raw, ",") if text else "")
    if kind == "fingerprint":
        if n >= (96 if text else 48):
            return []
        note = ("Fixed at %s, the size of one digest: 40 hex characters is SHA-1, 64 is SHA-256, 96 is SHA-384 (20, 32, "
                "48 bytes raw). Post-quantum algorithms do not change digest sizes, but a move to SHA-384, the CNSA "
                "hash, does not fit a SHA-256-sized field." % held)
    elif raw >= 16384:
        return []
    elif kind == "certificate":
        note = ("Fixed at %s. A certificate with an ML-DSA-65 key and signature is about 5.5 KB in DER (1,952 bytes of "
                "key plus 3,309 of signature, before names and extensions), against roughly 1 KB today; PEM adds a "
                "third and a chain multiplies it." % held) + WIDEN
    elif kind == "signed token":
        note = ("Fixed at %s. A JWT signed with ML-DSA-65 carries a 3,309-byte signature, about 4,400 base64url "
                "characters before the header and claims (ML-DSA-87: 4,627 bytes, about 6,200 characters)." % held) + WIDEN
    else:
        fits = [name for size, name in SIZES[kind] if size <= raw]
        tname, tsize = SIZE_TARGET[kind]
        note = "Fixed at %s. Largest common %s that fits: %s." % (held, kind, fits[-1] if fits else "none")
        if raw < tsize:
            note += " %s, the CNSA 2.0 choice, needs %s bytes%s." % (
                tname, format(tsize, ","), ", and about a third more as base64" if text else "")
        note += SIZE_EXTRA[kind] + WIDEN
    return [practice(mk(fn, "fixed-size %s field" % kind, "%s, %s" % (ident, shape), PRACTICE, note, None, "medium",
                        surface), "agility")]


def h_annotated_len(m, ctx):
    n = next((g for g in m.groups() if g), None)
    for j in range(ctx["i"], min(ctx["i"] + 4, len(ctx["lines"]))):
        seg = ctx["lines"][j]
        for ident in re.findall(r"[A-Za-z_]\w*", seg):
            if field_kind(ident)[0]:
                text = not re.search(r"(?i)\bbyte|buffer|binary|blob", seg)
                return fixed_field(ident, n, text, "length %s" % n, "storage-schema")
    return []


PIN_NOTE = ("A pin fixes the peer's key or issuing CA inside a shipped client. The server cannot move to a new key type, a "
            "new CA, or a post-quantum chain until every client carrying this pin has been updated, and mobile and device "
            "clients update slowly. Ship the next pin before the server changes, and keep a backup pin you can issue under.")
HOOK_NOTE = ("Custom verification code decides which certificates are trusted. Check that it does not assume a key type, "
             "a signature algorithm, or a fixed fingerprint, and that it does not skip chain validation.")
PINS = [
    (r"<pin-set|<pin\s+digest=", "Android network security config pin-set", "high"),
    (r"CertificatePinner|certificatePinner", "OkHttp CertificatePinner", "medium"),
    (r"Public-Key-Pins|pin-sha256\s*=", "HTTP Public-Key-Pins header", "medium"),
    (r"TSKPublicKeyHashes|kTSKPinnedDomains|NSPinnedDomains|NSPinnedCAIdentities|NSPinnedLeafIdentities|TrustKit",
     "iOS pinned identities", "medium"),
    (r"--pinnedpubkey|CURLOPT_PINNEDPUBLICKEY", "curl pinned public key", "high"),
    (r"assert_fingerprint|ssl_fingerprint|fingerprint256\s*[!=]==?|SSLPinningMode|pinnedCertificates|pinned_certs?\b"
     r"|ssl_pinning|certificate_pinning", "certificate fingerprint pin", "medium"),
    (r"sha256/[A-Za-z0-9+/]{43}=", "SPKI hash pin", "medium"),
    (r"checkServerIdentity\s*[:(=]|VerifyPeerCertificate\s*:|ServerCertificateCustomValidationCallback"
     r"|RemoteCertificateValidationCallback", "custom certificate verification hook", "low"),
]
PIN_RE = "|".join(p for p, _, _ in PINS)


def h_pin(m, ctx):
    for pat, label, conf in PINS:
        if re.search(pat, m.group(0)):
            hook = label.startswith("custom")
            return [practice(mk(CERT, "certificate verification hook" if hook else "certificate or public-key pin", label,
                                PRACTICE, HOOK_NOTE if hook else PIN_NOTE, None, conf, "trust-pinning"), "agility")]
    return []


BOOT_NOTE = (" Boot and firmware verification keys are usually fixed in ROM, eFuses, or a secure element: a device that "
             "ships trusting this key type keeps it for life unless the bootloader itself can be replaced. CNSA 2.0 names "
             "LMS and XMSS for firmware and software signing.")


def boot(f, ctx):
    if not f:
        return []
    f["note"] += BOOT_NOTE
    f["surface"] = "code-signing"
    # Kconfig names are long enough to trip the blob redaction, and hold nothing secret.
    return [practice(f, "agility", ctx["line"].strip()[:200])]


def h_boot_type(m, ctx):
    t = m.group(1).upper()
    if t == "RSA":
        if "config_boot_signature_type_rsa_len" in ctx["lowtext"]:
            return []
        return boot(rsa(None, SIG), ctx)
    return boot(curve({"ECDSA_P256": "P-256", "ECDSA_P384": "P-384", "ED25519": "Ed25519"}[t], SIG), ctx)


def h_boot_alg(m, ctx):
    fam, bits = m.group(1).lower(), m.group(2)
    return boot(rsa(bits, SIG) if fam == "rsa" else curve("P-" + bits, SIG), ctx)


LIT = r"b?[\"'\x60]([^\"'\x60\n]{4,})[\"'\x60]"
R("hardcoded-key", "key-material", r"\bjwt\.(?:sign|verify|encode|decode)\(\s*[^,()\n]+,\s*" + LIT, h_hardcoded_key, exts=JS | PY, hint=("jwt.",))
R("hardcoded-key", "key-material", r"\bJWT[.:]+(?:encode|decode)\(\s*[^,()\n]+,\s*" + LIT, h_hardcoded_key, exts=RB | PHP, hint=("jwt",))
R("hardcoded-key", "key-material", r"\bcreateHmac\(\s*[\"'][\w-]+[\"']\s*,\s*" + LIT, h_hardcoded_key, exts=JS, hint=("createhmac",))
R("hardcoded-key", "key-material", r"\bhmac\.new\(\s*" + LIT, h_hardcoded_key, exts=PY, hint=("hmac.new",))
R("hardcoded-key", "key-material", r"new\s+SecretKeySpec\(\s*\"([^\"\n]{4,})\"\.getBytes|hmacShaKeyFor\(\s*\"([^\"\n]{4,})\"\.getBytes", h_hardcoded_key, exts=JV, hint=("secretkeyspec", "hmacshakeyfor"))
R("hardcoded-key", "key-material", r"\.SignedString\(\s*\[\]byte\(\"([^\"\n]{4,})\"\)|hmac\.New\([^,\n]+,\s*\[\]byte\(\"([^\"\n]{4,})\"\)", h_hardcoded_key, exts=GO, hint=("signedstring", "hmac.new"))
R("hardcoded-key", "key-material", r"new\s+SymmetricSecurityKey\(\s*Encoding\.\w+\.GetBytes\(\s*\"([^\"\n]{4,})\"", h_hardcoded_key, exts=CS, hint=("symmetricsecuritykey",))
R("hardcoded-key", "key-material", r"(?i)(?<![A-Za-z0-9])(?:\w+_)?(?:jwt|hmac|signing|encryption|aes|webhook)[_-]?(?:secret|key)(?:[_-]?(?:value|base64|hex))?\s*(?::\s*[\w.\[\]]+\s*)?:?=\s*b?[\"'\x60]([^\"'\x60\n\s]{8,})[\"'\x60]", h_hardcoded_key, exts=CODE, hint=("secret", "key"))
R("private-key-in-manifest", "key-material", r"^\s*[\"']?[\w.-]+[\"']?\s*:\s*[\"']?(LS0tLS1CRUdJTi[A-Za-z0-9+/=]{20,})", h_b64_key, hint=("ls0tls1crudjti",))

R("handrolled-constants", "app-crypto", "(?i)" + "|".join(p for p, _, _ in CONST_TABLES), h_const_table, exts=CODE,
  hint=("0x63", "0x6a09e667f3bcc908", "0x428a2f98", "0xd76aa478", "0x5a827999", "0x243f6a88", "expand 32-byte k"))
R("handrolled-name", "app-crypto", r"(?i)\b(?:def|function|func|fn|sub)\s+(?:\([^)\n]*\)\s*)?" + ROLLED + r"\s*[(<]", h_rolled_name, exts=CODE, hint=ROLLED_HINT)
R("handrolled-name", "app-crypto", r"(?i)\b(?:const|let|var|val)\s+" + ROLLED + r"\s*=\s*(?:async\s*)?(?:function\b|\()", h_rolled_name, exts=JS | JV, hint=ROLLED_HINT)
R("handrolled-name", "app-crypto", r"(?i)\b(?:public|private|protected|static|internal)\s+(?:static\s+)?[\w<>\[\],.]+\s+" + ROLLED + r"\s*\(", h_rolled_name, exts=JV | CS, hint=ROLLED_HINT)
R("handrolled-modexp", "app-crypto", r"\bpow\(\s*[\w.\[\]]+\s*,\s*[\w.\[\]]+\s*,\s*[\w.\[\]]+\s*\)", h_modexp, exts=PY, hint=("pow(",))
R("handrolled-modexp", "app-crypto", r"\.mod[Pp]ow\(", h_modexp, exts=JV | JS | CS | RS, hint=("modpow",))
R("handrolled-modexp", "app-crypto", r"\.Exp\(\s*\w+\s*,\s*\w+\s*,\s*\w+\s*\)", h_modexp, exts=GO, hint=(".exp(",))

SQLTYPE = r"((?:N?VAR)?CHAR2?|CHARACTER(?:\s+VARYING)?|(?:VAR)?BINARY|RAW)"
R("fixed-size-field", "storage-schema", r"(?i)(?:^\s*|\bADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?|\bMODIFY\s+(?:COLUMN\s+)?|\bALTER\s+COLUMN\s+)[\x60\"\[]?(\w+)[\x60\"\]]?\s+(?:SET\s+DATA\s+TYPE\s+|TYPE\s+)?" + SQLTYPE + r"\s*\(\s*(\d+)",
  lambda m, c: fixed_field(m.group(1), m.group(3), "CHAR" in m.group(2).upper(), "%s(%s)" % (re.sub(r"\s+", " ", m.group(2).upper()), m.group(3)), "storage-schema"),
  hint=("char", "binary", "raw"))
R("fixed-size-field", "storage-schema", r"(?i)^\s*[\x60\"\[]?(\w+)[\x60\"\]]?\s+TINY(BLOB|TEXT)\b",
  lambda m, c: fixed_field(m.group(1), 255, m.group(2).upper() == "TEXT", "TINY" + m.group(2).upper(), "storage-schema"), hint=("tinyblob", "tinytext"))
R("fixed-size-field", "storage-schema", r"\b(\w+)\s*=\s*models\.(CharField|BinaryField)\([^)\n]*max_length\s*=\s*(\d+)",
  lambda m, c: fixed_field(m.group(1), m.group(3), m.group(2) == "CharField", "%s(max_length=%s)" % (m.group(2), m.group(3)), "storage-schema"), exts=PY, hint=("max_length",))
R("fixed-size-field", "storage-schema", r"\b(\w+)\s*(?::\s*Mapped\[[^\]\n]+\]\s*)?=\s*(?:\w+\.)?(?:Column|mapped_column)\(\s*(?:[\"']\w+[\"']\s*,\s*)?(?:\w+\.)?(String|Unicode|CHAR|VARCHAR|LargeBinary|BINARY|VARBINARY)\(\s*(?:length\s*=\s*)?(\d+)",
  lambda m, c: fixed_field(m.group(1), m.group(3), "BINARY" not in m.group(2).upper(), "%s(%s)" % (m.group(2), m.group(3)), "storage-schema"), exts=PY, hint=("column(",))
R("fixed-size-field", "storage-schema", r"\bt\.(string|binary)\s+:(\w+)[^\n]*\blimit:\s*(\d+)|add_column\s+:\w+,\s*:(\w+),\s*:(string|binary)[^\n]*\blimit:\s*(\d+)",
  lambda m, c: fixed_field(m.group(2) or m.group(4), m.group(3) or m.group(6), (m.group(1) or m.group(5)) == "string", "%s limit %s" % (m.group(1) or m.group(5), m.group(3) or m.group(6)), "storage-schema"), exts=RB, hint=("limit:",))
R("fixed-size-field", "storage-schema", r"^\s*(\w+)\s+(String|Bytes)\??\s[^\n]*@db\.(VarChar|Char|VarBinary|Binary)\((\d+)\)",
  lambda m, c: fixed_field(m.group(1), m.group(4), "Char" in m.group(3), "%s(%s)" % (m.group(3), m.group(4)), "storage-schema"), exts={".prisma"}, hint=("@db.",))
R("fixed-size-field", "storage-schema", r"(?:\btable|\bt|\$table)(?:\.|->)(string|char|binary)\(\s*[\"'](\w+)[\"']\s*,\s*(\d+)",
  lambda m, c: fixed_field(m.group(2), m.group(3), m.group(1) != "binary", "%s(%s)" % (m.group(1), m.group(3)), "storage-schema"), exts=JS | PHP, hint=("string(", "char(", "binary("))
R("fixed-size-field", "storage-schema", r"@Column\([^)\n]*\blength\s*[=:]\s*(\d+)|\[(?:MaxLength|StringLength)\((\d+)|\.HasMaxLength\((\d+)\)", h_annotated_len, exts=JV | JS | CS, hint=("length", "maxlength"))
R("fixed-size-field", "app-crypto", r"\b(\w+)\s+\[(\d+)\]byte\b", lambda m, c: fixed_field(m.group(1), m.group(2), False, "[%s]byte" % m.group(2), "app-crypto"), exts=GO, hint=("]byte",))
R("fixed-size-field", "app-crypto", r"\b(\w+)\s*:\s*\[u8;\s*(\d+)\]", lambda m, c: fixed_field(m.group(1), m.group(2), False, "[u8; %s]" % m.group(2), "app-crypto"), exts=RS, hint=("[u8;",))
R("fixed-size-field", "app-crypto", r"\b(?:uint8_t|u8|unsigned\s+char|char|byte|BYTE)\s+(\w+)\s*\[\s*(\d+)\s*\]", lambda m, c: fixed_field(m.group(1), m.group(2), False, "buffer of %s" % m.group(2), "app-crypto"), exts=CC, hint=("[",))
R("fixed-size-field", "app-crypto", r"\b(\w+)\s*=\s*new\s+byte\[(\d+)\]", lambda m, c: fixed_field(m.group(1), m.group(2), False, "new byte[%s]" % m.group(2), "app-crypto"), exts=JV | CS, hint=("new byte[",))
R("fixed-size-field", "app-crypto", r"(?i)\b(\w*(?:sig|signature|pub(?:lic)?_?key|pubkey|ciphertext)\w*?_?(?:len|length|size|bytes))\b\s*(?::\s*[\w.]+\s*)?:?=\s*(\d+)\b(?!\s*[*<.])",
  lambda m, c: fixed_field(m.group(1), m.group(2), False, "constant %s" % m.group(2), "app-crypto"), exts=CODE, hint=("len", "size", "bytes"))
R("fixed-size-field", "app-crypto", r"(?i)#define\s+(\w*(?:sig|signature|pub(?:lic)?_?key|pubkey|ciphertext)\w*?_?(?:len|length|size|bytes))\s+(\d+)\b",
  lambda m, c: fixed_field(m.group(1), m.group(2), False, "constant %s" % m.group(2), "app-crypto"), exts=CC, hint=("#define",))
R("fixed-size-field", "app-crypto", r"\blen\(\s*([\w.]+)\s*\)\s*[!=]=\s*(\d+)\b|\b([\w.]+)\.length\s*[!=]==?\s*(\d+)\b",
  lambda m, c: fixed_field(m.group(1) or m.group(3), m.group(2) or m.group(4), False, "length check %s" % (m.group(2) or m.group(4)), "app-crypto"), exts=CODE, hint=("len(", ".length"))

R("trust-pin", "trust-pinning", PIN_RE, h_pin, hint=("pin", "fingerprint", "checkserveridentity", "verifypeercertificate", "validationcallback", "trustkit", "sha256/"))

R("boot-signature", "code-signing", r"CONFIG_BOOT_SIGNATURE_TYPE_(RSA|ECDSA_P256|ECDSA_P384|ED25519)\s*=\s*y", h_boot_type, hint=("config_boot_signature_type",))
R("boot-signature", "code-signing", r"CONFIG_BOOT_SIGNATURE_TYPE_RSA_LEN\s*=\s*(\d+)", lambda m, c: boot(rsa(m.group(1), SIG), c), hint=("config_boot_signature_type_rsa_len",))
R("boot-signature", "code-signing", r"\balgo\s*=\s*\"sha\d+,(rsa|ecdsa)(\d+)\"", h_boot_alg, hint=("algo",))
R("boot-signature", "code-signing", r"(?:--algorithm\s+|BOARD_AVB\w*_ALGORITHM\s*:?=\s*)SHA\d+_(RSA)(\d+)", h_boot_alg, hint=("avb", "--algorithm"))
R("boot-signature", "code-signing", r"\bimgtool(?:\.py)?\s+sign\b",
  lambda m, c: boot(mk(SIG, "MCUboot imgtool", "algorithm set by the key", UNKNOWN, "The image signature type comes from the key passed with --key.", True, "low"), c), hint=("imgtool",))

KMS_NOTE = (" Held in a managed key service: the private key never leaves it, so the algorithm changes by creating a new "
            "key and re-pointing signers and verifiers, and only if the service offers the new key type.")


def h_kms_spec(m, ctx):
    v = m.group(1).upper()
    mm = re.fullmatch(r"RSA_(?:\w+_)?(\d{4})(?:_SHA\d+)?", v)
    if mm:
        f = rsa(mm.group(1), ASYM)
    elif re.fullmatch(r"(?:ECC_NIST_P|EC_SIGN_P)(\d{3})(?:_SHA\d+)?", v):
        f = curve("P-" + re.search(r"P(\d{3})", v).group(1), SIG)
    elif "ML_DSA" in v:
        f = pq_sig("ML-DSA-" + re.search(r"ML_DSA_(\d+)", v).group(1)) if re.search(r"ML_DSA_(\d+)", v) else None
    else:
        f = None
    if not f:
        return []
    f["note"] += KMS_NOTE
    f["surface"] = "key-material"
    return [f]


R("kms-key-spec", "key-material", r"(?i)\b(?:customer_master_key_spec|key_spec|KeySpec|algorithm)\b[\"']?\s*[:=]\s*[\"']((?:RSA|ECC_NIST_P|EC_SIGN_P|PQ_SIGN_ML_DSA|ML_DSA)_?\w*)[\"']", h_kms_spec, hint=("key_spec", "keyspec", "_sign_"))

# Where keys are held. Positive evidence for the report, not findings.
CUSTODY_KINDS = {
    "aws_kms": "AWS KMS", "gcp_kms": "Google Cloud KMS", "azure_kv": "Azure Key Vault", "vault": "HashiCorp Vault",
    "hsm": "HSM or PKCS#11", "tpm": "TPM or secure element", "secret_manager": "secret manager",
    "k8s_secret": "Kubernetes Secret reference",
}
CUSTODY_RE = re.compile(
    r"(?P<aws_kms>aws_kms_|arn:aws:kms|awskms://|\bkms:(?:Sign|Decrypt|Encrypt|GenerateDataKey)|KMSClient|client\([\"']kms[\"']|alias/aws/)"
    r"|(?P<gcp_kms>google_kms_|gcpkms://|cloudkms\.googleapis|KeyManagementServiceClient|cloud\.google\.com/go/kms)"
    r"|(?P<azure_kv>azurerm_key_vault|azurekms://|vault\.azure\.net|azure[-/._]keyvault|Azure\.Security\.KeyVault)"
    r"|(?P<vault>hashivault://|vault_(?:pki|transit)_|VAULT_ADDR|\bhvac\b|transit/(?:sign|encrypt|decrypt|keys)/|vault\.hashicorp\.com|vault-agent)"
    r"|(?P<hsm>(?i:pkcs#?11)|CloudHSM|cloudhsm|[Ss]oft[Hh][Ss][Mm]|[Yy]ubi[Hh][Ss][Mm]|\bHSM\b)"
    r"|(?P<tpm>\btpm2[_-]|\bTPM2?\b|\btss2|Secure ?Enclave|AndroidKeyStore|StrongBox)"
    r"|(?P<secret_manager>secretsmanager|google_secret_manager|SecretManagerServiceClient|external-secrets\.io|kind:\s*ExternalSecret|kind:\s*SealedSecret|\bsops:|\bop://)"
    r"|(?P<k8s_secret>secretKeyRef|secretName:)")
KEYFILE_RE = re.compile(r"(?<![\w.-])((?:/|\./|\.\./|~/|[\w-]+/)[\w./-]*?(?:\.key|key\.pem|id_(?:rsa|ed25519|ecdsa|dsa))|/[\w./-]*?\.p12)(?![\w/-]|\.pub)")


def custody_refs(rel, text, state):
    seen = set()
    for m in CUSTODY_RE.finditer(text):
        kind = CUSTODY_KINDS[m.lastgroup]
        if kind in seen:
            continue
        seen.add(kind)
        rec = state["custody_refs"].setdefault(kind, {"files": 0, "where": []})
        rec["files"] += 1
        if len(rec["where"]) < 5:
            rec["where"].append("%s:%d" % (rel, text.count("\n", 0, m.start()) + 1))
    if len(state["key_file_refs"]) < 40:
        for m in KEYFILE_RE.finditer(text):
            state["key_file_refs"].setdefault(m.group(1), "%s:%d" % (rel, text.count("\n", 0, m.start()) + 1))


def output_leaks(out_dir, secrets):
    """Files under the output directory that contain a key or secret value from the repo.

    The values are held in memory for this check only and are never written. It catches the
    report that quotes a key and the saved patch whose removed line repeats one."""
    vals = [(s, src) for s, src in {(s, src) for s, src in secrets} if len(s) >= 12]
    leaks = []
    if not vals or not out_dir.is_dir():
        return leaks
    for p in sorted(out_dir.rglob("*")):
        try:
            if not p.is_file() or p.stat().st_size > 5_000_000:
                continue
            text = p.read_text("utf-8", "replace")
        except OSError:
            continue
        src = next((src for s, src in vals if s in text), None)
        if src:
            leaks.append({"file": str(p.relative_to(out_dir)), "source": src})
    return leaks


def hybrid_view(findings, components):
    """One row per file that configures a channel: hybrid or PQ key establishment, classical only,
    or not configured there (the runtime, provider policy, or library default decides)."""
    by = {}
    for f in findings:
        if f["context"] != "product" or f.get("disposition") in DISMISSED or f["surface"] not in ("tls", "ssh", "ipsec-vpn"):
            continue
        by.setdefault((f["path"], f["surface"]), []).append(f)
    rows = []
    for (path, surface), fs in sorted(by.items()):
        ke = [f for f in fs if f["function"] == KE]
        pq = [f for f in ke if f["status"] in (PQC, CNSA2)]
        classical = [f for f in ke if f["quantum_vulnerable"] and not f.get("fallback")]
        if pq:
            names = " ".join(f["algorithm"] for f in pq)
            state = "pq-hybrid" if re.search(r"(?i)x25519|x448|sec[p]?\d|nistp|sntrup", names) else "pq-only"
        elif any(f["algorithm"].startswith("WireGuard") and f["parameter"].startswith("PresharedKey") for f in ke):
            state = "classical-with-psk"
        elif classical:
            state = "classical-only"
        elif surface == "tls" and any(f["function"] == PROTO for f in fs):
            state = "not-configured"
        else:
            continue
        d = os.path.dirname(path)
        stack = []
        for c in components:
            cd = os.path.dirname(c["path"])
            fl = c.get("pqc_floor") or {}
            if fl.get("floor") and (cd == "" or d == cd or d.startswith(cd + "/")):
                stack.append({"name": c["name"], "version": c["version"], "floor": fl["floor"], "meets": fl.get("meets")})
        rows.append({"path": path, "surface": surface, "state": state,
                     "groups": sorted({(f["algorithm"] + " " + f["parameter"]).strip() for f in ke if "suite" not in f["parameter"]})[:8],
                     "ids": [f["id"] for f in (ke or fs)][:8], "stack": stack[:4]})
    return rows


def practice_areas(findings, components, state, files):
    """The inventory seen through four working areas: inventory, vaults and libraries, hybrid, crypto agility."""
    live = [f for f in findings if f["context"] == "product" and f.get("disposition") not in DISMISSED]
    ids = lambda sel: [f["id"] for f in live if sel(f)]
    fileset = set(files)
    refs = []
    for ref, where in sorted(state["key_file_refs"].items()):
        tail = ref.lstrip("./~")
        refs.append({"ref": ref, "where": where, "in_repo": any(f == tail or f.endswith("/" + tail) for f in fileset)})
    spread = {}
    for f in live:
        if (f["quantum_vulnerable"] and f["status"] in (FIX, REPLACE, INTERIM) and f["surface"] in ("app-crypto", "token-signing")
                and Path(f["path"]).suffix.lower() in CODE):
            spread.setdefault((f["algorithm"] + " " + f["parameter"]).strip(), set()).add(f["path"])
    rows = hybrid_view(findings, components)
    return {
        "inventory": {
            "findings_product": len(live), "surfaces": len({f["surface"] for f in live}), "components": len(components),
            "unknown": len(ids(lambda f: f["status"] == UNKNOWN)),
            "not_opened_or_skipped": len(state["not_opened"]) + len(state["too_large"]) + len(state["vendored_dirs"])
                                     + len(state["skill_copies"]),
        },
        "vaults_and_libraries": {
            "keys_in_repo": ids(lambda f: f.get("practice") == "custody"),
            "keys_in_managed_service": ids(lambda f: f["rule"] == "kms-key-spec"),
            "handrolled_candidates": ids(lambda f: f.get("practice") == "implementation"),
            "managed_custody_seen": {k: state["custody_refs"][k] for k in sorted(state["custody_refs"])},
            "key_files_referenced": refs,
            "crypto_libraries": [{"name": c["name"], "version": c["version"], "path": c["path"]}
                                 for c in components if c["role"] == "crypto-library"],
        },
        "hybrid": {
            "by_state": dict(sorted(Counter(r["state"] for r in rows).items())),
            "endpoints": rows,
        },
        "agility": {
            "fixed_size_fields": ids(lambda f: f["rule"] == "fixed-size-field"),
            "pins_and_embedded_anchors": ids(lambda f: f["surface"] == "trust-pinning"),
            "boot_trust": ids(lambda f: f["rule"] == "boot-signature"),
            "algorithm_spread": [{"algorithm": k, "code_files": len(v), "paths": sorted(v)[:6]}
                                 for k, v in sorted(spread.items(), key=lambda kv: (-len(kv[1]), kv[0])) if len(v) > 1],
        },
    }


# ---------------------------------------------------------------- scanning

def redact(line):
    s = line.strip()
    s = SECRETISH.sub(lambda m: m.group(1) + m.group(2) + "[redacted]", s)
    s = LONGBLOB.sub(lambda m: m.group(0) if SUITE_RE.fullmatch(m.group(0)) or re.fullmatch(r"[A-Za-z_-]+", m.group(0)) else "[redacted]", s)
    return s[:200]


def context_of(rel):
    parts = {p.lower() for p in Path(rel).parts[:-1]}
    name = Path(rel).name
    if parts & TEST_PARTS or TEST_NAME.search(name):
        return "test"
    if parts & EXAMPLE_PARTS or re.search(r"(?i)\.(example|sample|template|dist)$|^example[._-]", name):
        return "example"
    return "product"


def skill_copies(root, files):
    """Directories below root that hold a copy of this skill: a SKILL.md whose frontmatter names
    pqc-readiness, beside scripts/crypto_inventory.py. Its detection tables, fixtures, and evals name
    every weak algorithm on purpose, so a vendored or installed copy would fail its own gate. A scan
    rooted at the skill itself asked for it, so the root is never a copy."""
    fileset = set(files)
    copies = []
    for f in files:
        d = os.path.dirname(f)
        if not d or os.path.basename(f) != "SKILL.md" or d + "/scripts/crypto_inventory.py" not in fileset:
            continue
        try:
            with open(root / f, encoding="utf-8", errors="replace") as fh:
                head = fh.read(8192).splitlines()
        except OSError:
            continue
        if head[:1] == ["---"] and "---" in head[1:]:
            if any(SKILL_NAME.match(line) for line in head[1:head.index("---", 1)]):
                copies.append(d)
    return sorted(copies)


def list_files(root, subpaths, skipped):
    files = []
    use_git = (root / ".git").exists() and shutil.which("git")
    if use_git:
        try:
            out = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
                                 capture_output=True, timeout=120)
            if out.returncode == 0:
                files = [f for f in out.stdout.decode("utf-8", "replace").split("\0") if f]
        except Exception:
            files = []
    if not files:
        for dp, dns, fns in os.walk(root):
            rel = os.path.relpath(dp, root)
            keep = []
            for d in dns:
                if d in SKIP_DIRS:
                    if d in VENDORED:
                        skipped["vendored_dirs"].add(os.path.normpath(os.path.join(rel, d)))
                else:
                    keep.append(d)
            dns[:] = keep
            for fn in fns:
                files.append(os.path.normpath(os.path.join(rel, fn)))
    # A re-run without --out, or with a different one, would otherwise read an earlier
    # inventory as source and report every finding a second time.
    own = set()
    for f in files:
        name = os.path.basename(f)
        if name.endswith(".json") and "inventory" in name:
            try:
                with open(root / f, "rb") as fh:
                    if SCHEMA.split("@")[0].encode() in fh.read(4096):
                        own.add(os.path.dirname(f))
            except OSError:
                pass
    skipped["own_output_dirs"].update(d or "." for d in own)

    def is_own(f):
        d, name = os.path.dirname(f), os.path.basename(f)
        if d == "" and "" in own:
            # Output written into the repo root: skip the output files, not the repo.
            return name in OWN_FILES or (name.endswith(".json") and "inventory" in name)
        return any(o and (d == o or d.startswith(o + "/")) for o in own)

    copies = skill_copies(root, files)
    res = []
    for f in sorted(set(files)):
        if is_own(f):
            continue
        parts = Path(f).parts
        hit = [p for p in parts[:-1] if p in SKIP_DIRS]
        if hit:
            if hit[0] in VENDORED:
                skipped["vendored_dirs"].add(str(Path(*parts[:parts.index(hit[0]) + 1])))
            continue
        if subpaths and not any(f == s or f.startswith(s.rstrip("/") + "/") for s in subpaths):
            continue
        copy = next((c for c in copies if f.startswith(c + "/")), None)
        if copy:
            skipped["skill_copies"].add(copy)
            continue
        res.append(f)
    return res


def parse_codeowners(root):
    for cand in ("CODEOWNERS", ".github/CODEOWNERS", "docs/CODEOWNERS", ".gitlab/CODEOWNERS"):
        p = root / cand
        if p.is_file():
            rules = []
            for line in p.read_text("utf-8", "replace").splitlines():
                line = line.split("#")[0].strip()
                if not line:
                    continue
                bits = line.split()
                if len(bits) >= 2:
                    rules.append((bits[0], " ".join(bits[1:])))
            return rules
    return []


def owner_of(rel, rules):
    owner = ""
    for pat, who in rules:
        p = pat.lstrip("/")
        if pat.endswith("/"):
            ok = rel.startswith(p) or ("/" + p) in ("/" + rel) and not pat.startswith("/")
        elif "*" in p or "?" in p:
            ok = fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(os.path.basename(rel), p) or fnmatch.fnmatch(rel, p + "/*")
        else:
            ok = rel == p or rel.startswith(p + "/") or (not pat.startswith("/") and os.path.basename(rel) == p)
        if ok:
            owner = who
    return owner


def openssl_cert(pem_text):
    exe = shutil.which("openssl")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "x509", "-noout", "-text"], input=pem_text.encode(), capture_output=True, timeout=15)
    except Exception:
        return None
    if out.returncode != 0:
        return None
    t = out.stdout.decode("utf-8", "replace")
    g = lambda pat: (re.search(pat, t) or [None, None])[1]
    info = {
        "subject": (g(r"Subject:\s*(.+)") or "").strip()[:120],
        "issuer": (g(r"Issuer:\s*(.+)") or "").strip()[:120],
        "not_after": (g(r"Not After\s*:\s*(.+)") or "").strip(),
        "signature_algorithm": g(r"Signature Algorithm:\s*([\w-]+)") or "",
        "key_algorithm": g(r"Public Key Algorithm:\s*([\w-]+)") or "",
        "key_bits": to_int(g(r"Public-Key:\s*\((\d+) bit")),
        "curve": g(r"NIST CURVE:\s*([\w-]+)") or g(r"ASN1 OID:\s*([\w-]+)") or "",
        "is_ca": bool(re.search(r"CA:TRUE", t)),
    }
    info["self_signed"] = bool(info["subject"]) and info["subject"] == info["issuer"]
    return info


def cert_findings(info):
    out = []
    ka = info["key_algorithm"].lower()
    who = "CA certificate" if info["is_ca"] else "certificate"
    if "rsa" in ka:
        f = rsa(info["key_bits"], CERT, "high")
    elif "ec" in ka:
        f = curve(info["curve"] or "P-%s" % info["key_bits"], CERT, "high") or mk(CERT, "ECDSA", info["curve"], UNKNOWN, "", True)
    elif "ed25519" in ka or "ed448" in ka:
        f = curve(ka, SIG, "high")
    elif "dsa" in ka and "ml" not in ka:
        f = dsa(info["key_bits"], CERT, "high")
    else:
        f = pq_sig(ka) or mk(CERT, info["key_algorithm"] or "unknown", "", UNKNOWN, "Unrecognized key algorithm.", None)
    f["parameter"] = (f["parameter"] + ", " + who).strip(", ")
    f["cert"] = info
    out.append(f)
    for s in sig_name(info["signature_algorithm"]):
        if s["function"] == HASH:
            s["cert"] = info
            s["parameter"] = "certificate signature"
            s["confidence"] = "high"
            out.append(s)
    return out


def scan_file(root, rel, findings, state, include_docs):
    p = root / rel
    name = p.name
    ext = p.suffix.lower()
    low = name.lower()
    if name in LOCKFILES or ext in BINARY_EXT or low.endswith(".min.js") or low.endswith(".min.css"):
        return
    if re.fullmatch(r"\.env(\..+)?", low) and not re.search(r"example|sample|template|dist", low):
        state["not_opened"].append(rel)
        return
    if ext in KEYSTORE_EXT:
        add(findings, rel, 0, "", "keystore-file", "key-material",
            mk(CERT, "keystore", ext.lstrip("."), UNKNOWN,
               "Opaque keystore. List its entries where the password is available: 'keytool -list -v' or 'openssl pkcs12 -info -nokeys'.",
               None, "high"), state)
        return
    if ext in DOC_EXT and not include_docs:
        state["docs_skipped"] += 1
        return
    try:
        if p.stat().st_size > MAX_BYTES:
            state["too_large"].append(rel)
            return
        raw = p.read_bytes()
    except OSError:
        return
    if b"\0" in raw[:4096]:
        if ext in (".der", ".cer", ".crt"):
            add(findings, rel, 0, "", "cert-file", "pki-cert",
                mk(CERT, "certificate", "DER file", UNKNOWN, "Binary certificate: read it with 'openssl x509 -inform DER -noout -text'.", None, "high"), state)
        return
    text = raw.decode("utf-8", "replace")
    state["files_scanned"] += 1
    lowtext = text.lower()
    lines = text.split("\n")

    # PEM blocks: classify by header, never read or emit the body.
    in_pem, pem_buf, pem_kind, pem_start, certs_here = False, [], "", 0, 0
    masked = [False] * len(lines)
    if "-----begin " in lowtext:
        for i, line in enumerate(lines):
            if not in_pem:
                b = PEM_BEGIN.search(line)
                if b:
                    in_pem, pem_kind, pem_start, pem_buf = True, b.group(1), i, [line]
                    masked[i] = True
                    if "PRIVATE KEY" in pem_kind:
                        alg = pem_kind.replace("PRIVATE KEY", "").replace("ENCRYPTED", "").strip() or "type not in header"
                        note = ("A private key is committed to the repository. Rotate it and remove it from history. "
                                "Read from the header line only; the key body was not parsed.")
                        f = mk(SIG if alg != "type not in header" else ASYM, {"EC": "EC", "RSA": "RSA", "DSA": "DSA", "OPENSSH": "SSH key"}.get(alg, "private key"),
                               "private key in repository", FIX, note, True if alg in ("EC", "RSA", "DSA") else None, "high")
                        practice(f, "custody")
                        add(findings, rel, i + 1, "-----BEGIN %s-----" % pem_kind, "private-key-in-repo", "key-material", f, state)
            else:
                masked[i] = True
                pem_buf.append(line)
                if "PRIVATE KEY" in pem_kind and len(pem_buf) <= 3 and re.fullmatch(r"[A-Za-z0-9+/=]{40,}", line.strip()):
                    state["secrets"].append((line.strip(), rel))
                if PEM_END.search(line):
                    in_pem = False
                    if pem_kind == "CERTIFICATE" and certs_here < 5:
                        certs_here += 1
                        info = openssl_cert("\n".join(l.strip() for l in pem_buf))
                        if info:
                            for f in cert_findings(info):
                                add(findings, rel, pem_start + 1, "-----BEGIN CERTIFICATE----- (%s)" % (info["subject"] or "subject not read"),
                                    "cert-file", "pki-cert", f, state)
                        else:
                            add(findings, rel, pem_start + 1, "-----BEGIN CERTIFICATE-----", "cert-file", "pki-cert",
                                mk(CERT, "certificate", "not parsed", UNKNOWN, "openssl is not available or could not parse this certificate.", None, "low"), state)
                    elif pem_kind == "CERTIFICATE":
                        state["cert_bundles_truncated"].add(rel)
                    elif pem_kind == "CERTIFICATE REQUEST":
                        pass
                    if pem_kind == "CERTIFICATE" and ext in CODE:
                        add(findings, rel, pem_start + 1, "-----BEGIN CERTIFICATE-----", "embedded-anchor", "trust-pinning",
                            practice(mk(CERT, "certificate compiled into code", "PEM in source", PRACTICE,
                                        "A certificate or trust anchor embedded in source changes only with a release. If this "
                                        "is what the code trusts, moving the issuing CA or its key type means shipping every "
                                        "client again. Load trust anchors from configuration, or ship the next anchor before "
                                        "the old one retires.", None, "medium"), "agility"), state)
                    pem_buf = []

    custody_refs(rel, text, state)

    # WireGuard is recognized by file shape, not by a line.
    if "[interface]" in lowtext and "[peer]" in lowtext and "publickey" in lowtext:
        psk = "presharedkey" in lowtext
        f = curve("X25519", KE)
        f["algorithm"] = "WireGuard (X25519)"
        f["parameter"] = "PresharedKey set" if psk else "no PresharedKey"
        f["note"] = ("WireGuard's handshake is Curve25519 only. " +
                     ("A pre-shared key is mixed in, which WireGuard documents as its post-quantum mitigation: keep it and rotate it."
                      if psk else "Adding a per-peer PresharedKey is WireGuard's documented post-quantum mitigation."))
        ln = next((i + 1 for i, l in enumerate(lines) if l.strip().lower() == "[interface]"), 1)
        add(findings, rel, ln, "[Interface]", "vpn-wireguard", "ipsec-vpn", f, state)
        for i, l in enumerate(lines):
            wk = re.match(r"\s*(PrivateKey|PresharedKey)\s*=\s*([A-Za-z0-9+/]{43}=)", l)
            if wk:
                state["secrets"].append((wk.group(2), rel))
                add(findings, rel, i + 1, "", "private-key-in-repo", "key-material",
                    practice(mk(ASYM if wk.group(1) == "PrivateKey" else AUTH, "WireGuard " + ("private key" if wk.group(1) == "PrivateKey" else "pre-shared key"),
                                "in a committed config", FIX,
                                "A WireGuard key is committed with the tunnel configuration. Rotate it and have the host "
                                "read it from a secret store (wg-quick PostUp, or a file outside the repo). The value was "
                                "not copied into this inventory.", None, "high"), "custody", wk.group(1) + " = [redacted]"), state)

    active = []
    for r in RULES:
        if r["exts"] is not None and ext not in r["exts"]:
            continue
        if r["names"] is not None and not any(fnmatch.fnmatch(low, n) for n in r["names"]):
            continue
        if r["hint"] and not any(h in lowtext for h in r["hint"]):
            continue
        active.append(r)
    if not active:
        return
    found_secrets = []
    ctx = {"path": rel, "ext": ext, "lines": lines, "lowtext": lowtext, "i": 0, "line": "", "secrets": found_secrets}
    for i, line in enumerate(lines):
        if masked[i] or len(line) > MAX_LINE or not line.strip():
            continue
        ll = None
        for r in active:
            if r["hint"]:
                if ll is None:
                    ll = line.lower()
                if not any(h in ll for h in r["hint"]):
                    continue
            for m in r["re"].finditer(line):
                ctx["i"], ctx["line"] = i, line
                try:
                    res = r["h"](m, ctx) or []
                except Exception:
                    state["rule_errors"][r["id"]] += 1
                    continue
                for f in res:
                    if f:
                        add(findings, rel, i + 1, line, r["id"], f.get("surface") or r["surface"], f, state)
    state["secrets"].extend((s, rel) for s in found_secrets)


def add(findings, rel, line_no, line, rule, surface, f, state):
    key = (rel, f["algorithm"], f["parameter"])
    # A hit whose role is not visible (ASYM) folds into a specific one for the same curve or key in
    # the same file, and a later specific hit takes over an earlier vague one.
    fam = lambda a: "EC" if a in ("EC", "ECDH", "ECDSA") else a
    alt = [k for k in state["by_file"].get(rel, ()) if k[2] == f["parameter"] and (
        k[1] == f["algorithm"] or (fam(k[1]) == fam(f["algorithm"]) and ASYM in (f["function"], findings[k]["function"])))]
    if alt:
        cur = findings[alt[0]]
        if cur["function"] == ASYM and f["function"] != ASYM:
            cur["function"], cur["algorithm"], cur["surface"], cur["rule"] = f["function"], f["algorithm"], surface, rule
        if line_no and line_no not in cur["lines"]:
            cur["lines"].append(line_no)
            cur["occurrences"] += 1
        return
    state["by_file"].setdefault(rel, []).append(key)
    fid = "PQC-" + hashlib.sha1("|".join([rel, surface, f["algorithm"], f["parameter"]]).encode()).hexdigest()[:8]
    rec = {
        "id": fid, "rule": rule, "surface": surface, "function": f["function"],
        "algorithm": f["algorithm"], "parameter": f["parameter"], "status": f["status"],
        "quantum_vulnerable": f["quantum_vulnerable"], "priority": "", "advisory_action": 0,
        "path": rel, "line": line_no, "lines": [line_no] if line_no else [], "occurrences": 1,
        "evidence": f.get("evidence") or (redact(line) if line else ""), "context": context_of(rel),
        "confidence": f["confidence"], "owner": owner_of(rel, state["owners"]), "note": f["note"],
    }
    if "cert" in f:
        rec["cert"] = f["cert"]
    if f.get("fallback"):
        rec["fallback"] = True
    if f.get("practice"):
        rec["practice"] = f["practice"]
    findings[key] = rec


def dedupe(findings):
    """Drop a hit that a more specific hit in the same file already covers, so nobody has to
    dismiss the duplicate by hand in triage."""
    by_file = {}
    for k, f in findings.items():
        by_file.setdefault(f["path"], []).append(k)
    for keys in by_file.values():
        for k in keys:
            f = findings.get(k)
            if f is None:
                continue
            for k2 in keys:
                g = findings.get(k2)
                if g is None or k2 == k or g["algorithm"] != f["algorithm"]:
                    continue
                # "DSA" from a signature name next to "DSA 1024-bit" from the key generation.
                vague = f["parameter"] == "" and g["parameter"] != "" and f["function"] == g["function"]
                # A classical group reported once by a language rule and once, as the fallback
                # behind a PQ group, by the rule that read the whole list on the same line.
                shadow = (g.get("fallback") and g["parameter"].startswith(f["parameter"] + ",")
                          and set(f["lines"]) <= set(g["lines"]))
                if vague or shadow:
                    for n in f["lines"]:
                        if n not in g["lines"]:
                            g["lines"].append(n)
                            g["occurrences"] += 1
                    del findings[k]
                    break


def priority(f, profile):
    # P1 means weak against an attacker today. Under the general profile a sound classical
    # algorithm is never P1 on the scanner's word alone: mixing X25519 with 1024-bit DH in the
    # top tier leaves a team unable to tell what to do first. Triage raises the long-lived ones.
    s, fn = f["status"], f["function"]
    ke = fn in (KE, PROTO)
    # Slow to replace and trusted for years: roots of trust and release signing.
    anchor = f["surface"] == "code-signing" or bool((f.get("cert") or {}).get("is_ca"))
    if s == FIX:
        p = 2 if fn == HASH and f["confidence"] == "low" else 1
    elif s == REPLACE:
        if profile == "nss":
            # Not CNSA 1.0 either, so already out of policy for a National Security System.
            p = 1 if ke else 2
        else:
            # ASYM is a key whose use the scanner could not see; it may be key transport.
            p = 2 if (ke or anchor or fn == ASYM) else 3
    elif s == INTERIM:
        p = 2 if ke else 3
    elif s == UNKNOWN:
        p = 2 if ((f["quantum_vulnerable"] and ke) or anchor) else 3
    elif s == SYM:
        p = 2 if profile == "nss" else 4
    elif s == PQC:
        p = 2 if profile == "nss" else 0
    elif s == PRACTICE:
        # Unreviewed cryptographic code is a present risk once confirmed. An agility blocker
        # exposes nothing by itself: it decides how hard the later change is.
        p = 2 if f.get("practice") == "implementation" else 3
    else:
        p = 0
    if p and f.get("fallback"):
        p = max(p, 3)
    if p and f["context"] != "product":
        p = 4
    return "P%d" % p if p else "-"


def advisory_action(f):
    if f["surface"] == "tls":
        return 2
    if f["surface"] in ("pki-cert", "code-signing", "token-signing", "key-material", "trust-pinning", "storage-schema"):
        return 3 if f.get("cert", {}).get("is_ca") else 4
    return 5


# ---------------------------------------------------------------- components

LIB_RE = re.compile(
    r"(?i)(crypt|jwt|webtoken|jose|\btls|ssl|\bssh|pgp|gpg|saml|oidc|x509|pki|nacl|sodium|25519|secp|ecdsa|\brsa\b|kyber|mlkem|ml-kem|"
    r"dilithium|mldsa|pqc|\boqs|bouncycastle|bcprov|bcpkix|bctls|bc-fips|conscrypt|tcnative|paramiko|rustls|\bring\b|aws-lc|"
    r"boringssl|wolfssl|mbedtls|libressl|sigstore|cosign|noble|node-forge|jsrsasign|certifi|passport|authlib|keycloak|spiffe|circl|grpc)")
LIB_SKIP = re.compile(r"(?i)^(bcrypt|bcryptjs|argon2.*|scrypt.*|@types/.*|typescript|eslint.*|crypto-browserify|pycryptodome-test-vectors)$")
FLOORS = {
    "go": ((1, 24), "Go 1.24 added crypto/mlkem and enables the X25519MLKEM768 hybrid by default in crypto/tls when CurvePreferences is unset."),
    "openssl": ((3, 5), "OpenSSL 3.5 added ML-KEM, ML-DSA, and SLH-DSA and offers X25519MLKEM768 by default in TLS 1.3."),
    "openssh": ((9, 9), "OpenSSH 9.9 added mlkem768x25519-sha256 and 10.0 made it the default. 9.0 and later offer sntrup761x25519-sha512."),
    "java": ((24,), "JDK 24 added ML-KEM and ML-DSA APIs (JEP 496, 497). Hybrid TLS 1.3 key exchange is JEP 527, delivered in JDK 27."),
}
LINKED = "PQC in TLS depends on the OpenSSL (or other TLS library) this links, not on its own version: check the linked library."
IMAGE_PRODUCT = {
    "golang": "go", "go": "go", "openjdk": "java", "eclipse-temurin": "java", "amazoncorretto": "java",
    "temurin": "java", "ibm-semeru-runtimes": "java", "openssl": "openssl",
}
LINKED_IMAGES = {"nginx", "haproxy", "httpd", "apache", "envoy", "traefik", "caddy", "node", "python", "ruby", "php",
                 "postgres", "mysql", "mariadb", "redis", "rabbitmq", "alpine", "debian", "ubuntu", "centos",
                 "rockylinux", "almalinux", "amazonlinux", "fedora", "busybox", "openresty", "kong"}


def vtuple(v):
    nums = re.findall(r"\d+", str(v))
    return tuple(int(n) for n in nums[:3])


def floor_for(product, version):
    if product not in FLOORS:
        return None
    floor, note = FLOORS[product]
    vt = vtuple(version)
    if product == "java" and vt[:1] == (1,) and len(vt) > 1:
        vt = vt[1:]
    meets = (vt[:len(floor)] >= floor) if vt else None
    return {"floor": ".".join(map(str, floor)), "meets": meets, "note": note}


def comp(components, name, version, ecosystem, role, path, line=0, product=None):
    rec = {"name": name, "version": str(version or "").strip(), "ecosystem": ecosystem, "role": role,
           "path": path, "line": line}
    fl = floor_for(product or name, version) if version else None
    if fl:
        rec["pqc_floor"] = fl
    elif role in ("base-image", "runtime") and (product or name) in LINKED_IMAGES:
        rec["pqc_note"] = LINKED
    key = (name, rec["version"], ecosystem, path)
    components.setdefault(key, rec)


def scan_components(root, files, components):
    for rel in files:
        p = root / rel
        name = p.name
        low = name.lower()
        try:
            if p.stat().st_size > MAX_BYTES:
                continue
        except OSError:
            continue

        def text():
            return p.read_text("utf-8", "replace")

        try:
            if name == "package.json":
                data = json.loads(text())
                for sec in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                    for dep, ver in (data.get(sec) or {}).items():
                        if LIB_RE.search(dep) and not LIB_SKIP.match(dep):
                            comp(components, dep, ver, "npm", "crypto-library", rel)
                node = (data.get("engines") or {}).get("node")
                if node:
                    comp(components, "node", node, "runtime", "runtime", rel)
            elif re.fullmatch(r"requirements.*\.txt|constraints.*\.txt", low):
                for i, line in enumerate(text().splitlines(), 1):
                    m = re.match(r"\s*([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(?:[=~<>!]=?\s*([^\s;#,]+))?", line)
                    if m and LIB_RE.search(m.group(1)) and not LIB_SKIP.match(m.group(1)):
                        comp(components, m.group(1), m.group(2) or "", "pypi", "crypto-library", rel, i)
            elif name == "pyproject.toml" or name == "Pipfile":
                t = text()
                for i, line in enumerate(t.splitlines(), 1):
                    m = re.match(r"\s*[\"']?([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(?:[=~<>!^]=?|=\s*[\"'{])\s*[\"']?[\^~>=<]*\s*([0-9][^\s\"',;}]*)?", line)
                    if m and LIB_RE.search(m.group(1)) and not LIB_SKIP.match(m.group(1)) and m.group(1).lower() not in ("name", "version", "description"):
                        comp(components, m.group(1), m.group(2) or "", "pypi", "crypto-library", rel, i)
                m = re.search(r"(?:requires-python|python)\s*=\s*[\"']([^\"']+)", t)
                if m:
                    comp(components, "python", m.group(1), "runtime", "runtime", rel)
            elif name == "go.mod":
                for i, line in enumerate(text().splitlines(), 1):
                    m = re.match(r"\s*(?:toolchain\s+go|go\s+)(\d+\.\d+(?:\.\d+)?)", line)
                    if m:
                        comp(components, "go", m.group(1), "runtime", "runtime", rel, i)
                        continue
                    m = re.match(r"\s*(?:require\s+)?([\w./-]+\.[\w./-]+)\s+(v[\w.+-]+)", line)
                    if m and LIB_RE.search(m.group(1)):
                        comp(components, m.group(1), m.group(2), "go", "crypto-library", rel, i)
            elif name == "Cargo.toml":
                for i, line in enumerate(text().splitlines(), 1):
                    m = re.match(r"\s*([A-Za-z0-9_-]+)\s*=\s*(?:\"([^\"]+)\"|\{[^}]*version\s*=\s*\"([^\"]+)\")", line)
                    if m and LIB_RE.search(m.group(1)) and m.group(1) not in ("name", "version", "edition"):
                        comp(components, m.group(1), m.group(2) or m.group(3), "cargo", "crypto-library", rel, i)
            elif name == "pom.xml":
                t = text()
                for m in re.finditer(r"<artifactId>([^<]+)</artifactId>\s*<version>([^<]+)</version>", t):
                    if LIB_RE.search(m.group(1)):
                        comp(components, m.group(1), m.group(2), "maven", "crypto-library", rel, t[:m.start()].count("\n") + 1)
                m = re.search(r"<(?:java\.version|maven\.compiler\.(?:release|source|target))>([^<]+)<", t)
                if m:
                    comp(components, "java", m.group(1), "runtime", "runtime", rel)
            elif low in ("build.gradle", "build.gradle.kts"):
                t = text()
                for m in re.finditer(r"[\"']([\w.-]+):([\w.-]+):([\w.+-]+)[\"']", t):
                    if LIB_RE.search(m.group(1) + ":" + m.group(2)):
                        comp(components, m.group(1) + ":" + m.group(2), m.group(3), "maven", "crypto-library", rel, t[:m.start()].count("\n") + 1)
                m = re.search(r"(?:JavaVersion\.VERSION_|jvmToolchain\(|JavaLanguageVersion\.of\(|sourceCompatibility\s*=\s*[\"']?)(\d+)", t)
                if m:
                    comp(components, "java", m.group(1), "runtime", "runtime", rel)
            elif name == "Gemfile":
                for i, line in enumerate(text().splitlines(), 1):
                    m = re.match(r"\s*gem\s+[\"']([^\"']+)[\"'](?:\s*,\s*[\"']([^\"']+)[\"'])?", line)
                    if m and LIB_RE.search(m.group(1)) and not LIB_SKIP.match(m.group(1)):
                        comp(components, m.group(1), m.group(2) or "", "gem", "crypto-library", rel, i)
            elif name == "composer.json":
                data = json.loads(text())
                for sec in ("require", "require-dev"):
                    for dep, ver in (data.get(sec) or {}).items():
                        if LIB_RE.search(dep):
                            comp(components, dep, ver, "composer", "crypto-library", rel)
            elif low.endswith((".csproj", ".fsproj", ".props")):
                t = text()
                for m in re.finditer(r"<PackageReference\s+Include=\"([^\"]+)\"\s+Version=\"([^\"]+)\"", t):
                    if LIB_RE.search(m.group(1)) or "IdentityModel" in m.group(1):
                        comp(components, m.group(1), m.group(2), "nuget", "crypto-library", rel, t[:m.start()].count("\n") + 1)
                m = re.search(r"<TargetFrameworks?>([^<]+)<", t)
                if m:
                    comp(components, "dotnet", m.group(1), "runtime", "runtime", rel)
            elif low.startswith("dockerfile") or low.endswith(".dockerfile") or low == "containerfile":
                for i, line in enumerate(text().splitlines(), 1):
                    m = re.match(r"\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", line, re.I)
                    if m and m.group(1).lower() != "scratch" and "$" not in m.group(1):
                        add_image(components, m.group(1), rel, i)
            elif p.suffix.lower() in (".yml", ".yaml"):
                t = text()
                if "image:" in t or "-version" in t:
                    for i, line in enumerate(t.splitlines(), 1):
                        m = re.match(r"\s*-?\s*image:\s*[\"']?([^\s\"'#]+)", line)
                        if m and "$" not in m.group(1) and "{" not in m.group(1):
                            add_image(components, m.group(1), rel, i)
                            continue
                        m = re.match(r"\s*(node|go|python|java|dotnet)-version:\s*[\"']?([\w.x*-]+)", line)
                        if m:
                            comp(components, {"dotnet": "dotnet"}.get(m.group(1), m.group(1)), m.group(2), "runtime", "runtime", rel, i)
            elif low in (".nvmrc", ".node-version"):
                comp(components, "node", text().strip().lstrip("v"), "runtime", "runtime", rel)
            elif low == ".python-version":
                comp(components, "python", text().strip(), "runtime", "runtime", rel)
            elif low in (".go-version", ".java-version"):
                comp(components, low[1:].split("-")[0], text().strip(), "runtime", "runtime", rel)
            elif low == ".tool-versions":
                for i, line in enumerate(text().splitlines(), 1):
                    m = re.match(r"\s*(nodejs|golang|python|java)\s+(\S+)", line)
                    if m:
                        comp(components, {"nodejs": "node", "golang": "go"}.get(m.group(1), m.group(1)),
                             re.sub(r"^[a-z-]+-", "", m.group(2)), "runtime", "runtime", rel, i)
        except (OSError, ValueError, json.JSONDecodeError):
            continue


def add_image(components, ref, rel, line):
    ref = ref.split("@")[0]
    base, _, tag = ref.rpartition(":") if ":" in ref.split("/")[-1] else (ref, "", "")
    short = base.split("/")[-1].lower()
    product = IMAGE_PRODUCT.get(short, short)
    comp(components, base, tag or "untagged", "container", "base-image", rel, line, product=product)


# ---------------------------------------------------------------- output

DISPOSITIONS = ("confirmed", "false-positive", "out-of-scope", "accepted-risk", "needs-info")
DISMISSED = ("false-positive", "out-of-scope")


def apply_triage(findings, triage, state):
    """Merge the reviewer's decisions (triage.json) into the scan, keyed by stable finding id.

    The scan is regenerated on every run; triage.json is the part a person or the model
    writes, so judgment survives a re-run and every number in the report still comes from here.
    """
    errors = []
    disp = triage.get("dispositions") or {}
    by_id = {f["id"]: f for f in findings}
    for fid, d in disp.items():
        f = by_id.get(fid)
        if not f:
            state["triage_orphans"].append(fid)
            continue
        dv = d.get("disposition", "confirmed")
        if dv not in DISPOSITIONS:
            errors.append("%s: disposition must be one of %s" % (fid, ", ".join(DISPOSITIONS)))
            continue
        if dv in DISMISSED + ("accepted-risk",) and not d.get("reason"):
            errors.append("%s: a %s disposition needs a reason" % (fid, dv))
            continue
        f["disposition"] = dv
        f["triage_reason"] = d.get("reason", "")
        if d.get("priority") in ("P1", "P2", "P3", "P4"):
            f["scanner_priority"], f["priority"] = f["priority"], d["priority"]
        for k in ("owner", "exposure", "data_lifetime", "action"):
            if d.get(k):
                f[k] = d[k]
        if dv in DISMISSED:
            f["priority"] = "-"
    for i, a in enumerate(triage.get("added") or []):
        missing = [k for k in ("surface", "function", "algorithm", "status", "path", "note") if not a.get(k)]
        if missing or a.get("status") not in STATUS_ORDER:
            errors.append("added[%d]: needs surface, function, algorithm, status (%s), path, note" % (i, ", ".join(STATUS_ORDER)))
            continue
        rec = {
            "id": "PQC-" + hashlib.sha1("|".join([a["path"], a["surface"], a["algorithm"], a.get("parameter", "")]).encode()).hexdigest()[:8],
            "rule": "manual", "surface": a["surface"], "function": a["function"], "algorithm": a["algorithm"],
            "parameter": a.get("parameter", ""), "status": a["status"], "quantum_vulnerable": a.get("quantum_vulnerable"),
            "priority": "", "advisory_action": 0, "path": a["path"], "line": int(a.get("line") or 0),
            "lines": [int(a["line"])] if a.get("line") else [], "occurrences": 1, "evidence": str(a.get("evidence", ""))[:200],
            "context": a.get("context", "product"), "confidence": "manual", "owner": a.get("owner") or owner_of(a["path"], state["owners"]),
            "note": a["note"], "disposition": "confirmed", "triage_reason": a.get("reason", "Found by hand."),
        }
        rec["_manual_priority"] = a.get("priority")
        if a.get("practice") in ("custody", "implementation", "agility"):
            rec["practice"] = a["practice"]
        if rec["id"] not in by_id:
            findings.append(rec)
            by_id[rec["id"]] = rec
    return errors


def summarize(findings, components, state, profile):
    actionable = [f for f in findings if f["context"] == "product" and f.get("disposition") not in DISMISSED]
    by_status = Counter(f["status"] for f in actionable)
    by_surface = Counter(f["surface"] for f in actionable)
    by_priority = Counter(f["priority"] for f in actionable)
    by_action = Counter(str(f["advisory_action"]) for f in actionable if f["priority"] != "-")
    qv = sum(1 for f in actionable if f["quantum_vulnerable"])
    below = [c for c in components if c.get("pqc_floor", {}).get("meets") is False]
    dismissed = sum(1 for f in findings if f.get("disposition") in DISMISSED)
    return {
        "findings_total": len(findings), "findings_product": len(actionable),
        "findings_test_or_example": sum(1 for f in findings if f["context"] != "product"),
        "dismissed_in_triage": dismissed,
        "triaged": sum(1 for f in findings if f.get("disposition")),
        "quantum_vulnerable_product": qv,
        "by_status": {s: by_status.get(s, 0) for s in STATUS_ORDER},
        "by_surface": dict(sorted(by_surface.items())),
        "by_priority": {p: by_priority.get(p, 0) for p in ("P1", "P2", "P3", "P4", "-")},
        "by_advisory_action": dict(sorted(by_action.items())),
        "by_practice": dict(sorted(Counter(f["practice"] for f in actionable if f.get("practice")).items())),
        "components": len(components), "components_below_pqc_floor": len(below),
        "files_scanned": state["files_scanned"],
    }


def md_summary(inv, limit=20):
    s = inv["summary"]
    L = []
    L.append("# Cryptography inventory: %s (profile %s)" % (inv["root_name"], inv["profile"]))
    L.append("")
    L.append("Files scanned: %d. Findings in product code and config: %d (%d quantum-vulnerable). In tests and examples: %d. Components: %d (%d below a PQC floor)." % (
        s["files_scanned"], s["findings_product"], s["quantum_vulnerable_product"], s["findings_test_or_example"],
        s["components"], s["components_below_pqc_floor"]))
    if s["triaged"]:
        L.append("Triage applied: %d findings have a disposition, %d dismissed as false positive or out of scope (not counted above)." % (
            s["triaged"], s["dismissed_in_triage"]))
    else:
        L.append("No triage yet: these are scanner candidates, not confirmed findings.")
    L.append("")
    L.append("| Status | Count |   | Priority | Count |   | Surface | Count |")
    L.append("|---|---|---|---|---|---|---|---|")
    st = [(k, v) for k, v in s["by_status"].items()]
    pr = [(k, v) for k, v in s["by_priority"].items()]
    su = sorted(s["by_surface"].items(), key=lambda kv: -kv[1])
    for i in range(max(len(st), len(pr), len(su))):
        a = st[i] if i < len(st) else ("", "")
        b = pr[i] if i < len(pr) else ("", "")
        c = su[i] if i < len(su) else ("", "")
        L.append("| %s | %s |   | %s | %s |   | %s | %s |" % (a[0], a[1], b[0], b[1], c[0], c[1]))
    L.append("")
    top = [f for f in inv["findings"] if f["context"] == "product" and f["priority"] in ("P1", "P2")
           and f.get("disposition") not in DISMISSED][:limit]
    if top:
        L.append("## First %d P1 and P2 findings (all are in inventory.json)" % len(top))
        L.append("")
        L.append("| Id | Pri | Status | Surface | Algorithm | Parameter | Location |")
        L.append("|---|---|---|---|---|---|---|")
        for f in top:
            L.append("| %s | %s | %s | %s | %s | %s | %s:%s |" % (
                f["id"], f["priority"], f["status"], f["surface"], f["algorithm"], f["parameter"], f["path"], f["line"]))
        L.append("")
    pa = inv.get("practice_areas")
    if pa:
        v, hy, ag = pa["vaults_and_libraries"], pa["hybrid"], pa["agility"]
        seen = ", ".join("%s (%d file%s)" % (k, r["files"], "" if r["files"] == 1 else "s") for k, r in v["managed_custody_seen"].items())
        inrepo = sum(1 for r in v["key_files_referenced"] if r["in_repo"])
        L.append("## Practice areas")
        L.append("")
        L.append("- Inventory: %d product findings on %d surfaces, %d components, %d with the algorithm or size still unknown." % (
            pa["inventory"]["findings_product"], pa["inventory"]["surfaces"], pa["inventory"]["components"], pa["inventory"]["unknown"]))
        L.append("- Vaults and libraries: %d key(s) or secret(s) held in the repo, %d hand-rolled candidate(s), %d key file path(s) referenced (%d of them committed). Managed custody seen: %s." % (
            len(v["keys_in_repo"]), len(v["handrolled_candidates"]), len(v["key_files_referenced"]), inrepo,
            seen or "none (no KMS, HSM, vault, or secret-manager reference found)"))
        L.append("- Hybrid: %d place(s) set key establishment: %s." % (
            len(hy["endpoints"]), ", ".join("%d %s" % (n, s) for s, n in hy["by_state"].items()) or "none found"))
        top = ag["algorithm_spread"][0] if ag["algorithm_spread"] else None
        L.append("- Crypto agility: %d fixed-size field(s) for keys, signatures, or tokens; %d pin(s) or embedded anchor(s); %d boot-trust item(s)%s." % (
            len(ag["fixed_size_fields"]), len(ag["pins_and_embedded_anchors"]), len(ag["boot_trust"]),
            "; most repeated algorithm in code: %s in %d files" % (top["algorithm"], top["code_files"]) if top else ""))
        L.append("")
    below = [c for c in inv["components"] if c.get("pqc_floor", {}).get("meets") is False]
    if below:
        L.append("## Components below a PQC capability floor")
        L.append("")
        for c in below[:15]:
            L.append("- %s %s (%s:%s): floor %s. %s" % (c["name"], c["version"], c["path"], c["line"], c["pqc_floor"]["floor"], c["pqc_floor"]["note"]))
        L.append("")
    ns = inv["not_scanned"]
    notes = []
    if ns["not_opened"]:
        notes.append("%d env file(s) listed, not opened" % len(ns["not_opened"]))
    if ns["vendored_dirs"]:
        notes.append("vendored code not scanned: %s" % ", ".join(ns["vendored_dirs"][:6]))
    if ns["skill_copies"]:
        notes.append(COPIES_NOTE % ", ".join(ns["skill_copies"]))
    if ns["too_large"]:
        notes.append("%d file(s) over 1 MB skipped" % len(ns["too_large"]))
    if ns["docs_skipped"]:
        notes.append("%d doc file(s) skipped (use --include-docs)" % ns["docs_skipped"])
    if not inv["tools"]["openssl"]:
        notes.append("openssl not found: certificates in the repo were not parsed")
    if notes:
        L.append("Not covered: " + "; ".join(notes) + ".")
    L.append("Static scan only: deployed certificates, runtime defaults, and what a live endpoint negotiates are not visible here.")
    return "\n".join(L)


def diff(old, new):
    o = {f["id"]: f for f in old.get("findings", [])}
    n = {f["id"]: f for f in new["findings"]}
    resolved = [o[k] for k in o if k not in n]
    added = [n[k] for k in n if k not in o]
    L = ["", "## Change since baseline", "",
         "Resolved: %d. New: %d. Remaining: %d." % (len(resolved), len(added), len(set(o) & set(n)))]
    for title, items in (("Resolved", resolved), ("New", added)):
        for f in items[:40]:
            L.append("- %s %s %s: %s %s at %s:%s" % (title, f["id"], f["status"], f["algorithm"], f["parameter"], f["path"], f["line"]))
    return "\n".join(L), {"resolved": [f["id"] for f in resolved], "new": [f["id"] for f in added]}


BASE_REFS = ("origin/HEAD", "origin/main", "origin/master", "main", "master")
GATE_LEVELS = {"P1": ("P1",), "P2": ("P1", "P2"), "P3": ("P1", "P2", "P3")}
LEVEL_WORDS = {"P1": "P1", "P2": "P1 or P2", "P3": "P1 to P3"}


def new_state(root):
    return {"files_scanned": 0, "not_opened": [], "too_large": [], "docs_skipped": 0,
            "vendored_dirs": set(), "own_output_dirs": set(), "skill_copies": set(), "cert_bundles_truncated": set(), "rule_errors": Counter(), "by_file": {},
            "triage_orphans": [], "custody_refs": {}, "key_file_refs": {}, "secrets": [],
            "owners": parse_codeowners(root)}


def find_all(root, subpaths, include_docs, skip_rel, state):
    """Scan the files under root and return (files, findings). skip_rel is the output directory
    when it sits inside root, so a run never reads its own output as source."""
    files = list_files(root, subpaths, state)
    if skip_rel:
        files = [f for f in files if not (f == skip_rel or f.startswith(skip_rel + "/"))]
    found = {}
    for rel in files:
        scan_file(root, rel, found, state, include_docs)
    dedupe(found)
    findings = list(found.values())
    # A bare "TLS endpoint here" hit adds nothing once the same file states its versions.
    stated = {f["path"] for f in findings if f["surface"] == "tls" and f["function"] == PROTO and f["rule"] != "tls-endpoint"}
    return files, [f for f in findings if not (f["rule"] == "tls-endpoint" and f["path"] in stated)]


def git_out(root, *args):
    try:
        r = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else None


def resolve_since(root, since):
    """The commit a --since run compares against, as (ref, sha, why). sha None means an empty
    baseline, where every finding counts as new, and why names the case. An explicit ref that
    does not resolve raises ValueError: a typo must not turn into a pass or a fail."""
    if not shutil.which("git") or git_out(root, "rev-parse", "--is-inside-work-tree") != "true":
        return "", None, "not a git repository"
    if git_out(root, "rev-parse", "--verify", "-q", "HEAD") is None:
        return "", None, "no commits yet"
    if since != "auto":
        sha = git_out(root, "rev-parse", "--verify", "-q", since + "^{commit}")
        if not sha:
            raise ValueError("--since %s is not a commit in this repository" % since)
        return since, sha, ""
    for ref in BASE_REFS:
        if git_out(root, "rev-parse", "--verify", "-q", ref + "^{commit}"):
            sha = git_out(root, "merge-base", "HEAD", ref)
            if sha:
                return ref, sha, ""
            # A shallow CI checkout usually stops short of the fork point.
            return ref, None, "HEAD and %s share no history in this clone (fetch with depth 0)" % ref
    return "", None, "no base branch (looked for %s)" % ", ".join(BASE_REFS)


def baseline_ids(root, sha, subpaths, include_docs, skip_rel):
    """Stable ids of the findings in the tree at sha. git archive copies that tree into a temporary
    directory outside the repository, the copy is scanned like the working tree, then removed."""
    # git archive limits itself to the current directory, so it runs from the top of the work tree
    # and archives the subtree that root is.
    top = git_out(root, "rev-parse", "--show-toplevel") or str(root)
    prefix = (git_out(root, "rev-parse", "--show-prefix") or "").rstrip("/")
    tree = sha + ":" + prefix if prefix else sha
    if git_out(root, "cat-file", "-t", tree) not in ("tree", "commit"):
        return set()  # the scanned directory did not exist at that commit
    tmp = Path(tempfile.mkdtemp(prefix="pqc-scan-baseline-"))
    try:
        with subprocess.Popen(["git", "-C", top, "archive", "--format=tar", tree],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
                # git writes relative paths only. Where this Python has the data filter, it also
                # refuses links that leave the copy, and errorlevel 0 skips those members.
                tar.errorlevel = 0
                tar.extractall(tmp, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
            proc.stdout.read()
        if proc.returncode != 0:
            raise OSError("git archive %s failed" % tree)
        _, findings = find_all(tmp, subpaths, include_docs, skip_rel, new_state(tmp))
        return {f["id"] for f in findings}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def blocking(findings, fail_on, new_ids=None):
    """Product findings at or above fail_on that triage has not accepted; with new_ids, only those."""
    return [f for f in findings if f["priority"] in GATE_LEVELS[fail_on] and f["context"] == "product"
            and f.get("disposition") != "accepted-risk" and (new_ids is None or f["id"] in new_ids)]


def since_label(since):
    if not since["commit"]:
        return "against an empty baseline: %s" % since["empty_baseline"]
    sha7 = since["commit"][:7]
    return "since %s" % sha7 if since["commit"].startswith(since["ref"]) else "since %s %s" % (since["ref"], sha7)


def since_md(since, findings):
    ids = set(since["new"])
    new = [f for f in findings if f["id"] in ids]
    L = ["", "## New %s" % since_label(since), "", "New findings: %d." % len(new)]
    for f in new[:40]:
        L.append("- %s %s %s: %s %s at %s:%s" % (f["id"], f["priority"], f["status"], f["algorithm"], f["parameter"], f["path"], f["line"]))
    return "\n".join(L)


def gate_report(block, triage_errors, leak_msg, fail_on, since, copies):
    # Only ids, paths, algorithm names, and statuses: nothing here can carry a secret value.
    L = ["%s %s:%s %s %s" % (f["id"], f["path"], f["line"], f["algorithm"], f["status"]) for f in block]
    L += ["triage error: " + e for e in triage_errors]
    if leak_msg:
        L.append(leak_msg)
    if copies:
        L.append(COPIES_NOTE % ", ".join(copies))
    n = len(block)
    L.append("pqc-scan gate: %s (%d new %s finding%s %s)" % (
        "FAIL" if n else "PASS", n, LEVEL_WORDS[fail_on], "" if n == 1 else "s", since_label(since)))
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Inventory where a repository uses cryptography (pqc-readiness).")
    ap.add_argument("root", nargs="?", default=".", help="directory to scan (default: the current one)")
    ap.add_argument("--path", action="append", default=[], help="limit to a subpath (repeatable)")
    ap.add_argument("--out", help="directory for inventory.json and inventory.csv")
    ap.add_argument("--profile", choices=("general", "nss"), default="general",
                    help="general: commercial systems. nss: National Security Systems, where CNSA parameters are requirements")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--baseline", help="an earlier inventory.json to compare against")
    ap.add_argument("--triage", help="triage.json with dispositions and hand-found items (default: OUT/triage.json when present)")
    ap.add_argument("--include-docs", action="store_true", help="also scan .md, .rst, .txt")
    ap.add_argument("--fail-on", choices=("P1", "P2", "P3"), help="exit 2 if a product finding at or above this priority exists")
    ap.add_argument("--since", metavar="REF",
                    help="compare with the tree at REF ('auto': merge base with the default branch); --fail-on then counts new findings only")
    ap.add_argument("--gate", action="store_true",
                    help="CI gate: --since auto --fail-on P1, printing only the new blocking findings and a PASS or FAIL line")
    a = ap.parse_args(argv)
    if a.gate:
        a.since = a.since or "auto"
        a.fail_on = a.fail_on or "P1"

    root = Path(a.root).resolve()
    if not root.is_dir():
        print("not a directory: %s" % root, file=sys.stderr)
        return 1
    out_dir = Path(a.out).resolve() if a.out else None
    baseline = None
    if a.baseline:
        try:
            baseline = json.loads(Path(a.baseline).read_text())
        except (OSError, ValueError) as e:
            print("cannot read baseline: %s" % e, file=sys.stderr)
            return 1

    state = new_state(root)
    subpaths = [s.strip("/") for s in a.path]
    rel_out = None
    if out_dir:
        try:
            rel_out = str(out_dir.relative_to(root))
        except ValueError:
            pass
    files, findings = find_all(root, subpaths, a.include_docs, rel_out, state)
    components = {}
    scan_components(root, files, components)
    for f in findings:
        f["advisory_action"] = advisory_action(f)
        f["priority"] = priority(f, a.profile)
        f["lines"] = sorted(f["lines"])[:12]
    default_triage = (out_dir or root / "pqc") / "triage.json"
    triage_path = Path(a.triage) if a.triage else (default_triage if default_triage.is_file() else None)
    triage_errors = []
    if triage_path:
        try:
            triage_errors = apply_triage(findings, json.loads(triage_path.read_text()), state)
        except (OSError, ValueError) as e:
            print("cannot read triage file %s: %s" % (triage_path, e), file=sys.stderr)
            return 1
        for f in findings:
            if f["rule"] == "manual":
                f["advisory_action"] = f["advisory_action"] or advisory_action(f)
                f["priority"] = f.pop("_manual_priority", None) or priority(f, a.profile)
    order = {"P1": 0, "P2": 1, "P3": 2, "P4": 3, "-": 4}
    findings.sort(key=lambda f: (order[f["priority"]], STATUS_ORDER.index(f["status"]), f["path"], f["line"]))
    comps = sorted(components.values(), key=lambda c: (c["role"], c["name"], c["path"]))

    inv = {
        "schema": SCHEMA, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "root_name": root.name, "profile": a.profile, "advisory": ADVISORY,
        "tools": {"openssl": bool(shutil.which("openssl")), "git": (root / ".git").exists()},
        "summary": None, "findings": findings, "components": comps,
        "not_scanned": {"not_opened": sorted(state["not_opened"]), "too_large": sorted(state["too_large"]),
                        "docs_skipped": state["docs_skipped"], "vendored_dirs": sorted(state["vendored_dirs"]),
                        "own_output_dirs": sorted(state["own_output_dirs"]), "skill_copies": sorted(state["skill_copies"]),
                        "cert_bundles_truncated": sorted(state["cert_bundles_truncated"]),
                        "rule_errors": dict(state["rule_errors"])},
        "triage": {"file": str(triage_path) if triage_path else "", "errors": triage_errors,
                   "orphans": sorted(state["triage_orphans"])},
    }
    inv["summary"] = summarize(findings, comps, state, a.profile)
    inv["practice_areas"] = practice_areas(findings, comps, state, files)

    text = md_summary(inv)
    if triage_errors:
        text += "\n\nTriage errors (fix triage.json and re-run):\n" + "\n".join("- " + e for e in triage_errors)
    if state["triage_orphans"]:
        text += "\n\nTriage entries whose finding is gone (resolved, or the code moved): " + ", ".join(sorted(state["triage_orphans"]))
    since = None
    if a.since:
        try:
            ref, sha, why = resolve_since(root, a.since)
            base_ids = baseline_ids(root, sha, subpaths, a.include_docs, rel_out) if sha else set()
        except (ValueError, OSError, tarfile.TarError) as e:
            print("%s: %s" % (ap.prog, e), file=sys.stderr)
            return 1
        since = {"ref": ref, "commit": sha or "", "empty_baseline": why,
                 "new": [f["id"] for f in findings if f["rule"] != "manual" and f["id"] not in base_ids]}
        inv["since"] = since
        text += "\n" + since_md(since, findings)
    if baseline:
        dtext, d = diff(baseline, inv)
        inv["baseline_diff"] = d
        text += "\n" + dtext
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "inventory.json").write_text(json.dumps(inv, indent=2) + "\n")
        cols = ["id", "priority", "status", "quantum_vulnerable", "surface", "practice", "function", "algorithm", "parameter",
                "path", "line", "occurrences", "context", "owner", "advisory_action", "confidence", "disposition",
                "triage_reason", "note"]
        with open(out_dir / "inventory.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for f in findings:
                w.writerow(f)
        ccols = ["name", "version", "ecosystem", "role", "path", "line", "pqc_floor_met", "pqc_floor", "note"]
        with open(out_dir / "components.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=ccols)
            w.writeheader()
            for c in comps:
                fl = c.get("pqc_floor") or {}
                w.writerow({"name": c["name"], "version": c["version"], "ecosystem": c["ecosystem"], "role": c["role"],
                            "path": c["path"], "line": c["line"],
                            "pqc_floor_met": "" if fl.get("meets") is None else str(fl.get("meets")).lower(),
                            "pqc_floor": fl.get("floor", ""), "note": fl.get("note") or c.get("pqc_note", "")})
        text += "\n\nWrote %s/inventory.json, inventory.csv, components.csv" % a.out
    if not a.gate:
        print(json.dumps(inv, indent=2) if a.format == "json" and not out_dir else text)
    # After the files are written, so the fresh inventory is checked along with every report,
    # plan, and saved patch that already sits beside it.
    leaks = output_leaks(out_dir, state["secrets"]) if out_dir else []
    leak_msg = ("SECRET VALUE IN OUTPUT: a key or secret from the repository was copied into " + ", ".join(
        "%s (from %s)" % (l["file"], l["source"]) for l in leaks) +
        ". Blank the value in that file (a diff that removes a hardcoded key repeats it on the removed line) and run again."
        ) if leaks else ""
    block = blocking(findings, a.fail_on, set(since["new"]) if since else None) if a.fail_on else []
    if a.gate:
        print(gate_report(block, triage_errors, leak_msg, a.fail_on, since, inv["not_scanned"]["skill_copies"]))
    elif leak_msg:
        print("\n" + leak_msg)
    if leaks:
        return 4
    if block:
        return 2
    if triage_errors:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
