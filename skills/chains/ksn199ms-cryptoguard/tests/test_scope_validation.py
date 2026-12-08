"""Tests for scope manifest validation and fail-closed authorization safeguards."""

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
        errors = validate_scope.validate_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertEqual(errors, [])

    def test_offline_scope_fails_when_network_required(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-offline.yaml")
        errors = validate_scope.validate_scope_data(
            scope, self.schema, require_network=True, reference_time=self.ref_time
        )
        self.assertTrue(any("allow_network_scanning" in e for e in errors))

    def test_valid_network_scope_allows_listed_target(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-network.yaml")
        errors = validate_scope.validate_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            reference_time=self.ref_time,
        )
        self.assertEqual(errors, [])

    def test_valid_network_scope_rejects_unlisted_target(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-valid-network.yaml")
        errors = validate_scope.validate_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="unauthorized.example.test:443",
            reference_time=self.ref_time,
        )
        self.assertTrue(any("NOT in authorized" in e for e in errors))

    def test_missing_approval_fails_closed(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-missing-approval.yaml")
        errors = validate_scope.validate_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertTrue(any("approved must be explicitly true" in e for e in errors))

    def test_placeholder_approver_fails_closed(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-placeholder-approver.yaml")
        errors = validate_scope.validate_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertGreaterEqual(len(errors), 2)

    def test_expired_authorization_fails_closed(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-expired.yaml")
        errors = validate_scope.validate_scope_data(scope, self.schema, reference_time=self.ref_time)
        self.assertTrue(any("expired" in e.lower() for e in errors))

    def test_excluded_host_denied(self) -> None:
        scope = _common.load_yaml_or_json(self.fixtures / "scope-excluded-host.yaml")
        errors = validate_scope.validate_scope_data(
            scope,
            self.schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            reference_time=self.ref_time,
        )
        self.assertTrue(any("exclusions.hosts" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
