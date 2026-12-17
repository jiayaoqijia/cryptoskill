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
                    ]
                )
            self.assertEqual(rc_exp, 2)
            rep = json.loads((out_dir / "security-report.json").read_text(encoding="utf-8"))
            self.assertEqual(rep["scan_status"], "blocked")

            with redirect_stderr(err_buf):
                rc_missing = cryptoguard.main(["scan", str(Path(tmp) / "nonexistent")])
            self.assertEqual(rc_missing, 2)

    def test_real_scanner_accuracy_on_vulnerable_and_safe_sample_corpora(self) -> None:
        """L4: Run the REAL scanner engine across vulnerable & safe files verifying exact rule_id, file, line, severity."""
        vuln_files = sorted((REPO_ROOT / "examples" / "sample-vulnerable-code").iterdir())
        safe_files = sorted((REPO_ROOT / "examples" / "sample-secure-code").iterdir())

        tp = fp = tn = fn = 0
        for vf in vuln_files:
            res = scanner_engine.scan_target(vf, assessment_id="acc-vuln")
            if len(res["findings"]) > 0:
                tp += 1
            else:
                fn += 1

        # Enforce exact expected (file, rule_id, line, severity) triples (never satisfied by unrelated findings!)
        expected_exact = [
            ("examples/sample-vulnerable-code/vulnerable_app.py", "cses.secret.hardcoded-credential-assignment", 8, "high"),
            ("examples/sample-vulnerable-code/vulnerable_app.py", "cses.python.ecb-mode", 12, "high"),
            ("examples/sample-vulnerable-code/vulnerable_app.py", "cses.hash.legacy-md5-sha1", 17, "high"),
            ("examples/sample-vulnerable-code/vulnerable_app.py", "cses.prng.non-crypto-random", 21, "high"),
            ("examples/sample-vulnerable-code/vulnerable_app.py", "cses.tls.verification-disabled", 25, "critical"),
            ("examples/sample-vulnerable-code/VulnerableCrypto.java", "cses.java.aes-ecb-mode", 11, "high"),
            ("examples/sample-vulnerable-code/VulnerableCrypto.java", "cses.java.aes-ecb-mode", 17, "high"),
            ("examples/sample-vulnerable-code/VulnerableCrypto.java", "cses.java.aes-ecb-mode", 23, "high"),
            ("examples/sample-vulnerable-code/VulnerableCrypto.java", "cses.java.legacy-des-rc4", 29, "high"),
            ("examples/sample-vulnerable-code/VulnerableCrypto.java", "cses.crypto.fixed-iv-or-nonce", 35, "high"),
            ("examples/sample-vulnerable-code/VulnerableCrypto.java", "cses.crypto.short-rsa-key", 40, "high"),
            ("examples/sample-vulnerable-code/vulnerable_crypto.js", "cses.js.deprecated-or-ecb-cipher", 8, "high"),
            ("examples/sample-vulnerable-code/vulnerable_crypto.js", "cses.js.deprecated-or-ecb-cipher", 13, "high"),
            ("examples/sample-vulnerable-code/vulnerable_tls.go", "cses.tls.verification-disabled", 16, "critical"),
            ("examples/sample-vulnerable-code/vulnerable_tls.go", "cses.common.tls-deprecated-protocol", 17, "high"),
            ("examples/sample-vulnerable-code/nginx-insecure-tls.conf", "cses.common.tls-deprecated-protocol", 6, "high"),
            ("examples/sample-vulnerable-code/nginx-insecure-tls.conf", "cses.common.tls-weak-cipher-string", 7, "high"),
        ]
        vuln_dir_res = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-vulnerable-code", assessment_id="acc-exact")
        actual_triples = {
            (f"examples/sample-vulnerable-code/{f['file']}", f["rule_id"], f["line"], f["severity"])
            for f in vuln_dir_res["findings"]
        }
        for exp in expected_exact:
            self.assertIn(exp, actual_triples, f"Missing expected exact finding: {exp}")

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

    def test_independent_held_out_benchmark_precision_recall_and_exact_locations(self) -> None:
        """Improvement 3: Run real scanner on isolated held-out benchmark verifying exact lines/rules and zero safe FPs."""
        bench_dir = REPO_ROOT / "tests" / "fixtures" / "independent-benchmark"
        manifest = json.loads((bench_dir / "benchmark-manifest.json").read_text(encoding="utf-8"))
        res = scanner_engine.scan_target(bench_dir, assessment_id="independent-bench", exclusions=["*.json-ignore"])
        actual = {(f["file"], f["line"], f["rule_id"], f["severity"]) for f in res["findings"]}

        tp = fn = 0
        for exp in manifest["expected_findings"]:
            key = (exp["file"], exp["line"], exp["rule_id"], exp["severity"])
            if key in actual:
                tp += 1
            else:
                fn += 1
            self.assertIn(key, actual, f"Missed independent benchmark finding: {key}\nActual: {sorted(actual)}")

        file_lines = {(f["file"], f["line"]) for f in res["findings"]}
        fp = tn = 0
        for safe in manifest["safe_lines_must_not_trigger"]:
            pair = (safe["file"], safe["line"])
            if pair in file_lines:
                fp += 1
            else:
                tn += 1
            self.assertNotIn(pair, file_lines, f"False positive on independent safe line: {pair}")

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        self.assertEqual(precision, 1.0)
        self.assertEqual(recall, 1.0)
        self.assertNotIn("IndependentFakePassword_4411", json.dumps(res))


if __name__ == "__main__":
    unittest.main()
