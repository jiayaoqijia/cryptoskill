"""Tests for authorized TLS checking, failure handling, and SSLyze untested TLS 1.3 regression."""

from __future__ import annotations

import datetime as _dt
import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import normalize_findings  # noqa: E402
import tls_scanner  # noqa: E402


class TestTLSScanner(unittest.TestCase):
    def setUp(self) -> None:
        self.scope_schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        self.finding_schema = _common.load_json(REPO_ROOT / "schemas" / "finding.schema.json")
        self.ref_time = _dt.datetime(2026, 6, 15, 12, 0, tzinfo=_dt.timezone.utc)

    def _localhost_scope(self, port: int, *, approved: bool = True, valid_until: str = "2026-12-31T23:59:59Z") -> dict:
        return {
            "schema_version": "1.0.0",
            "assessment_id": "local-tls-test",
            "environment": "lab",
            "authorization": {
                "approved": approved,
                "authorized_by": "Security Test Lead",
                "authorization_reference": "LAB-TEST-001",
                "scan_mode": "active-tls-authorized",
                "allowed_operations": ["tls-handshake-check"],
                "valid_from": "2026-01-01T00:00:00Z",
                "valid_until": valid_until,
            },
            "targets": {
                "repositories": [],
                "endpoints": [{"host": "127.0.0.1", "port": port, "protocol": "tls"}],
            },
            "constraints": {
                "allow_network_scanning": True,
                "allow_active_remediation": False,
                "require_human_approval": True,
                "external_transmission_allowed": False,
            },
        }

    def test_unapproved_or_wrong_port_blocks_tls_scan_without_network(self) -> None:
        scope = self._localhost_scope(4433, approved=True)
        res = tls_scanner.check_tls_endpoint(
            "127.0.0.1",
            9443,  # Unauthorized port!
            scope_data=scope,
            scope_schema=self.scope_schema,
            reference_time=self.ref_time,
        )
        self.assertEqual(res["scan_status"], "blocked")
        self.assertIsNone(res["tls13_supported"])
        self.assertEqual(res["findings"], [])

    def test_unreachable_local_port_fails_gracefully_without_false_tls13_finding(self) -> None:
        # Find an unbound ephemeral port on localhost
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            closed_port = s.getsockname()[1]

        scope = self._localhost_scope(closed_port)
        res = tls_scanner.check_tls_endpoint(
            "127.0.0.1",
            closed_port,
            scope_data=scope,
            scope_schema=self.scope_schema,
            timeout=1.0,
            reference_time=self.ref_time,
        )
        self.assertEqual(res["scan_status"], "failed")
        self.assertIsNone(res["tls13_supported"])
        self.assertEqual(res["findings"], [])
        self.assertTrue(len(res["errors"]) >= 1)

    def test_tls13_supported_and_tls12_only_verified_states(self) -> None:
        scope = self._localhost_scope(8443)

        def _all_legacy_disabled(host: str, port: int, *, proto_label: str, **_kw: object) -> dict:
            return {
                "protocol": proto_label,
                "status": "disabled",
                "connected": False,
                "negotiated_version": None,
                "error_type": "tls_protocol_rejected",
                "error_message": "alert protocol version",
            }

        with mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=_all_legacy_disabled):
            with mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                ],
            ):
                res = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
                self.assertEqual(res["scan_status"], "completed_clean")
                self.assertTrue(res["coverage_complete"])
                self.assertTrue(res["tls13_supported"])
                self.assertEqual(res["negotiated_protocol"], "TLSv1.3")
                self.assertEqual(res["findings"], [])

            with mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": False, "negotiated_version": None, "error_type": "tls_handshake_error", "error_message": "unsupported protocol"},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                ],
            ):
                res2 = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
                self.assertEqual(res2["scan_status"], "completed_with_findings")
                self.assertFalse(res2["tls13_supported"])
                self.assertEqual(res2["findings"][0]["rule_id"], "cses.tls.tls13-not-supported")

    def test_sslyze_adapter_never_reports_untested_tls13_as_verified(self) -> None:
        raw_untested = {
            "sslyze_version": "6.0.0-synthetic",
            "server_scan_results": [
                {
                    "server_location": {"hostname": "untested.example.test", "port": 443},
                    "scan_result": {
                        "tls_1_3_cipher_suites": {"status": "ERROR_NO_CONNECTIVITY", "result": None}
                    },
                }
            ],
        }
        out = normalize_findings.normalize_findings_data(raw_untested, "sslyze", self.finding_schema)
        self.assertEqual(out["findings"], [])


if __name__ == "__main__":
    unittest.main()
