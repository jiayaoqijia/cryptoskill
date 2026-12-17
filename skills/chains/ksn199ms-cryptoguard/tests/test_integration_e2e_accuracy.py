"""End-to-end CLI, integration, and real-scanner accuracy benchmark tests."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import cryptoguard  # noqa: E402
import scanner_engine  # noqa: E402


class TestIntegrationE2EAndAccuracy(unittest.TestCase):
    def test_e2e_cli_clean_project_returns_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean_dir = Path(tmp) / "clean"
            out_dir = Path(tmp) / "out"
            clean_dir.mkdir()
            (clean_dir / "main.py").write_text("print('hello world')\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cryptoguard.main(["ci", str(clean_dir), "--fail-on", "high", "--output-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            rep = json.loads((out_dir / "security-report.json").read_text(encoding="utf-8"))
            self.assertEqual(rep["scan_status"], "completed_clean")

    def test_e2e_cli_vulnerable_project_fails_ci_and_produces_complete_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cryptoguard.main(
                    [
                        "ci",
                        str(REPO_ROOT / "examples" / "sample-vulnerable-code"),
                        "--fail-on",
                        "critical",
                        "--output-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(rc, 1)
            md = (out_dir / "security-report.md").read_text(encoding="utf-8")
            html_out = (out_dir / "security-report.html").read_text(encoding="utf-8")
            self.assertIn("VulnerableCrypto.java", md)
            self.assertIn("VulnerableCrypto.java", html_out)
            self.assertNotIn("requires login", md.lower())

    def test_e2e_cli_secure_corpus_passes_ci(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cryptoguard.main(
                    [
                        "ci",
                        str(REPO_ROOT / "examples" / "sample-secure-code"),
                        "--fail-on",
                        "high",
                        "--output-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            inv = json.loads((out_dir / "inventory.json").read_text(encoding="utf-8"))
            self.assertGreater(len(inv["components"]), 5)

    def test_e2e_cli_expired_scope_and_missing_target_return_exit_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc_exp = cryptoguard.main(
                    [
                        "scan",
                        str(REPO_ROOT / "examples" / "sample-secure-code"),
                        "--scope",
                        str(REPO_ROOT / "tests" / "fixtures" / "scope-expired.yaml"),
                        "--output-dir",
                        str(out_dir),
                        "--reference-time",
                        "2026-06-15T12:00:00Z",
                    ]
                )
            self.assertEqual(rc_exp, 2)
            rep = json.loads((out_dir / "security-report.json").read_text(encoding="utf-8"))
            self.assertEqual(rep["scan_status"], "blocked")

            with redirect_stderr(err_buf):
                rc_missing = cryptoguard.main(["scan", str(Path(tmp) / "nonexistent")])
            self.assertEqual(rc_missing, 2)

    def test_real_scanner_accuracy_on_vulnerable_and_safe_sample_corpora(self) -> None:
        """Run the REAL scanner engine across all vulnerable & safe files and measure TP/FP/TN/FN/F1."""
        vuln_files = sorted((REPO_ROOT / "examples" / "sample-vulnerable-code").iterdir())
        safe_files = sorted((REPO_ROOT / "examples" / "sample-secure-code").iterdir())

        tp = fp = tn = fn = 0
        for vf in vuln_files:
            res = scanner_engine.scan_target(vf, assessment_id="acc-vuln")
            # Ignore pure needs_investigation if checking high-confidence detections, or count confirmed/total
            if len(res["findings"]) > 0:
                tp += 1
            else:
                fn += 1

        for sf in safe_files:
            res = scanner_engine.scan_target(sf, assessment_id="acc-safe")
            confirmed_or_med = [f for f in res["findings"] if f["verification_status"] != "needs_investigation"]
            if len(confirmed_or_med) > 0:
                fp += 1
            else:
                tn += 1

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        self.assertEqual(fn, 0, f"Real scanner missed vulnerable file(s): FN={fn}")
        self.assertEqual(fp, 0, f"Real scanner produced false positive(s) on safe file(s): FP={fp}")
        self.assertGreaterEqual(f1, 0.95)


if __name__ == "__main__":
    unittest.main()
