"""Tests for finding normalization adapters, rule YAML validity, and labeled precision/recall."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import normalize_findings  # noqa: E402


class TestNormalizationAndRules(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = _common.load_json(REPO_ROOT / "schemas" / "finding.schema.json")

    def test_semgrep_adapter_normalizes_and_redacts(self) -> None:
        raw = _common.load_json(REPO_ROOT / "examples" / "sample-findings" / "semgrep-sample.json")
        out = normalize_findings.normalize_findings_data(raw, "semgrep", self.schema)
        self.assertEqual(len(out["findings"]), 2)
        self.assertEqual(out["findings"][1]["severity"], "critical")

    def test_sarif_adapter_normalizes(self) -> None:
        raw = _common.load_json(REPO_ROOT / "examples" / "sample-findings" / "sarif-sample.sarif")
        out = normalize_findings.normalize_findings_data(raw, "sarif", self.schema)
        self.assertEqual(len(out["findings"]), 1)
        self.assertEqual(out["findings"][0]["cwe_ids"], ["CWE-295"])

    def test_sslyze_adapter_normalizes_tls10_and_weak_ciphers(self) -> None:
        raw = _common.load_json(REPO_ROOT / "examples" / "sample-findings" / "sslyze-sample.json")
        out = normalize_findings.normalize_findings_data(raw, "sslyze", self.schema)
        titles = [f["title"] for f in out["findings"]]
        self.assertTrue(any("TLS 1.0" in t for t in titles))
        self.assertTrue(any("Weak or non-forward-secret" in t for t in titles))
        self.assertTrue(any("TLS 1.3 not supported" in t for t in titles))

    def test_all_rule_yaml_files_have_required_metadata(self) -> None:
        rule_files = sorted((REPO_ROOT / "rules").rglob("*.yaml"))
        self.assertGreaterEqual(len(rule_files), 12)
        for rf in rule_files:
            doc = _common.load_yaml_or_json(rf)
            self.assertIn("rules", doc, f"Missing top-level 'rules' in {rf}")
            for rule in doc["rules"]:
                for key in ("id", "languages", "severity", "message", "metadata"):
                    self.assertIn(key, rule, f"Missing {key} in {rf}:{rule.get('id')}")

    def test_labeled_dataset_precision_and_recall_with_regex_rules(self) -> None:
        """Measure actual precision/recall of regex-based rule patterns on labeled-dataset.json."""
        dataset = _common.load_json(REPO_ROOT / "tests" / "fixtures" / "labeled-dataset.json")
        # Extract literal and regex matchers from all rules by language for deterministic evaluation
        lang_matchers: dict[str, list[re.Pattern[str]]] = {}
        for rf in sorted((REPO_ROOT / "rules").rglob("*.yaml")):
            doc = _common.load_yaml_or_json(rf)
            for rule in doc["rules"]:
                compiled: list[re.Pattern[str]] = []
                if "pattern-regex" in rule:
                    compiled.append(re.compile(rule["pattern-regex"]))
                patterns = []
                if "pattern" in rule:
                    patterns.append(rule["pattern"])
                if "pattern-either" in rule:
                    for p in rule["pattern-either"]:
                        if isinstance(p, dict) and "pattern" in p:
                            patterns.append(p["pattern"])
                for pat in patterns:
                    # Convert simple Semgrep ellipsis `...` and `$METAVAR` into conservative regex for fixture checks
                    escaped = re.escape(str(pat))
                    escaped = escaped.replace(r"\.\.\.", ".*?")
                    escaped = re.sub(r"\\\$[A-Z][A-Z0-9_]*", r"[A-Za-z_][A-Za-z0-9_]*", escaped)
                    compiled.append(re.compile(escaped))
                for lang in rule["languages"]:
                    lang_matchers.setdefault(lang, []).extend(compiled)

        tp = fp = tn = fn = 0
        for case in dataset["cases"]:
            matchers = lang_matchers.get(case["language"], [])
            predicted = any(m.search(case["code"]) is not None for m in matchers)
            expected = bool(case["expected_vulnerable"])
            if predicted and expected:
                tp += 1
            elif predicted and not expected:
                fp += 1
            elif not predicted and not expected:
                tn += 1
            else:
                fn += 1

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        self.assertGreaterEqual(precision, 0.9, f"Low precision ({precision:.2f}): TP={tp}, FP={fp}")
        self.assertGreaterEqual(recall, 0.9, f"Low recall ({recall:.2f}): TP={tp}, FN={fn}")
        self.assertEqual(fp, 0, f"Unexpected false positives on labeled dataset: FP={fp}")
        self.assertEqual(fn, 0, f"Unexpected false negatives on labeled dataset: FN={fn}")


if __name__ == "__main__":
    unittest.main()
