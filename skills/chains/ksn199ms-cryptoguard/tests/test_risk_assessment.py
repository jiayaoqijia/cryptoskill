"""Tests for prioritized risk register, Markdown/HTML reports, CSV formula safety, and review steps."""

from __future__ import annotations

import copy
import csv
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import generate_risk_report  # noqa: E402
import normalize_findings  # noqa: E402


class TestRiskAssessment(unittest.TestCase):
    def setUp(self) -> None:
        self.finding_schema = _common.load_json(REPO_ROOT / "schemas" / "finding.schema.json")
        self.register_schema = _common.load_json(REPO_ROOT / "schemas" / "risk-register.schema.json")
        self.report_schema = _common.load_json(REPO_ROOT / "schemas" / "report.schema.json")
        self.inventory = _common.load_json(REPO_ROOT / "examples" / "sample-inventory" / "sample-inventory.json")

        semgrep_raw = _common.load_json(REPO_ROOT / "examples" / "sample-findings" / "semgrep-sample.json")
        self.findings_doc = normalize_findings.normalize_findings_data(
            semgrep_raw, "semgrep", self.finding_schema, assessment_id="risk-test-001", timestamp="2026-12-08T12:00:00Z"
        )

    def test_risk_register_ranking_and_no_cvss_invention(self) -> None:
        register = generate_risk_report.build_risk_register(self.findings_doc, timestamp="2026-12-08T12:00:00Z")
        errors = _common.validate_against_schema(register, self.register_schema)
        self.assertEqual(errors, [])
        self.assertEqual(register["summary_counts"]["total"], 2)
        self.assertEqual(register["summary_counts"]["critical"], 1)
        self.assertEqual(register["prioritized_risks"][0]["severity"], "critical")

    def test_report_includes_html_evidence_and_review_states(self) -> None:
        register = generate_risk_report.build_risk_register(self.findings_doc, timestamp="2026-12-08T12:00:00Z")
        report = generate_risk_report.build_report_data(
            findings_doc=self.findings_doc,
            register=register,
            inventory=self.inventory,
            timestamp="2026-12-08T12:00:00Z",
        )
        errors = _common.validate_against_schema(report, self.report_schema)
        self.assertEqual(errors, [])
        self.assertTrue(all(v["status"] == "NOT TESTED" for v in report["verification_results"]))
        self.assertIn("Standardized PQC / hybrid algorithms detected", report["pqc_readiness_assessment"]["overall_statement"])

        md = generate_risk_report.render_markdown_report(report)
        html_out = generate_risk_report.render_html_report(report)
        self.assertIn("NOT TESTED", md)
        self.assertIn("Permission Validation Status", md)
        self.assertIn("Rules Executed and Rules Skipped", md)

        # Verify HTML contains file names, line numbers, snippets, and separate sections
        self.assertIn("examples/sample-vulnerable-code/vulnerable_app.py", html_out)
        self.assertIn("<strong>Line:</strong> <code>12</code>", html_out)
        self.assertIn("Manual Review Recommendations", html_out)
        self.assertIn("Confirmed / Verified Findings", html_out)

    def test_expired_permission_marks_tls_step_blocked_not_completed(self) -> None:
        empty_doc = {"schema_version": "1.0.0", "generated_at": "2026-12-08T12:00:00Z", "assessment_id": "exp-01", "findings": []}
        register = generate_risk_report.build_risk_register(empty_doc, timestamp="2026-12-08T12:00:00Z")
        report = generate_risk_report.build_report_data(
            findings_doc=empty_doc,
            register=register,
            scan_metadata={"scan_status": "blocked", "require_network": True},
            permission_result={"status": "expired", "approved": False, "errors": ["Authorization expired."]},
            timestamp="2026-12-08T12:00:00Z",
        )
        self.assertEqual(report["scan_status"], "blocked")
        steps = {s["step"]: s["status"] for s in report["review_steps"]}
        self.assertEqual(steps["Permission & Scope Validation"], "failed")
        self.assertEqual(steps["Authorized TLS / Server Verification"], "blocked")
        md = generate_risk_report.render_markdown_report(report)
        self.assertIn("did NOT complete normally", md)

    def test_csv_formula_injection_protection(self) -> None:
        malicious_cases = [
            "=cmd|'/C calc'!A0",
            "+SUM(1,2)",
            "-2+3",
            "@SUM(1,1)",
            "\t=1+1",
            "  =HYPERLINK(\"http://evil.invalid\")",
            "\r\n+1+1",
        ]
        for payload in malicious_cases:
            sanitized = generate_risk_report.sanitize_csv_cell(payload)
            self.assertTrue(sanitized.startswith("'"), f"Payload not neutralized: {payload!r} -> {sanitized!r}")

        # Verify exported CSV files neutralize malicious finding fields
        mal_findings = copy.deepcopy(self.findings_doc)
        mal_findings["findings"][0]["title"] = "=cmd|' /C calc'!A0"
        mal_findings["findings"][0]["evidence"] = "\t+1+1"
        register = generate_risk_report.build_risk_register(mal_findings, timestamp="2026-12-08T12:00:00Z")
        with tempfile.TemporaryDirectory() as tmp:
            reg_csv = Path(tmp) / "risk-register.csv"
            f_csv = Path(tmp) / "findings.csv"
            generate_risk_report.write_risk_register_csv(register, reg_csv)
            generate_risk_report.write_findings_csv(mal_findings, f_csv)
            with f_csv.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertTrue(rows[0]["title"].startswith("'="))
            self.assertTrue(rows[0]["evidence"].startswith("'\t+"))

    def test_cli_generates_all_output_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            findings_path = Path(tmp) / "findings.json"
            out_dir = Path(tmp) / "reports"
            _common.save_json(findings_path, self.findings_doc)
            rc = generate_risk_report.main(
                [
                    "--findings",
                    str(findings_path),
                    "--inventory",
                    str(REPO_ROOT / "examples" / "sample-inventory" / "sample-inventory.json"),
                    "--output-dir",
                    str(out_dir),
                ]
            )
            self.assertEqual(rc, 0)
            for fname in (
                "risk-register.json",
                "risk-register.csv",
                "findings.csv",
                "security-report.json",
                "security-report.md",
                "security-report.html",
            ):
                self.assertTrue((out_dir / fname).is_file(), f"Missing {fname}")


if __name__ == "__main__":
    unittest.main()
