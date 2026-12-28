"""Comprehensive regression & adversarial verification tests for Findings 1-7."""

from __future__ import annotations

import datetime as _dt
import io
import json
import socket
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import crypto_classifier  # noqa: E402
import cryptoguard  # noqa: E402
import evidence_masker  # noqa: E402
import generate_cbom  # noqa: E402
import generate_risk_report  # noqa: E402
import normalize_findings  # noqa: E402
import redact_sensitive_output  # noqa: E402
import scanner_engine  # noqa: E402
import tls_scanner  # noqa: E402
import validate_scope  # noqa: E402


class TestHardeningAuditRegressions(unittest.TestCase):
    def setUp(self) -> None:
        self.scope_schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        self.finding_schema = _common.load_json(REPO_ROOT / "schemas" / "finding.schema.json")
        self.ref_time = _dt.datetime(2026, 6, 15, 12, 0, tzinfo=_dt.timezone.utc)

    # ------------------------------------------------------------------
    # FINDING 1: Evidence Redaction and Secret Leakage
    # ------------------------------------------------------------------
    def test_f1_redaction_bypasses_and_full_pipeline_zero_leak(self) -> None:
        canaries = [
            "my(secret)pass",
            "foo;barCanary99",
            "yaml-secret-body-9182",
            "hunter2-cdata-7731",
            "xml-comment-canary-5510",
            "xml-plain-canary-3344",
            "docker-space-canary-6622",
            "context-neighbor-canary-8899",
            "canonical-adapter-canary-4400",
            "sarif-external-canary-2211",
        ]

        # Direct helper checks on reproduction strings
        for sample in (
            f"DB_PASSWORD={canaries[0]}",
            f"DB_PASSWORD={canaries[1]}",
            f"password: |\n  {canaries[2]}\nother: ok",
            f"<dbPassword><![CDATA[{canaries[3]}]]></dbPassword>",
            f"<!-- dbPassword={canaries[4]} -->",
        ):
            masked = evidence_masker.mask_source_evidence(sample)
            red, _ = redact_sensitive_output.redact_text(sample)
            for c in canaries[:5]:
                self.assertNotIn(c, masked, f"Canary {c} survived mask_source_evidence on {sample!r}")
                self.assertNotIn(c, red, f"Canary {c} survived redact_text on {sample!r}")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            out = root / "reports"
            src.mkdir()

            (src / ".env").write_text(
                f"DB_PASSWORD={canaries[0]}\n"
                f"API_SECRET={canaries[1]}\n",
                encoding="utf-8",
            )
            (src / "secrets.yaml").write_text(
                "service:\n"
                "  password: |\n"
                f"    {canaries[2]}\n"
                "  mode: AES-256-GCM\n",
                encoding="utf-8",
            )
            (src / "db.xml").write_text(
                "<config>\n"
                f"  <!-- {canaries[4]} -->\n"
                f"  <dbPassword><![CDATA[{canaries[3]}]]></dbPassword>\n"
                f"  <authToken>{canaries[5]}</authToken>\n"
                "</config>\n",
                encoding="utf-8",
            )
            (src / "Dockerfile").write_text(
                "FROM python:3.12\n"
                f"ENV DB_PASSWORD {canaries[6]}\n",
                encoding="utf-8",
            )
            (src / "app.py").write_text(
                "import hashlib\n"
                f"JWT_SECRET = '{canaries[7]}'\n"
                "h = hashlib.md5(b'data').hexdigest()\n",
                encoding="utf-8",
            )

            buf_out = io.StringIO()
            buf_err = io.StringIO()
            with redirect_stdout(buf_out), redirect_stderr(buf_err):
                rc = cryptoguard.main(["ci", str(src), "--fail-on", "critical", "--output-dir", str(out)])
            self.assertEqual(rc, 0)

            for canary in canaries[:8]:
                self.assertNotIn(canary, buf_out.getvalue())
                self.assertNotIn(canary, buf_err.getvalue())

            # Recursively check EVERY generated artifact (MD, HTML, JSON, CSV, CBOM, inventory, register)
            expected_artifacts = {
                "findings.json",
                "findings.csv",
                "inventory.json",
                "inventory.csv",
                "cbom.json",
                "cbom.csv",
                "risk-register.json",
                "risk-register.csv",
                "security-report.json",
                "security-report.md",
                "security-report.html",
            }
            seen_names = {p.name for p in out.iterdir() if p.is_file()}
            self.assertTrue(expected_artifacts.issubset(seen_names))
            for artifact in out.rglob("*"):
                if artifact.is_file():
                    content = artifact.read_text(encoding="utf-8")
                    for canary in canaries[:8]:
                        self.assertNotIn(canary, content, f"Canary {canary} leaked in {artifact.name}!")

            # Check canonical & external SARIF/Semgrep adapters too
            canon_raw = {
                "schema_version": "1.0.0",
                "generated_at": "2026-12-28T10:00:00Z",
                "assessment_id": "f1-canon",
                "findings": [
                    {
                        "finding_id": "EXT-1",
                        "title": "External config leak",
                        "classification": "verified_vulnerability",
                        "verification_status": "verified",
                        "file": "app.yaml",
                        "line": 2,
                        "symbol": "",
                        "detected_implementation": "yaml",
                        "algorithm": "Secret",
                        "why_it_matters": f"DB_PASSWORD={canaries[8]}",
                        "evidence": f"password: |\n  {canaries[8]}",
                        "severity": "high",
                        "business_priority": "p1_urgent",
                        "quantum_exposure": "none",
                        "confidence": "high",
                        "remediation_complexity": "low",
                        "assessment_rationale": "External finding.",
                        "cwe_ids": ["CWE-798"],
                        "standards_references": ["OWASP"],
                        "recommended_fix": "Rotate.",
                        "safer_example": "env",
                        "verification_method": "retest",
                        "source_tool": "external",
                        "rule_id": "ext.secret",
                        "timestamp": "2026-12-28T10:00:00Z",
                    }
                ],
            }
            norm_canon = normalize_findings.normalize_findings_data(canon_raw, "canonical", self.finding_schema)
            self.assertNotIn(canaries[8], json.dumps(norm_canon))

            sarif_raw = {
                "runs": [
                    {
                        "tool": {"driver": {"name": "ExtTool", "version": "1.0"}},
                        "results": [
                            {
                                "ruleId": "ext.xml",
                                "level": "error",
                                "message": {"text": f"<dbPassword><![CDATA[{canaries[9]}]]></dbPassword>"},
                                "locations": [
                                    {
                                        "physicalLocation": {
                                            "artifactLocation": {"uri": "db.xml"},
                                            "region": {"startLine": 3, "snippet": {"text": f"<dbPassword><![CDATA[{canaries[9]}]]></dbPassword>"}},
                                        }
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
            norm_sarif = normalize_findings.normalize_findings_data(sarif_raw, "sarif", self.finding_schema)
            self.assertNotIn(canaries[9], json.dumps(norm_sarif))

    # ------------------------------------------------------------------
    # FINDING 2: Composite Signature Classification & 3DES Aliases
    # ------------------------------------------------------------------
    def test_f2_composite_signatures_oids_and_3des_classification(self) -> None:
        sig_cases = [
            ("SHA256withRSA", "RSA", "legacy", True),
            ("sha256WithRSAEncryption", "RSA", "legacy", True),
            ("Sha384WithRSA", "RSA", "legacy", True),
            ("SHA256withECDSA", "ECC", "legacy", True),
            ("SHA256withDSA", "DSA", "deprecated", True),
            ("MD5withRSA", "RSA", "broken", True),
            ("SHA1withRSA", "RSA", "broken", True),
            ("ecdsa-with-SHA256", "ECC", "legacy", True),
            ("RSASSA-PSS", "RSA", "legacy", True),
            ("1.2.840.113549.1.1.11", "RSA", "legacy", True),
            ("1.2.840.113549.1.1.4", "RSA", "broken", True),
            ("1.2.840.113549.1.1.5", "RSA", "broken", True),
            ("1.2.840.10045.4.3.2", "ECC", "legacy", True),
            ("2.16.840.1.101.3.4.3.2", "DSA", "deprecated", True),
        ]
        for alg_name, exp_family, exp_status, exp_qvuln in sig_cases:
            cls = crypto_classifier.classify_algorithm(alg_name, purpose="digital-signature")
            self.assertEqual(cls.family, exp_family, f"{alg_name}: got family {cls.family}")
            self.assertEqual(cls.primitive_type, "signature", f"{alg_name}: got type {cls.primitive_type}")
            self.assertEqual(cls.status, exp_status, f"{alg_name}: got status {cls.status}")
            self.assertEqual(cls.quantum_vulnerable, exp_qvuln, f"{alg_name}: quantum_vulnerable mismatch")
            self.assertEqual(cls.quantum_exposure, "medium_signature_migration", f"{alg_name}: exposure mismatch")

        for des3_name in ("DES-EDE3-CBC", "DES3", "3DES", "DESede", "TripleDES", "1.2.840.113549.3.7"):
            cls = crypto_classifier.classify_algorithm(des3_name)
            self.assertEqual(cls.family, "3DES", f"{des3_name} misclassified as {cls.family}")
            self.assertEqual(cls.status, "deprecated", f"{des3_name} status={cls.status}")
            self.assertEqual(cls.classical_security_bits, 112, f"{des3_name} bits={cls.classical_security_bits}")

        # Downstream CBOM & PQC Readiness report validation
        inv = {
            "schema_version": "1.0.0",
            "generated_at": "2026-12-28T10:00:00Z",
            "assessment_id": "f2-cbom",
            "components": [
                {
                    "component_id": "inv-1",
                    "component_name": "Token Signer RSA",
                    "algorithm": "SHA256withRSA",
                    "cryptographic_purpose": "digital-signature",
                    "implementation_library": "JCA",
                    "library_version": "17",
                    "programming_language": "java",
                    "source_file": "Sign.java",
                    "location": {"line": 10, "column": 1, "symbol": ""},
                    "configuration": {},
                    "parameters": {"key_size_bits": 2048},
                    "associated_asset": "Sign.java",
                    "evidence": {"snippet_redacted": "Signature.getInstance([REDACTED])", "matched_pattern": "sig"},
                    "discovery_method": "cryptoguard-scanner",
                    "confidence": "high",
                    "assessment_status": "quantum_vulnerable",
                    "timestamp": "2026-12-28T10:00:00Z",
                },
                {
                    "component_id": "inv-2",
                    "component_name": "ECDSA Signer",
                    "algorithm": "SHA256withECDSA",
                    "cryptographic_purpose": "digital-signature",
                    "implementation_library": "JCA",
                    "library_version": "17",
                    "programming_language": "java",
                    "source_file": "SignEc.java",
                    "location": {"line": 5, "column": 1, "symbol": ""},
                    "configuration": {},
                    "parameters": {},
                    "associated_asset": "SignEc.java",
                    "evidence": {"snippet_redacted": "Signature.getInstance([REDACTED])", "matched_pattern": "sig"},
                    "discovery_method": "cryptoguard-scanner",
                    "confidence": "high",
                    "assessment_status": "quantum_vulnerable",
                    "timestamp": "2026-12-28T10:00:00Z",
                },
            ],
        }
        cbom = generate_cbom.build_cbom_from_inventory(inv, timestamp="2026-12-28T10:00:00Z")
        by_name = {c["name"]: c for c in cbom["components"] if c["type"] == "cryptographic-asset"}
        rsa_props = {p["name"]: p["value"] for p in by_name["Token Signer RSA"]["properties"]}
        ec_props = {p["name"]: p["value"] for p in by_name["ECDSA Signer"]["properties"]}
        self.assertEqual(rsa_props["cses:algorithm_family"], "RSA")
        self.assertEqual(ec_props["cses:algorithm_family"], "ECC")
        self.assertEqual(by_name["Token Signer RSA"]["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"], 0)
        self.assertEqual(by_name["ECDSA Signer"]["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"], 0)

        pqc = generate_risk_report._summarize_pqc_readiness(inv, [])
        self.assertIn("Token Signer RSA", pqc["digital_signatures_exposed"])
        self.assertIn("ECDSA Signer", pqc["digital_signatures_exposed"])

    # ------------------------------------------------------------------
    # FINDING 3: TLS Completeness & Exit Codes
    # ------------------------------------------------------------------
    def test_f3_tls_completeness_seven_scenarios_and_cli_exit_codes(self) -> None:
        scope = {
            "schema_version": "1.0.0",
            "assessment_id": "f3-tls",
            "environment": "lab",
            "authorization": {
                "approved": True,
                "authorized_by": "SecOps",
                "authorization_reference": "TLS-F3",
                "scan_mode": "active-tls-authorized",
                "allowed_operations": ["tls-handshake-check"],
                "valid_from": "2026-01-01T00:00:00Z",
                "valid_until": "2027-12-31T23:59:59Z",
            },
            "targets": {"repositories": [], "endpoints": [{"host": "127.0.0.1", "port": 8443, "protocol": "tls"}]},
            "constraints": {
                "allow_network_scanning": True,
                "allow_active_remediation": False,
                "require_human_approval": True,
                "external_transmission_allowed": False,
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "scope.json"
            sp.write_text(json.dumps(scope), encoding="utf-8")

            def _legacy_disabled(host: str, port: int, *, proto_label: str, **_kw: object) -> dict:
                return {"protocol": proto_label, "status": "disabled", "connected": False, "negotiated_version": None, "error_type": "tls_protocol_rejected", "error_message": "alert protocol version"}

            # 1. Modern succeed + all legacy tested (disabled) -> completed_clean (exit 0)
            with mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=_legacy_disabled), mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                ],
            ):
                res1 = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(res1["scan_status"], "completed_clean")
            self.assertTrue(res1["coverage_complete"])

            # 2 & 7. Modern succeed + no findings + legacy unresolved (handshake_failed / not_tested / not_testable_here) -> partial & exit 2
            for legacy_state in ("handshake_failed", "not_tested", "not_testable_here"):
                def _one_unresolved(host: str, port: int, *, proto_label: str, _st: str = legacy_state, **_kw: object) -> dict:
                    if proto_label == "TLSv1.0":
                        return {"protocol": proto_label, "status": _st, "connected": False, "negotiated_version": None, "error_type": _st, "error_message": f"sim {_st}"}
                    return _legacy_disabled(host, port, proto_label=proto_label)

                with mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=_one_unresolved), mock.patch.object(
                    tls_scanner,
                    "_probe_tls_version",
                    side_effect=[
                        {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                    ],
                ), mock.patch.object(tls_scanner, "assess_scope_data", return_value={"approved": True, "status": "approved", "errors": []}):
                    res_unres = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
                    self.assertEqual(res_unres["scan_status"], "partial")
                    self.assertIn("TLSv1.0", res_unres["unresolved_protocols"])
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        self.assertEqual(cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(sp)]), 2)
                        self.assertEqual(cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(sp), "--allow-partial"]), 0)

            # 3. Legacy protocol rejection verified + TLS 1.3 rejected -> completed_with_findings
            with mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=_legacy_disabled), mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": False, "negotiated_version": None, "error_type": "tls_handshake_error", "error_message": "unsupported protocol"},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                ],
            ):
                res3 = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(res3["scan_status"], "completed_with_findings")
            self.assertEqual(res3["findings"][0]["rule_id"], "cses.tls.tls13-not-supported")

            # 4. Unreachable -> failed & exit 2
            with mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": False, "negotiated_version": None, "error_type": "connection_refused", "error_message": "refused"},
                    {"connected": False, "negotiated_version": None, "error_type": "connection_refused", "error_message": "refused"},
                ],
            ), mock.patch.object(tls_scanner, "assess_scope_data", return_value={"approved": True, "status": "approved", "errors": []}):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(sp)]), 2)

            # 5. All probes fail handshake unexpectedly -> failed
            with mock.patch.object(
                tls_scanner,
                "_probe_legacy_tls_version",
                return_value={"protocol": "SSLv3", "status": "handshake_failed", "connected": False, "negotiated_version": None, "error_type": "tls_handshake_eof", "error_message": "EOF"},
            ), mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": False, "negotiated_version": None, "error_type": "tls_handshake_eof", "error_message": "EOF"},
                    {"connected": False, "negotiated_version": None, "error_type": "tls_handshake_eof", "error_message": "EOF"},
                ],
            ):
                res5 = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(res5["scan_status"], "failed")

            # 6. Findings (RC4-MD5) + unresolved check -> partial, findings preserved, exit 2 default / exit 1 with --allow-partial
            with mock.patch.object(
                tls_scanner,
                "_probe_legacy_tls_version",
                return_value={"protocol": "TLSv1.0", "status": "handshake_failed", "connected": False, "negotiated_version": None, "error_type": "tls_handshake_error", "error_message": "handshake failure"},
            ), mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "RC4-MD5", "error_type": None, "error_message": None},
                    {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "RC4-MD5", "error_type": None, "error_message": None},
                ],
            ), mock.patch.object(tls_scanner, "assess_scope_data", return_value={"approved": True, "status": "approved", "errors": []}):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(sp)]), 2)
                    self.assertEqual(cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(sp), "--allow-partial"]), 1)

    # ------------------------------------------------------------------
    # FINDING 4: Nested Sensitive Context Preserved During Object Redaction
    # ------------------------------------------------------------------
    def test_f4_nested_sensitive_context_preserves_sensitivity_and_safe_metadata(self) -> None:
        payload = {
            "secrets": {"public_key": "my-private-secret"},
            "secrets_alg": {"secrets": {"algorithm": "raw-secret-value"}},
            "apiKeys": {"token_endpoint": "raw-secret-value", "nested": [{"public_key": "deep-secret-99", "arr": ["arr-secret-1"]}]},
            "safe_sibling": {"algorithm": "AES-256-GCM", "token_endpoint": "https://auth.example.test/oauth/token", "key_size_bits": 256},
        }
        red, hits = redact_sensitive_output.redact_object(payload)
        self.assertGreaterEqual(hits, 4)
        self.assertEqual(red["secrets"]["public_key"], "[REDACTED]")
        self.assertEqual(red["secrets_alg"]["secrets"]["algorithm"], "[REDACTED]")
        self.assertEqual(red["apiKeys"]["token_endpoint"], "[REDACTED]")
        self.assertEqual(red["apiKeys"]["nested"][0]["public_key"], "[REDACTED]")
        self.assertEqual(red["apiKeys"]["nested"][0]["arr"][0], "[REDACTED]")
        # Genuine safe metadata outside sensitive containers stays intact
        self.assertEqual(red["safe_sibling"]["algorithm"], "AES-256-GCM")
        self.assertEqual(red["safe_sibling"]["token_endpoint"], "https://auth.example.test/oauth/token")
        self.assertEqual(red["safe_sibling"]["key_size_bits"], 256)

    # ------------------------------------------------------------------
    # FINDING 5: Scope Exclusion Policy & DNS Rebinding Protection
    # ------------------------------------------------------------------
    def test_f5_exclusions_manifest_dns_and_rebinding_protection(self) -> None:
        base = _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-valid-network.yaml")

        # 1. Empty / non-string exclusion entries rejected
        for bad_ex in ([""], ["   "], [None]):
            s_empty = json.loads(json.dumps(base))
            s_empty["exclusions"] = {"paths": [], "hosts": bad_ex}
            r = validate_scope.assess_scope_data(s_empty, self.scope_schema, reference_time=self.ref_time)
            self.assertFalse(r["approved"])
            self.assertEqual(r["status"], "invalid")

        # 2. Manifest-only endpoint validation catches CIDR exclusion
        s_man = json.loads(json.dumps(base))
        s_man["targets"]["endpoints"] = [{"host": "10.20.30.40", "port": 443, "protocol": "https"}]
        s_man["exclusions"] = {"paths": [], "hosts": ["10.0.0.0/8"]}
        r_man = validate_scope.assess_scope_data(s_man, self.scope_schema, require_network=True, reference_time=self.ref_time)
        self.assertFalse(r_man["approved"])
        self.assertEqual(r_man["status"], "rejected")

        # 3. Hostname resolving inside excluded CIDR -> rejected; outside -> approved; DNS failure -> rejected
        s_dns = json.loads(json.dumps(base))
        s_dns["targets"]["endpoints"] = [{"host": "api.internal.example", "port": 443, "protocol": "tls"}]
        s_dns["exclusions"] = {"paths": [], "hosts": ["10.0.0.0/8", "*.blocked.example"]}

        with mock.patch("validate_scope.socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.42.0.9", 443))]):
            r_in = validate_scope.assess_scope_data(
                s_dns, self.scope_schema, require_network=True, target_host="api.internal.example:443", target_protocol="tls", reference_time=self.ref_time
            )
        self.assertFalse(r_in["approved"])
        self.assertEqual(r_in["status"], "rejected")

        with mock.patch("validate_scope.socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("203.0.113.20", 443))]):
            r_out = validate_scope.assess_scope_data(
                s_dns, self.scope_schema, require_network=True, target_host="api.internal.example:443", target_protocol="tls", reference_time=self.ref_time
            )
        self.assertTrue(r_out["approved"])

        with mock.patch("validate_scope.socket.getaddrinfo", side_effect=socket.gaierror("DNS fail")):
            r_fail = validate_scope.assess_scope_data(
                s_dns, self.scope_schema, require_network=True, target_host="api.internal.example:443", target_protocol="tls", reference_time=self.ref_time
            )
        self.assertFalse(r_fail["approved"])
        self.assertEqual(r_fail["status"], "rejected")

        # 4. DNS rebinding between scope validation (203.0.113.20) and connection time (10.0.0.5) -> blocked!
        with mock.patch(
            "validate_scope.socket.getaddrinfo",
            side_effect=[
                [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("203.0.113.20", 443))],  # assess_scope_data (tls)
                [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))],      # connection-time lookup!
            ],
        ), mock.patch.object(tls_scanner.socket, "create_connection") as m_conn:
            res_reb = tls_scanner.check_tls_endpoint(
                "api.internal.example", 443, scope_data=s_dns, scope_schema=self.scope_schema, reference_time=self.ref_time
            )
        self.assertEqual(res_reb["scan_status"], "blocked")
        self.assertEqual(res_reb["findings"], [])
        m_conn.assert_not_called()

    # ------------------------------------------------------------------
    # FINDING 6: Scoped Static Dataflow Analysis
    # ------------------------------------------------------------------
    def test_f6_scoped_dataflow_python_and_js(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "flow.py").write_text(
                "import os\n"
                "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
                "def get_hardcoded():\n"
                "    raw = b'HelperKeySecret1'\n"
                "    return raw\n"
                "def bad_fn():\n"
                "    a = b = b'ChainedKeySecret'\n"
                "    AESGCM(a)\n"
                "    AESGCM(get_hardcoded())\n"
                "def good_same_name(a):\n"
                "    AESGCM(a)\n"
                "def good_reassigned():\n"
                "    k = b'TempKeySecret12'\n"
                "    k = os.urandom(32)\n"
                "    AESGCM(k)\n"
                "def branch_flow(flag):\n"
                "    if flag:\n"
                "        bk = b'BranchSecretKey1'\n"
                "    else:\n"
                "        bk = os.urandom(32)\n"
                "    AESGCM(bk)\n",
                encoding="utf-8",
            )
            (root / "flow.js").write_text(
                "const crypto = require('crypto');\n"
                "function getJsKey() { return Buffer.from('JsHelperSecret01'); }\n"
                "function badFn() {\n"
                "  const iv = crypto.randomBytes(12);\n"
                "  const k1 = k2 = Buffer.from('JsChainedSecret1');\n"
                "  crypto.createCipheriv('aes-128-gcm', k1, iv);\n"
                "  crypto.createCipheriv('aes-128-gcm', getJsKey(), iv);\n"
                "}\n"
                "function goodFn(k1) {\n"
                "  const iv = crypto.randomBytes(12);\n"
                "  crypto.createCipheriv('aes-128-gcm', k1, iv);\n"
                "}\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="f6-flow")
            py_hits = {(f["line"], f["verification_status"], f["rule_id"]) for f in res["findings"] if f["file"] == "flow.py"}
            js_hits = {(f["line"], f["rule_id"]) for f in res["findings"] if f["file"] == "flow.js"}

            # Python positive verified findings
            self.assertIn((8, "verified", "cses.crypto.hardcoded-encryption-key"), py_hits)
            self.assertIn((9, "verified", "cses.crypto.hardcoded-encryption-key"), py_hits)
            # Python branch flow marked needs_investigation rather than dropped or falsely verified
            self.assertIn((21, "needs_investigation", "cses.crypto.hardcoded-encryption-key"), py_hits)
            # No cross-function contamination or dynamic reassignment FP
            self.assertFalse(any(ln in (11, 15) for (ln, _, _) in py_hits), f"False positive in Python safe fns: {py_hits}")

            # JS chained, helper, and isolated scope
            self.assertIn((6, "cses.crypto.hardcoded-encryption-key"), js_hits)
            self.assertIn((7, "cses.crypto.hardcoded-encryption-key"), js_hits)
            self.assertFalse(any(ln == 11 for (ln, _) in js_hits), f"Cross-function FP on JS param k1: {js_hits}")

    # ------------------------------------------------------------------
    # FINDING 7: Expanded Secret Formats & Misuse Patterns
    # ------------------------------------------------------------------
    def test_f7_missing_formats_and_crypto_misuse_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Dockerfile").write_text("FROM alpine:3.20\nENV DB_PASSWORD dockerSpaceSecret99\n", encoding="utf-8")
            (root / "phrase.json").write_text(
                '{"passphrase": "correct horse battery staple", "label": "Session token"}\n',
                encoding="utf-8",
            )
            (root / "cfg.yaml").write_text(
                "dbPassword: yamlCamelSecret12\n"
                "auth.jwt.secret: yamlDottedSecret34\n",
                encoding="utf-8",
            )
            (root / "application.properties").write_text(
                "spring.datasource.password=propDottedSecret56\n"
                "auth.jwtSecret=propCamelSecret78\n",
                encoding="utf-8",
            )
            (root / "db.xml").write_text(
                "<cfg><dbPassword><![CDATA[xmlCdataSecret90]]></dbPassword></cfg>\n",
                encoding="utf-8",
            )
            (root / "misuse.py").write_text(
                "import hashlib, hmac\n"
                "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
                "n = 12\n"
                "nonce = bytes(n)\n"
                "AESGCM(key_arg).encrypt(nonce, b'msg', None)\n"
                "sk = b'tiny'\n"
                "hmac.new(sk, b'msg', hashlib.sha256)\n",
                encoding="utf-8",
            )
            (root / "misuse.js").write_text(
                "const crypto = require('crypto');\n"
                "const ivLen = 12;\n"
                "const iv = Buffer.alloc(ivLen, 0);\n"
                "crypto.createCipheriv('aes-256-gcm', kVar, iv);\n"
                "const hk = 'shortkey';\n"
                "crypto.createHmac('sha256', hk).update('data');\n",
                encoding="utf-8",
            )

            res = scanner_engine.scan_target(root, assessment_id="f7-patterns")
            hits = {(f["file"], f["rule_id"]) for f in res["findings"]}
            self.assertIn(("Dockerfile", "cses.secret.env-unquoted-credential"), hits)
            self.assertIn(("phrase.json", "cses.secret.json-hardcoded-credential"), hits)
            self.assertIn(("cfg.yaml", "cses.secret.env-unquoted-credential"), hits)
            self.assertIn(("application.properties", "cses.secret.env-unquoted-credential"), hits)
            self.assertIn(("db.xml", "cses.xml.hardcoded-credential"), hits)
            self.assertIn(("misuse.py", "cses.crypto.fixed-iv-or-nonce"), hits)
            self.assertIn(("misuse.py", "cses.crypto.short-literal-hmac-key"), hits)
            self.assertIn(("misuse.js", "cses.crypto.fixed-iv-or-nonce"), hits)
            self.assertIn(("misuse.js", "cses.crypto.short-literal-hmac-key"), hits)


if __name__ == "__main__":
    unittest.main()
