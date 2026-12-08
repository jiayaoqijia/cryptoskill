"""Tests for prioritized risk register and Markdown/HTML/JSON report generation."""

from __future__ import annotations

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
        # Critical tls-verify-disabled ranks #1 ahead of high ECB
        self.assertEqual(register["prioritized_risks"][0]["severity"], "critical")

    def test_report_marks_unexecuted_checks_not_tested(self) -> None:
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
        self.assertIn("Partial hybrid/PQC support detected", report["pqc_readiness_assessment"]["overall_statement"])

        md = generate_risk_report.render_markdown_report(report)
        html_out = generate_risk_report.render_html_report(report)
        self.assertIn("NOT TESTED", md)
        self.assertIn("Prioritized Risk Register", html_out)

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
                "security-report.json",
                "security-report.md",
                "security-report.html",
            ):
                self.assertTrue((out_dir / fname).is_file(), f"Missing {fname}")


if __name__ == "__main__":
    unittest.main()
