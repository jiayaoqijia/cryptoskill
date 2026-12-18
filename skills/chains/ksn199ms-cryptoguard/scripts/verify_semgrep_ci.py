#!/usr/bin/env python3
"""CI verifier executing real Semgrep CLI against CryptoGuard's safe and unsafe fixtures (N6-N8).

Fails non-zero if `semgrep` is unavailable, rules fail validation, any required
unsafe detection is missed, or any safe fixture triggers a false positive.
Never prints raw synthetic secrets.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _common import REPO_ROOT


_UNSAFE_SAMPLES: dict[str, tuple[str, str]] = {
    "py_vuln.py": (
        "import hashlib, random, requests\n"
        "from Crypto.Cipher import AES\n"
        "static_iv = b'1234567890abcdef'\n"
        "AES.new(key, AES.MODE_ECB)\n"
        "requests.get(url, verify=False)\n"
        "tok = str(random.random())\n"
        "pwd_h = hashlib.sha256(password.encode()).hexdigest()\n",
        "cses.python.ecb-mode",
    ),
    "js_vuln.js": (
        "const crypto = require('crypto');\n"
        "const jwt = require('jsonwebtoken');\n"
        "const bcrypt = require('bcrypt');\n"
        "const jwtSecret = 'FAKE_SEMGREP_JS_123';\n"
        "crypto.createCipheriv('des-ede3-cbc', key, iv);\n"
        "crypto.createHash('md5').update(data).digest('hex');\n"
        "crypto.createHash('sha256').update(password).digest('hex');\n"
        "bcrypt.genSalt(4);\n"
        "jwt.verify(tok, k, { algorithms: ['none'] });\n"
        "process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';\n",
        "cses.javascript.deprecated-createcipher",
    ),
    "java_vuln.java": (
        "import java.util.Random;\n"
        "import javax.crypto.Cipher;\n"
        "public class V {\n"
        "  Cipher c = Cipher.getInstance(\"AES/ECB/PKCS5Padding\");\n"
        "  int r = new Random().nextInt();\n"
        "}\n",
        "cses.java.aes-default-or-ecb",
    ),
    "go_vuln.go": (
        "package p\n"
        "import \"math/rand\"\n"
        "func f() int { return rand.Intn(100) }\n",
        "cses.go.insecure-math-rand",
    ),
    "ssh_vuln.conf": (
        "KexAlgorithms diffie-hellman-group1-sha1,diffie-hellman-group14-sha1\n"
        "ssl_protocols TLSv1.0 TLSv1.1;\n",
        "cses.ssh.weak-kex-or-cipher",
    ),
}

_SAFE_SAMPLES: dict[str, str] = {
    "py_safe.py": (
        "import hashlib, secrets\n"
        "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
        "# Comments mentioning ssl_protocols TLSv1.0 or verify=False must be ignored\n"
        "digest = hashlib.md5(data, usedforsecurity=False).hexdigest()\n"
        "nonce = secrets.token_bytes(12)\n"
        "ct = AESGCM(key).encrypt(nonce, plaintext, None)\n"
    ),
    "js_safe.js": (
        "const crypto = require('crypto');\n"
        "// Old comment: TLSv1.0 and rejectUnauthorized: false\n"
        "const retryDelay = Math.random() * jitterMs;\n"
        "const obj = { rand() { return 42; } };\n"
        "obj.rand();\n"
        "const p = process.env.PUBLIC_KEY_PATH || './keys/public.pem';\n"
        "const k = process.env.TOKEN_STORAGE_KEY || 'auth_user';\n"
        "const u = process.env.KEYCLOAK_URL || 'http://localhost:8080';\n"
        "const header = Buffer.alloc(16, 0);\n"
        "const iv = crypto.randomBytes(12);\n"
        "const c = crypto.createCipheriv('aes-256-gcm', key32, iv);\n"
    ),
    "httpd_safe.conf": (
        "# Legacy: ssl_protocols TLSv1.0;\n"
        "SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1\n"
        "SSLCipherSuite ECDHE-ECDSA-AES256-GCM-SHA384:HIGH:!aNULL:!MD5:!RC4:!3DES\n"
        "KexAlgorithms curve25519-sha256,sntrup761x25519-sha512@openssh.com\n"
    ),
}


def run_semgrep_ci_gate(rules_dir: Path) -> int:
    semgrep_bin = shutil.which("semgrep")
    if not semgrep_bin:
        print("FAIL [N8]: `semgrep` binary not found in PATH; CI must not silently skip Semgrep validation.", file=sys.stderr)
        return 2

    env = dict(os.environ)
    env["SEMGREP_SEND_METRICS"] = "off"

    val_proc = subprocess.run([semgrep_bin, "--validate", "--config", str(rules_dir)], env=env, capture_output=True, text=True)
    if val_proc.returncode != 0:
        detail = (val_proc.stderr or "") + ("\n" + val_proc.stdout if val_proc.stdout else "")
        print(f"FAIL [N8]: semgrep --validate failed (exit={val_proc.returncode}): {detail.strip()}", file=sys.stderr)
        return val_proc.returncode

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        unsafe_dir = tmp_path / "unsafe"
        safe_dir = tmp_path / "safe"
        unsafe_dir.mkdir()
        safe_dir.mkdir()

        for fname, (content, _) in _UNSAFE_SAMPLES.items():
            (unsafe_dir / fname).write_text(content, encoding="utf-8")
        for fname, content in _SAFE_SAMPLES.items():
            (safe_dir / fname).write_text(content, encoding="utf-8")

        def _scan(target: Path) -> dict:
            proc = subprocess.run(
                [semgrep_bin, "scan", "--no-git-ignore", "--config", str(rules_dir), "--json", "--quiet", str(target)],
                env=env,
                capture_output=True,
                text=True,
            )
            if proc.returncode not in (0, 1):
                detail = proc.stderr or proc.stdout
                raise RuntimeError(f"semgrep scan failed on {target.name} (exit={proc.returncode}): {detail}")
            data = json.loads(proc.stdout)
            if data.get("errors"):
                raise RuntimeError(f"semgrep reported execution errors on {target.name}: {data['errors']}")
            return data

        unsafe_data = _scan(unsafe_dir)
        safe_data = _scan(safe_dir)

    unsafe_hits = {(Path(r["path"]).name, r["check_id"]) for r in unsafe_data.get("results", [])}
    missing = []
    for fname, (_, expected_rule) in _UNSAFE_SAMPLES.items():
        if not any(f == fname and cid.endswith(expected_rule) for f, cid in unsafe_hits):
            missing.append(f"{fname} -> expected {expected_rule}")

    safe_fps = [(Path(r["path"]).name, r["check_id"], r.get("start", {}).get("line")) for r in safe_data.get("results", [])]

    if missing or safe_fps:
        if missing:
            print("FAIL [N8]: Missed required Semgrep detections: " + ", ".join(missing), file=sys.stderr)
        if safe_fps:
            print(f"FAIL [N8]: Unexpected Semgrep false positives on safe fixtures: {safe_fps}", file=sys.stderr)
        return 1

    print(
        f"SEMGREP CI PASSED: validated rules/, detected {len(unsafe_data.get('results', []))} unsafe matches across "
        f"{len(_UNSAFE_SAMPLES)} unsafe fixtures, and produced 0 false positives across {len(_SAFE_SAMPLES)} safe fixtures."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enforce Semgrep rule validation on safe and unsafe fixtures.")
    parser.add_argument("--rules", type=Path, default=REPO_ROOT / "rules", help="Semgrep rules directory.")
    args = parser.parse_args(argv)
    try:
        return run_semgrep_ci_gate(args.rules)
    except Exception as exc:
        print(f"FAIL [N8]: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
