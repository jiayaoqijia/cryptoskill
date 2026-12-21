"""Tests for scope manifest validation, port/protocol enforcement, and fail-closed authorization."""

from __future__ import annotations

import datetime as _dt
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import validate_scope  # noqa: E402


class TestScopeValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        self.ref_time = _dt.datetime(2026, 6, 15, 12, 0, tzinfo=_dt.timezone.utc)
        self.fixtures = REPO_ROOT / "tests" / "fixtures"

    def test_valid_offline_scope_passes(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-offline.yaml")
        res = validate_scope.assess_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertTrue(res["approved"])
        self.assertEqual(res["status"], "approved")

    def test_offline_scope_fails_when_network_required(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-offline.yaml")
        res = validate_scope.assess_scope_data(
            scope, self.schema, require_network=True, reference_time=self.ref_time
        )
        self.assertFalse(res["approved"])
        self.assertEqual(res["status"], "rejected")

    def test_valid_network_scope_allows_exact_host_port_protocol(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-network.yaml")
        res = validate_scope.assess_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            target_protocol="https",
            reference_time=self.ref_time,
        )
        self.assertTrue(res["approved"])
        self.assertEqual(res["status"], "approved")

    def test_valid_network_scope_rejects_unauthorized_port(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-network.yaml")
        res = validate_scope.assess_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="staging-api.example.test:8443",
            target_protocol="https",
            reference_time=self.ref_time,
        )
        self.assertFalse(res["approved"])
        self.assertEqual(res["status"], "rejected")
        self.assertTrue(any("port 8443" in e.lower() for e in res["errors"]))

    def test_valid_network_scope_rejects_unauthorized_protocol(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-network.yaml")
        res = validate_scope.assess_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            target_protocol="ssh",
            reference_time=self.ref_time,
        )
        self.assertFalse(res["approved"])
        self.assertTrue(any("protocol 'ssh'" in e.lower() for e in res["errors"]))

    def test_valid_network_scope_rejects_unlisted_target(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-network.yaml")
        errors = validate_scope.validate_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="unauthorized.example.test:443",
            target_protocol="https",
            reference_time=self.ref_time,
        )
        self.assertTrue(any("NOT in authorized" in e for e in errors))

    def test_missing_approval_returns_rejected_status(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-missing-approval.yaml")
        res = validate_scope.assess_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertEqual(res["status"], "rejected")
        self.assertFalse(res["approved"])

    def test_placeholder_approver_returns_incomplete_status(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-placeholder-approver.yaml")
        res = validate_scope.assess_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertEqual(res["status"], "incomplete")
        self.assertGreaterEqual(len(res["errors"]), 2)

    def test_expired_authorization_returns_expired_status(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-expired.yaml")
        res = validate_scope.assess_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertEqual(res["status"], "expired")
        self.assertTrue(any("expired" in e.lower() for e in res["errors"]))

    def test_missing_scope_returns_missing_status(self) -> None:
        res = validate_scope.assess_scope_data(None, self.schema, reference_time=self.ref_time)
        self.assertEqual(res["status"], "missing")
        self.assertFalse(res["approved"])

    def test_excluded_host_denied(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-excluded-host.yaml")
        errors = validate_scope.validate_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            target_protocol="https",
            reference_time=self.ref_time,
        )
        self.assertTrue(any("exclusions.hosts" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
