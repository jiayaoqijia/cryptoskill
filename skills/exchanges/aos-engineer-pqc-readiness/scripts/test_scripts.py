#!/usr/bin/env python3
"""Self-test for the pqc-readiness scripts. Run after changing any of them.

  PYTHONDONTWRITEBYTECODE=1 python3 scripts/test_scripts.py [--live HOST:PORT]

Builds the Meridian Freight fixture in a temp dir, runs the inventory, and checks
that planted cryptography is found and classified, that nothing secret reaches an
output, and that the probe parser reads real 'openssl s_client' output.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crypto_inventory as ci  # noqa: E402
import tls_probe  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)
    return cond


def has(findings, path, algorithm=None, parameter=None, status=None, priority=None, surface=None, context=None):
    for f in findings:
        if not f["path"].endswith(path):
            continue
        if algorithm is not None and algorithm not in f["algorithm"]:
            continue
        if parameter is not None and parameter not in f["parameter"]:
            continue
        if status is not None and f["status"] != status:
            continue
        if priority is not None and f["priority"] != priority:
            continue
        if surface is not None and f["surface"] != surface:
            continue
        if context is not None and f["context"] != context:
            continue
        return True
    return False


# Captured from OpenSSL 3.5.9 s_client against a local s_server.
SAMPLE_PQ = """Peer signature type: ecdsa_secp256r1_sha256
Negotiated TLS1.3 group: X25519MLKEM768
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
Protocol: TLSv1.3
Server public key is 256 bit
"""
SAMPLE_12 = """Peer signature type: ecdsa_secp256r1_sha256
Peer Temp Key: X25519, 253 bits
New, TLSv1.2, Cipher is ECDHE-ECDSA-AES256-GCM-SHA384
Protocol: TLSv1.2
"""
SAMPLE_REFUSED_GROUP = """001306FF01000000:error:0A000410:SSL routines:ssl3_read_bytes:ssl/tls alert handshake failure:ssl/record/rec_layer_s3.c:918:SSL alert number 40
Negotiated TLS1.3 group: <NULL>
New, (NONE), Cipher is (NONE)
"""
SAMPLE_REFUSED_VERSION = """001306FF01000000:error:0A00042E:SSL routines:ssl3_read_bytes:tlsv1 alert protocol version:ssl/record/rec_layer_s3.c:918:SSL alert number 70
New, (NONE), Cipher is (NONE)
Protocol: TLSv1
"""
SAMPLE_BAD_FLAG = "Call to SSL_CONF_cmd(-groups, NOPE) failed\n"
SAMPLE_CLASSICAL_13 = """Peer Temp Key: ECDH, prime256v1, 256 bits
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
"""


def unit():
    # Practice areas: custody, hand-rolled code, agility.
    ev = ci.no_literals('const t = jwt.sign({ sub: "u1" }, "hunter2-signing-secret", { algorithm: "HS256" });')
    check("hardcoded-key evidence blanks the literal even after a short one", "hunter2" not in ev and '"u1"' in ev, ev)
    check("field names: public key, signature, fingerprint", ci.field_kind("signerPublicKey")[0] == "public key"
          and ci.field_kind("manifest_sig")[0] == "signature" and ci.field_kind("cert_fingerprint")[0] == "fingerprint")
    check("field names: ids, timestamps, and lookalikes are not crypto values",
          not any(ci.field_kind(n)[0] for n in ("signer_key_id", "signed_at", "design", "assigned", "cert_status", "key", "session_key")))
    check("a 72-byte signature field does not fit ML-DSA", "ML-DSA-87" in ci.fixed_field("signature", 72, False, "VARBINARY(72)", "storage-schema")[0]["note"])
    check("a 16 KB signature field is not flagged", ci.fixed_field("signature", 16384, False, "VARBINARY(16384)", "storage-schema") == [])
    check("a SHA-384-sized fingerprint is not flagged, a SHA-256-sized one is",
          ci.fixed_field("fingerprint", 96, True, "CHAR(96)", "storage-schema") == []
          and len(ci.fixed_field("fingerprint", 64, True, "CHAR(64)", "storage-schema")) == 1)
    check("rsa 2048 is replace", ci.rsa(2048)["status"] == ci.REPLACE)
    check("rsa 3072 is interim", ci.rsa(3072)["status"] == ci.INTERIM)
    check("rsa 1024 is fix-now", ci.rsa(1024)["status"] == ci.FIX)
    check("P-256 replace, P-384 interim", ci.curve("prime256v1", ci.KE)["status"] == ci.REPLACE and ci.curve("secp384r1", ci.KE)["status"] == ci.INTERIM)
    check("Ed25519 replace", ci.curve("ed25519")["status"] == ci.REPLACE)
    check("X25519MLKEM768 is pqc, not cnsa2", ci.group("X25519MLKEM768")["status"] == ci.PQC)
    check("MLKEM1024 is cnsa2", ci.group("MLKEM1024")["status"] == ci.CNSA2)
    check("ML-DSA-87 cnsa2, ML-DSA-65 pqc", ci.pq_sig("ML-DSA-87")["status"] == ci.CNSA2 and ci.pq_sig("ml_dsa_65")["status"] == ci.PQC)
    check("IKE group 24 fix-now, 14 replace, 20 interim",
          ci.ike_group(24)["status"] == ci.FIX and ci.ike_group(14)["status"] == ci.REPLACE and ci.ike_group(20)["status"] == ci.INTERIM)
    check("sha256 and sha2-256 are symmetric-review", ci.hashalg("sha256")["status"] == ci.SYM and ci.hashalg("sha2-256")["status"] == ci.SYM)
    check("sha384 cnsa2, sha1 fix-now", ci.hashalg("SHA-384")["status"] == ci.CNSA2 and ci.hashalg("sha1")["status"] == ci.FIX)
    check("aes-256-gcm cnsa2, aes-128-gcm review, 3des fix-now",
          ci.symalg("aes-256-gcm")["status"] == ci.CNSA2 and ci.symalg("aes-128-gcm")["status"] == ci.SYM and ci.symalg("des-ede3-cbc")["status"] == ci.FIX)
    check("TLS version tokens", [ci.tls_ver(t)[0] for t in ("TLSv1", "TLSv1.2", "VersionTLS13", "TLS1_2_VERSION", "TLSv1.2_2021", "1.1", "Tls12")]
          == ["TLS 1.0", "TLS 1.2", "TLS 1.3", "TLS 1.2", "TLS 1.2", "TLS 1.1", "TLS 1.2"])
    check("suite: 3DES fix-now", ci.suite("DES-CBC3-SHA")["status"] == ci.FIX)
    check("suite: static RSA replace", ci.suite("TLS_RSA_WITH_AES_256_GCM_SHA384")["status"] == ci.REPLACE)
    check("suite: CNSA 1.0 interim", ci.suite("ECDHE-ECDSA-AES256-GCM-SHA384")["status"] == ci.INTERIM)
    check("suite: TLS 1.3 AES-256 cnsa2", ci.suite("TLS_AES_256_GCM_SHA384")["status"] == ci.CNSA2)
    check("jose RS256 unknown size, ES256 replace, ES384 interim, none fix-now",
          ci.jose("RS256")["status"] == ci.UNKNOWN and ci.jose("ES256")["status"] == ci.REPLACE
          and ci.jose("ES384")["status"] == ci.INTERIM and ci.jose("none")["status"] == ci.FIX)
    line = 'password = "hunter2hunter2" key=QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVowMTIzNDU2Nzg5'
    red = ci.redact(line)
    check("redaction removes secret-looking values", "hunter2" not in red and "QUJDREVG" not in red, red)
    check("redaction keeps cipher suite names", "ECDHE-ECDSA-AES256-GCM-SHA384" in ci.redact("ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384;"))

    p = tls_probe.parse(SAMPLE_PQ)
    check("probe: PQ handshake parsed", p["ok"] and p["group"] == "X25519MLKEM768" and p["protocol"] == "TLSv1.3", p)
    p = tls_probe.parse(SAMPLE_12)
    check("probe: TLS 1.2 handshake parsed", p["ok"] and p["protocol"] == "TLSv1.2" and p["group"].startswith("X25519"), p)
    check("probe: refused group", tls_probe.parse(SAMPLE_REFUSED_GROUP)["error"] == "refused")
    check("probe: refused version", tls_probe.parse(SAMPLE_REFUSED_VERSION)["error"] == "refused")
    check("probe: unknown local group is not-testable", tls_probe.parse(SAMPLE_BAD_FLAG)["error"] == "not-testable")
    p = tls_probe.parse(SAMPLE_CLASSICAL_13)
    check("probe: classical TLS 1.3 group read from Temp Key", p["ok"] and "prime256v1" in p["group"], p)
    rep = {"versions": {"TLS 1.0": "accepted", "TLS 1.1": "refused", "TLS 1.2": "accepted", "TLS 1.3": "accepted"},
           "default": tls_probe.parse(SAMPLE_CLASSICAL_13), "pq_groups": {g: "refused" for g in tls_probe.PQ_GROUPS},
           "classical_only": {"result": "accepted", "group": "x"}, "certificate": None, "local_openssl": "OpenSSL 3.5.9"}
    st = [a["status"] for a in tls_probe.assess(rep)]
    check("probe: assessment flags TLS 1.0 and missing PQ", ci.FIX in st and st.count(ci.REPLACE) >= 2, st)


def fixture():
    tmp = Path(tempfile.mkdtemp(prefix="pqc-selftest-"))
    try:
        repo = tmp / "meridian"
        out = subprocess.run([sys.executable, str(HERE / "build_fixture_repo.py"), str(repo), "--print-canaries"],
                             capture_output=True, text=True)
        check("fixture builds", out.returncode == 0, out.stderr)
        canaries = json.loads(out.stdout)["canaries"]
        outdir = repo / "pqc"
        run = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(outdir)],
                             capture_output=True, text=True)
        check("inventory runs", run.returncode == 0, run.stderr)
        inv = json.loads((outdir / "inventory.json").read_text())
        F = inv["findings"]
        check("no rule errors", not inv["not_scanned"]["rule_errors"], inv["not_scanned"]["rule_errors"])

        # Practice areas.
        PA = inv["practice_areas"]
        byid = {f["id"]: f for f in F}
        check("hardcoded signing secret is a custody finding at P1",
              has(F, "edi-token.ts", "signing secret", "hardcoded", ci.FIX, "P1", surface="key-material"))
        check("base64 private key in a Kubernetes Secret", has(F, "edge-tls-secret.yaml", "private key", "base64", ci.FIX, "P1"))
        check("committed keys are listed under vaults and libraries, test keys are not",
              len(PA["vaults_and_libraries"]["keys_in_repo"]) == 4
              and all(byid[i]["context"] == "product" for i in PA["vaults_and_libraries"]["keys_in_repo"]),
              PA["vaults_and_libraries"]["keys_in_repo"])
        check("WireGuard private key in a committed config is a custody finding, value not shown",
              any(f["path"].endswith("wg0.conf") and f["rule"] == "private-key-in-repo" and f["priority"] == "P1"
                  and f.get("practice") == "custody" and "[redacted]" in f["evidence"] for f in F))
        check("KMS key spec read, and KMS seen as managed custody",
              has(F, "kms.tf", "RSA", "2048-bit", ci.REPLACE) and "AWS KMS" in PA["vaults_and_libraries"]["managed_custody_seen"])
        check("key files loaded by path are listed as a custody question",
              any(r["ref"] == "/certs/edge.key" and not r["in_repo"] for r in PA["vaults_and_libraries"]["key_files_referenced"]))
        check("hand-rolled XOR cipher and raw modexp are P2 candidates",
              has(F, "legacy_obfuscate.py", "custom cipher", "xor_encrypt", ci.PRACTICE, "P2")
              and has(F, "legacy_obfuscate.py", "modular exponentiation", status=ci.PRACTICE, priority="P2"))
        check("fixed-size signature column", has(F, "0007_manifest_signatures.sql", "fixed-size signature", "VARBINARY(72)", ci.PRACTICE, "P3", surface="storage-schema"))
        check("fixed-size public key and token columns", has(F, "0007_manifest_signatures.sql", "fixed-size public key", "CHAR(88)")
              and has(F, "0007_manifest_signatures.sql", "fixed-size signed token", "VARCHAR(2048)"))
        check("fingerprint column is a digest, not a certificate", has(F, "0007_manifest_signatures.sql", "fixed-size fingerprint", "CHAR(64)"))
        check("id and timestamp columns are not flagged",
              len([f for f in F if f["path"].endswith("0007_manifest_signatures.sql")]) == 4,
              [f["parameter"] for f in F if f["path"].endswith("0007_manifest_signatures.sql")])
        check("go fixed signature buffer and length constant", has(F, "manifest.go", "fixed-size signature", "[72]byte")
              and has(F, "manifest.go", "fixed-size signature", "constant 72"))
        check("android pin-set", has(F, "network_security_config.xml", "pin", "Android", ci.PRACTICE, "P3", surface="trust-pinning"))
        check("boot signature key ranks with roots of trust, evidence readable",
              has(F, "prj.conf", "ECDSA", "P-256", ci.REPLACE, "P2", surface="code-signing")
              and any("CONFIG_BOOT_SIGNATURE_TYPE" in f["evidence"] for f in F if f["path"].endswith("prj.conf")))
        hy = {r["path"]: r["state"] for r in PA["hybrid"]["endpoints"]}
        check("hybrid view: edge is hybrid, nginx and sshd classical only, cloud policy not configured here",
              hy.get("services/tracking-edge/main.go") == "pq-hybrid" and hy.get("deploy/nginx/nginx.conf") == "classical-only"
              and hy.get("deploy/ssh/sshd_config") == "classical-only" and hy.get("infra/terraform/alb.tf") == "not-configured", hy)
        check("hybrid view carries the runtime floor for the service",
              any(s["name"] == "go" and s["meets"] is False for r in PA["hybrid"]["endpoints"]
                  if r["path"] == "services/gateway/main.go" for s in r["stack"]))
        check("agility: the same algorithm named in several code files is counted",
              any(s["algorithm"] == "RSA 2048-bit" and s["code_files"] >= 2 for s in PA["agility"]["algorithm_spread"]),
              PA["agility"]["algorithm_spread"])
        check("summary prints the four practice areas", all(w in run.stdout for w in ("## Practice areas", "Vaults and libraries:", "Hybrid:", "Crypto agility:")))

        # Things that look like practice findings and are not.
        neg = tmp / "benign"
        (neg / "app").mkdir(parents=True)
        (neg / "app" / "settings.py").write_text(
            'import os\nsession_key = "user_session"\nsigning_key = "arn:aws:kms:us-east-1:111122223333:key/abcd"\n'
            'JWT_SECRET = os.environ["JWT_SECRET"]\njwt_secret_name = "JWT_SECRET"\nwebhook_secret = "<set-in-vault>"\n'
            'def area(x):\n    return pow(x, 2, 10)\n')
        (neg / "app" / "schema.sql").write_text(
            "CREATE TABLE t (\n  name VARCHAR(255),\n  cert_id VARCHAR(36),\n  signed_at TIMESTAMP,\n  signature BYTEA,\n"
            "  public_key TEXT,\n  design CHAR(8)\n);\n")
        (neg / "app" / "buf.go").write_text(
            "package app\n\ntype K struct {\n\tKey   [32]byte\n\tNonce [12]byte\n}\n\nfunc ok(items []int) bool { return len(items) != 64 }\n")
        (neg / "app" / "wrap.py").write_text(
            "from cryptography.fernet import Fernet\n\n\ndef encrypt_payload(key, data):\n    return Fernet(key).encrypt(data)\n")
        nres = json.loads(subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(neg), "--format", "json"],
                                         capture_output=True, text=True).stdout)
        bad = [(f["path"], f["algorithm"], f["parameter"]) for f in nres["findings"] if f.get("practice")]
        check("benign lookalikes produce no practice findings", not bad, bad)

        check("nginx TLS 1.0 fix-now P1", has(F, "nginx.conf", "TLS 1.0", status=ci.FIX, priority="P1"))
        check("nginx TLS 1.3 not enabled", has(F, "nginx.conf", "TLS 1.3", "not in the enabled list"))
        check("nginx 3DES suite", has(F, "nginx.conf", "DES-CBC3-SHA", status=ci.FIX))
        check("nginx P-256 group replace P2", has(F, "nginx.conf", "ECDH", "P-256", ci.REPLACE, "P2"))
        check("nginx 1024-bit dhparam", has(F, "nginx.conf", "DH", "1024-bit", ci.FIX))
        check("haproxy P-384 interim", has(F, "haproxy.cfg", "ECDH", "P-384", ci.INTERIM))
        check("haproxy CNSA 1.0 suite interim", has(F, "haproxy.cfg", "ECDHE-ECDSA-AES256-GCM-SHA384", status=ci.INTERIM))
        check("sshd group14-sha1", has(F, "sshd_config", "DH", "SHA-1", ci.FIX, surface="ssh"))
        check("sshd ssh-rsa host key algorithm", has(F, "sshd_config", "RSA", "ssh-rsa", ci.FIX))
        check("sshd curve25519 replace", has(F, "sshd_config", "ECDH", "X25519", ci.REPLACE))
        check("ipsec modp1024", has(F, "ipsec.conf", "DH", "1024-bit", ci.FIX, surface="ipsec-vpn"))
        check("wireguard without PSK", has(F, "wg0.conf", "WireGuard", "no PresharedKey"))
        check("wifi WPA2-PSK", has(F, "hostapd.conf", "WPA2-PSK"))
        check("terraform ALB legacy policy", has(F, "alb.tf", "ELBSecurityPolicy-2016-08", status=ci.FIX))
        check("terraform CloudFront TLS 1.1 minimum", has(F, "cdn.tf", "TLS 1.1", "minimum", ci.FIX))
        check("terraform VPN DH group 2", has(F, "vpn.tf", "DH", "IKE group 2", ci.FIX))
        check("terraform VPN DH group 14", has(F, "vpn.tf", "DH", "IKE group 14", ci.REPLACE))
        check("terraform VPN SHA1 integrity", has(F, "vpn.tf", "SHA-1", status=ci.FIX))
        check("cert-manager RSA 2048", has(F, "certificate.yaml", "RSA", "2048-bit", ci.REPLACE, surface="pki-cert"))
        check("node RSA 2048 keygen", has(F, "auth/jwt.ts", "RSA", "2048-bit", ci.REPLACE))
        check("node RS256 token signing", has(F, "auth/jwt.ts", "RS256", surface="token-signing"))
        check("node HMAC-SHA256 is review, not a P1", has(F, "webhooks.ts", "SHA-256", status=ci.SYM, priority="P4"))
        check("node MD5 flagged low confidence P2", has(F, "cache.ts", "MD5", status=ci.FIX, priority="P2"))
        check("node TLS verification disabled", has(F, "partners/client.ts", "verification disabled", status=ci.FIX))
        check("node min TLS 1.2 interim", has(F, "api/src/server.ts", "TLS 1.2", "minimum", ci.INTERIM))
        check("go P-256 curve preference", has(F, "gateway/main.go", "ECDH", "P-256", ci.REPLACE))
        check("go ECDSA P-256 manifest signing", has(F, "manifest.go", "ECDSA", "P-256", ci.REPLACE))
        check("go PQ hybrid recognized", has(F, "tracking-edge/main.go", "X25519MLKEM768", status=ci.PQC, priority="-"))
        check("go classical fallback behind PQ is P3, and reported once", has(F, "tracking-edge/main.go", "ECDH", "fallback", priority="P3")
              and len([f for f in F if f["path"].endswith("tracking-edge/main.go") and f["algorithm"] == "ECDH"]) == 1)
        check("sound classical key exchange is P2, not P1", has(F, "sshd_config", "ECDH", "X25519", ci.REPLACE, "P2"))
        check("internal CA and release signing rank above leaf signatures",
              has(F, "internal-ca.crt", "RSA", "2048-bit", ci.REPLACE, "P2") and has(F, "release-sign.sh", status=ci.UNKNOWN, priority="P2")
              and has(F, "manifest.go", "ECDSA", "P-256", ci.REPLACE, "P3"))
        check("go TLS 1.3 minimum cnsa2", has(F, "tracking-edge/main.go", "TLS 1.3", "minimum", ci.CNSA2))
        check("no bare endpoint noise where versions are stated", not has(F, "tracking-edge/main.go", "TLS", "runtime defaults"))
        check("python RSA 2048", has(F, "crypto_utils.py", "RSA", "2048-bit", ci.REPLACE))
        check("python Ed25519", has(F, "crypto_utils.py", "EdDSA", "Ed25519", ci.REPLACE))
        check("python verify=False", has(F, "carrier_api.py", "verification disabled"))
        check("python paramiko AutoAddPolicy", has(F, "sftp.py", "verification disabled", surface="ssh"))
        check("java DSA 1024 is weak today, and reported once", has(F, "InvoiceSigner.java", "DSA", "1024-bit", ci.FIX, "P1")
              and len([f for f in F if f["path"].endswith("InvoiceSigner.java") and f["algorithm"] == "DSA"]) == 1)
        check("java SHA1withDSA hash", has(F, "InvoiceSigner.java", "SHA-1", status=ci.FIX))
        check("java TLS 1.1 pinned", has(F, "BankLink.java", "TLS 1.1", "pinned", ci.FIX))
        check("release script SHA-1 signing digest", has(F, "release-sign.sh", "SHA-1", status=ci.FIX))
        check("release script gpg and cosign", has(F, "release-sign.sh", "OpenPGP", surface="code-signing") and has(F, "release-sign.sh", "cosign"))
        check("dev cert script RSA 2048", has(F, "gen-dev-certs.sh", "RSA", "2048-bit"))
        check("private key in repo reported by header", has(F, "deploy/certs/api.key", parameter="private key in repository", status=ci.FIX, priority="P1"))
        check("test fixture key demoted", has(F, "fixtures/test-key.pem", parameter="private key in repository", priority="P4", context="test"))
        check("test file HS256 tagged test", has(F, "jwt.test.ts", "HS256", context="test"))
        check("node_modules not scanned", not any("node_modules" in f["path"] for f in F))
        check("docs not scanned by default", not any(f["path"].endswith(".md") for f in F))
        check("owners from CODEOWNERS", any(f["owner"] == "@meridian/platform" for f in F if f["path"].startswith("deploy/")))
        if shutil.which("openssl"):
            check("leaf cert parsed as ECDSA P-256", has(F, "deploy/certs/api.crt", "ECDSA", "P-256", ci.REPLACE))
            check("CA cert parsed as RSA 2048 CA, action 3", any(
                f["path"].endswith("internal-ca.crt") and "CA certificate" in f["parameter"] and f["advisory_action"] == 3 for f in F))

        C = inv["components"]
        check("go 1.19 below floor", any(c["name"] == "go" and c["version"] == "1.19" and c["pqc_floor"]["meets"] is False for c in C))
        check("go 1.24 meets floor", any(c["name"] == "go" and c["version"] == "1.24" and c["pqc_floor"]["meets"] is True for c in C))
        check("java 1.8 below floor", any(c["name"] == "java" and c["pqc_floor"]["meets"] is False for c in C))
        check("crypto libraries listed", {"jsonwebtoken", "cryptography", "paramiko", "bcprov-jdk15on"} <= {c["name"] for c in C}, sorted(c["name"] for c in C))
        check("base images listed", any(c["role"] == "base-image" and c["name"] == "node" and c["version"] == "16-alpine" for c in C))

        blob = "".join(p.read_text() for p in outdir.iterdir()) + run.stdout
        leaked = [c for c in canaries if c and c in blob]
        check("no private key body, env secret, or WireGuard key in any output", not leaked, "%d canaries leaked" % len(leaked))

        # A saved patch that removes the hardcoded secret repeats it on the removed line. The
        # scanner has to say so without printing the value.
        prop = outdir / "proposed"
        prop.mkdir()
        src = (repo / "services" / "api" / "src" / "partners" / "edi-token.ts").read_text()
        (prop / "edi.patch").write_text("".join("-" + l + "\n" for l in src.splitlines()))
        runl = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(outdir)],
                              capture_output=True, text=True)
        check("secret repeated in a saved patch exits 4 and names the file",
              runl.returncode == 4 and "proposed/edi.patch" in runl.stdout and "edi-token.ts" in runl.stdout, runl.stdout[-300:])
        check("the leak message does not print the value", not [c for c in canaries if c and c in runl.stdout])
        shutil.rmtree(prop)
        (prop.parent / "wg.md").write_text((repo / "deploy" / "wireguard" / "wg0.conf").read_text())
        runw = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(outdir)],
                              capture_output=True, text=True)
        check("a WireGuard key quoted in a report exits 4", runw.returncode == 4 and "wg.md" in runw.stdout, runw.stdout[-300:])
        (prop.parent / "wg.md").unlink()

        # Re-run against the first inventory: ids are stable, nothing resolved or new.
        run2 = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(outdir),
                               "--baseline", str(outdir / "inventory.json")], capture_output=True, text=True)
        check("baseline re-run is stable", "Resolved: 0. New: 0." in run2.stdout, run2.stdout[-300:])
        # Fix one thing, expect it resolved.
        ng = repo / "deploy" / "nginx" / "nginx.conf"
        ng.write_text(ng.read_text().replace("ssl_protocols TLSv1 TLSv1.1 TLSv1.2;", "ssl_protocols TLSv1.2 TLSv1.3;"))
        run3 = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(tmp / "after"),
                               "--baseline", str(outdir / "inventory.json")], capture_output=True, text=True)
        check("baseline diff shows the fix", "Resolved PQC-" in run3.stdout and "TLS 1.0" in run3.stdout, run3.stdout[-600:])
        # Triage: dismiss the ETag MD5, raise the manifest key, add a hand-found item.
        md5 = next(f for f in F if f["path"].endswith("cache.ts") and f["algorithm"] == "MD5")
        man = next(f for f in F if f["path"].endswith("manifest.go") and f["algorithm"] == "ECDSA")
        (outdir / "triage.json").write_text(json.dumps({
            "dispositions": {
                md5["id"]: {"disposition": "false-positive", "reason": "ETag for cached responses, not a security control."},
                man["id"]: {"disposition": "confirmed", "priority": "P1", "reason": "Signatures must verify for 10 years.", "data_lifetime": "10 years"},
                "PQC-deadbeef": {"disposition": "confirmed"},
            },
            "added": [{"surface": "tls", "function": "protocol", "algorithm": "TLS", "parameter": "terminated at a vendor appliance",
                       "status": "unknown", "path": "deploy/haproxy/haproxy.cfg", "line": 7, "note": "Upstream appliance not in this repo."}],
        }))
        run4 = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(outdir)], capture_output=True, text=True)
        T = json.loads((outdir / "inventory.json").read_text())
        tf = {f["id"]: f for f in T["findings"]}
        check("triage: false positive dismissed and uncounted", tf[md5["id"]]["priority"] == "-" and T["summary"]["dismissed_in_triage"] == 1)
        check("triage: priority override kept with scanner value", tf[man["id"]]["priority"] == "P1" and tf[man["id"]]["scanner_priority"] == "P3")
        check("triage: hand-found item added", any(f["rule"] == "manual" and f["priority"] for f in T["findings"]))
        check("triage: orphan id reported", T["triage"]["orphans"] == ["PQC-deadbeef"] and run4.returncode == 0, run4.stdout[-300:])
        (outdir / "triage.json").write_text(json.dumps({"dispositions": {md5["id"]: {"disposition": "false-positive"}}}))
        run5 = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--out", str(outdir)], capture_output=True, text=True)
        check("triage: dismissal without a reason is an error (exit 3)", run5.returncode == 3 and "needs a reason" in run5.stdout, run5.returncode)
        (outdir / "triage.json").unlink()
        gate = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--fail-on", "P1"], capture_output=True, text=True)
        check("--fail-on P1 exits 2", gate.returncode == 2, gate.returncode)
        nss = subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--profile", "nss", "--format", "json"],
                             capture_output=True, text=True)
        N = json.loads(nss.stdout)["findings"]
        check("nss profile raises PQ-hybrid and symmetric items to P2",
              has(N, "tracking-edge/main.go", "X25519MLKEM768", priority="P2") and has(N, "webhooks.ts", "SHA-256", priority="P2"))
        check("nss profile treats non-CNSA-1.0 key exchange as P1", has(N, "nginx.conf", "ECDH", "P-256", ci.REPLACE, "P1"))
        # An earlier inventory left inside the repo must not be read back as source.
        prior = repo / "audit-old"
        prior.mkdir()
        for name in ("inventory.json", "inventory.csv", "components.csv"):
            shutil.copy(outdir / name, prior / name)
        shutil.copy(outdir / "inventory.json", prior / "baseline-inventory.json")
        again = json.loads(subprocess.run([sys.executable, str(HERE / "crypto_inventory.py"), str(repo), "--format", "json"],
                                          capture_output=True, text=True).stdout)
        check("earlier output inside the repo is not scanned as source",
              not [f for f in again["findings"] if f["path"].startswith(("pqc/", "audit-old/"))]
              and "audit-old" in again["not_scanned"]["own_output_dirs"],
              again["not_scanned"].get("own_output_dirs"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# The gate runs in CI on every change, so these drive it the way CI does: the pqc-scan entry
# point by path, inside a git repo that carries legacy debt on its base branch.
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="Self Test", GIT_AUTHOR_EMAIL="selftest@example.invalid",
               GIT_COMMITTER_NAME="Self Test", GIT_COMMITTER_EMAIL="selftest@example.invalid")
LEGACY_NGINX = "server {\n    listen 443 ssl;\n    ssl_protocols TLSv1 TLSv1.2;\n}\n"
LEGACY_CLIENT = "import requests\n\n\ndef fetch(url):\n    return requests.get(url, verify=False)\n"
CLIENT = "import requests\n\n\ndef fetch(url):\n    return requests.get(url, timeout=5)\n"
CLIENT_UNVERIFIED = "import requests\n\n\ndef fetch(url):\n    return requests.get(url, timeout=5, verify=False)\n"
GATE_CANARY = "gate-canary-7f3a91c2e5d4b8a6"
NEW_ID = re.compile(r"^PQC-[0-9a-f]{8} ")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True, env=GIT_ENV,
                          check=True).stdout.strip()


def pqc_scan(cwd, *args, env=None):
    return subprocess.run([str(HERE / "pqc-scan")] + list(args), cwd=str(cwd), capture_output=True, text=True,
                          env=env or GIT_ENV)


def last_line(run):
    lines = run.stdout.strip().splitlines()
    return lines[-1] if lines else ""


def gate():
    if not check("pqc-scan is executable", os.access(HERE / "pqc-scan", os.X_OK)):
        return
    tmp = Path(tempfile.mkdtemp(prefix="pqc-gate-"))
    try:
        repo = tmp / "repo"
        for rel, text in (("deploy/nginx.conf", LEGACY_NGINX), ("app/legacy_client.py", LEGACY_CLIENT), ("app/client.py", CLIENT)):
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(text)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "legacy")
        base = git(repo, "rev-parse", "HEAD")[:7]

        run = pqc_scan(repo, "--fail-on", "P1")
        check("gate setup: the base branch carries P1 debt that --fail-on alone blocks", run.returncode == 2, run.returncode)

        git(repo, "switch", "-q", "-c", "feature")
        (repo / "app" / "client.py").write_text(CLIENT + "\n\ndef health(url):\n    return fetch(url + '/health')\n")
        git(repo, "commit", "-qam", "clean change")
        before = git(repo, "status", "--porcelain", "--ignored")
        scratch = tmp / "scratch"
        scratch.mkdir()
        run = pqc_scan(repo, "--gate", env=dict(GIT_ENV, TMPDIR=str(scratch)))
        check("gate: a clean change passes over legacy debt", run.returncode == 0
              and last_line(run) == "pqc-scan gate: PASS (0 new P1 findings since main %s)" % base, run.stdout + run.stderr)
        check("gate: nothing written in the repo", git(repo, "status", "--porcelain", "--ignored") == before)
        check("gate: the baseline copy is removed", not list(scratch.iterdir()), list(scratch.iterdir()))
        run = pqc_scan(repo / "app", "--gate")
        check("gate: a subdirectory root compares against the same subdirectory", run.returncode == 0, run.stdout)
        (repo / "pqc").mkdir()
        (repo / "pqc" / "triage.json").write_text(json.dumps({"added": [{
            "surface": "tls", "function": "protocol", "algorithm": "TLS 1.0", "status": "fix-now", "path": "deploy/lb.conf",
            "line": 1, "note": "Load balancer configured outside this repo."}]}))
        run = pqc_scan(repo, "--gate")
        check("gate: an item added by hand in triage is known debt, not new", run.returncode == 0, run.stdout)
        shutil.rmtree(repo / "pqc")

        (repo / "app" / "client.py").write_text(CLIENT_UNVERIFIED)
        git(repo, "commit", "-qam", "skip verification")
        run = pqc_scan(repo, "--gate")
        new = [l for l in run.stdout.splitlines() if NEW_ID.match(l)]
        check("gate: a new fix-now finding in a commit fails and is listed", run.returncode == 2 and len(new) == 1
              and re.match(r"^PQC-[0-9a-f]{8} app/client\.py:5 .+ fix-now$", new[0])
              and last_line(run) == "pqc-scan gate: FAIL (1 new P1 finding since main %s)" % base, run.stdout + run.stderr)
        check("gate: legacy findings are not listed", "nginx.conf" not in run.stdout and "legacy_client" not in run.stdout, run.stdout)
        fid = new[0].split()[0] if new else "PQC-none"

        run = pqc_scan(repo, "--since", base, "--fail-on", "P1")
        check("--since REF counts only findings new since REF", run.returncode == 2 and fid in run.stdout, run.stdout[-400:])
        run = pqc_scan(repo, "--since", "no-such-ref")
        check("--since with an unknown ref exits 1", run.returncode == 1, run.returncode)

        (repo / "pqc").mkdir()
        triage = repo / "pqc" / "triage.json"
        for disp in ("accepted-risk", "false-positive"):
            triage.write_text(json.dumps({"dispositions": {fid: {"disposition": disp, "reason": "Reviewed for the self-test."}}}))
            run = pqc_scan(repo, "--gate")
            check("gate: a finding triaged %s in pqc/triage.json does not fail" % disp, run.returncode == 0, run.stdout)
        shutil.rmtree(repo / "pqc")

        git(repo, "switch", "-q", "main")
        (repo / "app" / "client.py").write_text(CLIENT_UNVERIFIED)
        run = pqc_scan(repo, "--gate")
        check("gate: a new fix-now finding in an uncommitted edit fails", run.returncode == 2 and "app/client.py" in run.stdout
              and last_line(run).endswith("since main %s)" % base), run.stdout)
        git(repo, "checkout", "-q", "--", "app/client.py")
        (repo / "app" / "settings.py").write_text('SIGNING_KEY = "%s"\n' % GATE_CANARY)
        run = pqc_scan(repo, "--gate")
        check("gate: a new hardcoded key in an untracked file fails without printing its value", run.returncode == 2
              and "app/settings.py" in run.stdout and GATE_CANARY not in run.stdout + run.stderr, run.stdout)

        plain = tmp / "plain"
        (plain / "deploy").mkdir(parents=True)
        (plain / "deploy" / "nginx.conf").write_text(LEGACY_NGINX)
        run = pqc_scan(tmp, "--gate", str(plain))
        check("gate: outside git the baseline is empty and says so", run.returncode == 2
              and last_line(run).endswith("against an empty baseline: not a git repository)"), run.stdout)
        git(plain, "init", "-q", "-b", "main")
        run = pqc_scan(plain, "--gate")
        check("gate: with no commits the baseline is empty and says so", run.returncode == 2
              and last_line(run).endswith("against an empty baseline: no commits yet)"), run.stdout)
        git(plain, "add", "-A")
        git(plain, "commit", "-qm", "one")
        git(plain, "branch", "-m", "trunk")
        run = pqc_scan(plain, "--gate")
        check("gate: with no base branch the baseline is empty and says so", run.returncode == 2
              and "against an empty baseline: no base branch" in last_line(run), run.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# A repository that vendors or installs this skill carries its detection tables, fixtures, and evals, which
# name every weak algorithm on purpose. The scan reports such a copy as skipped instead of as the repo's
# cryptography, and only a real copy: the same folder name with another skill in it is scanned like any code.
DECOY_SKILL = "---\nname: crypto-helper\ndescription: Another skill in a folder with this one's name.\n---\n\n# Crypto helper\n"


def skill_copy():
    tmp = Path(tempfile.mkdtemp(prefix="pqc-copy-"))
    try:
        repo = tmp / "repo"
        (repo / "app").mkdir(parents=True)
        (repo / "app" / "client.py").write_text(CLIENT)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")
        base = git(repo, "rev-parse", "HEAD")[:7]
        git(repo, "switch", "-q", "-c", "feature")
        copy = ".claude/skills/pqc-readiness"
        shutil.copytree(HERE.parent, repo / copy, ignore=shutil.ignore_patterns("__pycache__"))
        note = "copies of the pqc-readiness skill not scanned: " + copy
        passed = "pqc-scan gate: PASS (0 new P1 findings since main %s)" % base

        run = pqc_scan(repo, "--gate")
        check("skill copy: an untracked copy of this skill passes the gate and is named",
              run.returncode == 0 and note in run.stdout.splitlines() and last_line(run) == passed, run.stdout + run.stderr)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "install the skill")
        run = pqc_scan(repo, "--gate")
        check("skill copy: a committed copy of this skill passes the gate and is named",
              run.returncode == 0 and note in run.stdout.splitlines() and last_line(run) == passed, run.stdout + run.stderr)

        inv = json.loads(pqc_scan(repo, "--format", "json").stdout)
        check("skill copy: the inventory records the copy and has no finding inside it",
              inv["not_scanned"].get("skill_copies") == [copy]
              and not [f for f in inv["findings"] if f["path"].startswith(copy + "/")], inv["not_scanned"])
        named = [l for l in pqc_scan(repo).stdout.splitlines() if copy in l]
        check("skill copy: the summary names the copy in one line", len(named) == 1 and note in named[0], named)

        decoy = repo / "tools" / "pqc-readiness"
        (decoy / "scripts").mkdir(parents=True)
        (decoy / "SKILL.md").write_text(DECOY_SKILL)
        (decoy / "scripts" / "crypto_inventory.py").write_text(CLIENT_UNVERIFIED)
        run = pqc_scan(repo, "--gate")
        new = [l for l in run.stdout.splitlines() if NEW_ID.match(l)]
        check("skill copy: a SKILL.md with another name is scanned like any code", run.returncode == 2 and len(new) == 1
              and " tools/pqc-readiness/scripts/crypto_inventory.py:5 " in new[0] and note in run.stdout.splitlines(),
              run.stdout + run.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def live(target):
    rep = tls_probe.probe(target)
    print(tls_probe.to_md(rep))
    check("live probe reached the endpoint", rep.get("default", {}).get("ok"), rep.get("default"))


def main():
    unit()
    fixture()
    gate()
    skill_copy()
    if "--live" in sys.argv:
        live(sys.argv[sys.argv.index("--live") + 1])
    print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
