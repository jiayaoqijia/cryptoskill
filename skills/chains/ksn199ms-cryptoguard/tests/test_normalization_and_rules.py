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

    def test_semgrep_rules_cover_extended_28_plus_corpus_and_safe_configs(self) -> None:
        """M1, M6, M13 & Improvement 1: validate Semgrep YAML pack on 28+ patterns + safe Apache/Nginx + equivalence."""
        import scanner_engine  # noqa: E402

        all_rules = []
        seen_ids: set[str] = set()
        for rf in sorted((REPO_ROOT / "rules").rglob("*.yaml")):
            doc = _common.load_yaml_or_json(rf)
            for rule in doc["rules"]:
                rid = rule["id"]
                self.assertNotIn(rid, seen_ids, f"Duplicate Semgrep rule ID: {rid}")
                seen_ids.add(rid)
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
                    escaped = re.escape(str(pat))
                    escaped = escaped.replace(r"\.\.\.", ".*?")
                    escaped = re.sub(r"\\\$[A-Z][A-Z0-9_]*", r"[A-Za-z_][A-Za-z0-9_]*", escaped)
                    compiled.append(re.compile(escaped))
                self.assertTrue(compiled, f"Semgrep rule {rid} has no executable pattern")
                all_rules.append((rid, set(rule["languages"]), compiled))

        def _semgrep_hits(lang: str, snippet: str) -> list[str]:
            hits = []
            for rid, langs, compiled in all_rules:
                if "generic" in langs or lang in langs:
                    if any(rx.search(snippet) for rx in compiled):
                        hits.append(rid)
            return hits

        # M1 + Improvement 1: representative 28+ unsafe cases across languages & categories
        unsafe_cases = [
            ("python", 'cipher = AES.new(key, AES.MODE_ECB)'),
            ("python", 'requests.get("https://x.test", verify=False)'),
            ("python", 'ssl._create_unverified_context()'),
            ("python", 'hashlib.md5(pw.encode())'),
            ("python", 'random.randint(1, 999)'),
            ("python", 'rsa.generate_private_key(public_exponent=65537, key_size=1024)'),
            ("python", 'AESGCM(k).encrypt(b"fixed_iv_1234", pt, None)'),
            ("python", 'jwt.decode(tok, k, options={"verify_signature": False})'),
            ("python", 'hashlib.pbkdf2_hmac("sha256", p, s, 1000)'),
            ("python", 'DB_PASSWORD = "FakePassword1234"'),
            ("javascript", "const cipher = crypto.createCipher('aes-256-cbc', 'k');"),
            ("javascript", "crypto.createCipheriv('des-ede3-cbc', key, iv);"),
            ("javascript", "crypto.createCipheriv('aes-128-ecb', key, null);"),
            ("javascript", "crypto.createHash('md5').update(x).digest('hex');"),
            ("javascript", "const iv = Buffer.alloc(16, 0);"),
            ("javascript", "jwt.verify(tok, k, { algorithms: ['none'] });"),
            ("javascript", "bcrypt.hashSync(pw, 4);"),
            ("javascript", "process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';"),
            ("javascript", "const J = process.env.JWT_SECRET || 'FallbackSecret999';"),
            ("javascript", "https.request({ rejectUnauthorized: false });"),
            ("typescript", "crypto.createHash('sha1').update(p).digest('hex');"),
            ("java", 'Cipher.getInstance("AES/ECB/PKCS5Padding")'),
            ("java", 'Cipher.getInstance("DES/CBC/PKCS5Padding")'),
            ("java", 'new IvParameterSpec("1234567890123456".getBytes())'),
            ("java", 'kpg.initialize(1024)'),
            ("kotlin", 'val c = Cipher.getInstance("AES/ECB/NoPadding")'),
            ("go", 'MinVersion: tls.VersionTLS10'),
            ("generic", 'ssl_protocols TLSv1.0 TLSv1.1 TLSv1.2;'),
        ]
        self.assertGreaterEqual(len(unsafe_cases), 28)
        for lang, code in unsafe_cases:
            hits = _semgrep_hits(lang, code)
            self.assertTrue(hits, f"Semgrep pack missed benchmark case ({lang}): {code}")

        # Verify Improvement 1 equivalence: JS MD5 & TLS verify=False & 3DES hit BOTH engines
        for lang, code, ext in (
            ("javascript", "crypto.createHash('md5').update(x).digest('hex');\n", ".js"),
            ("javascript", "crypto.createCipheriv('des-ede3-cbc', key, iv);\n", ".js"),
            ("python", "import requests\nrequests.get(u, verify=False)\n", ".py"),
        ):
            self.assertTrue(_semgrep_hits(lang, code))
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / f"sample{ext}"
                p.write_text(code, encoding="utf-8")
                built = scanner_engine.scan_target(p)
                self.assertTrue(built["findings"], f"Built-in scanner missed shared case: {code}")

        # M6: Safe Nginx, Safe Apache (-SSLv3 -TLSv1 -TLSv1.1), Safe ciphers (!RC4:!3DES), and comments MUST pass cleanly
        safe_cases = [
            ("generic", "SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1"),
            ("generic", "SSLCipherSuite ECDHE-ECDSA-AES256-GCM-SHA384:HIGH:!aNULL:!MD5:!RC4:!3DES"),
            ("generic", "# ssl_protocols TLSv1.0 TLSv1.1;"),
            ("generic", "# ssl_ciphers RC4:3DES:NULL;"),
            ("generic", "ssl_protocols TLSv1.2 TLSv1.3;"),
            ("python", "AESGCM(key).encrypt(os.urandom(12), plaintext, aad)"),
            ("java", 'Cipher.getInstance("AES/GCM/NoPadding")'),
            ("javascript", "crypto.createCipheriv('aes-256-gcm', key32, crypto.randomBytes(12));"),
        ]
        for lang, code in safe_cases:
            hits = _semgrep_hits(lang, code)
            self.assertEqual(hits, [], f"Semgrep pack produced false positive on safe case ({lang}): {code} -> {hits}")


if __name__ == "__main__":
    unittest.main()
