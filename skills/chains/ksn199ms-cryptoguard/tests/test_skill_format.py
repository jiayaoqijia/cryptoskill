"""Tests for SKILL.md format compliance, frontmatter, references, and stdlib YAML parser."""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import validate_skill  # noqa: E402


class TestSkillFormat(unittest.TestCase):
    def test_validate_skill_repo_passes(self) -> None:
        errors = validate_skill.validate_skill_repo(REPO_ROOT)
        self.assertEqual(errors, [], f"Skill validation failed: {errors}")

    def test_skill_frontmatter_portable_fields_only(self) -> None:
        fm, body = _common.extract_frontmatter((REPO_ROOT / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(set(fm.keys()), {"name", "description"})
        self.assertEqual(fm["name"], "cryptoguard")
        self.assertLessEqual(len(fm["description"]), 1024)
        self.assertLess(len(body.splitlines()), 450)

    def test_stdlib_yaml_parser_without_pyyaml(self) -> None:
        with mock.patch.object(_common, "_pyyaml", None):
            fm, _ = _common.extract_frontmatter((REPO_ROOT / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(fm["name"], "cryptoguard")
            openai_cfg = _common.load_yaml_or_json(REPO_ROOT / "agents" / "openai.yaml")
            self.assertEqual(openai_cfg["policy"]["allow_implicit_invocation"], True)
            scope = _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-valid-network.yaml")
            self.assertEqual(scope["targets"]["endpoints"][0]["host"], "staging-api.example.test")
            errors = validate_skill.validate_skill_repo(REPO_ROOT)
            self.assertEqual(errors, [], f"Stdlib-only repo validation failed: {errors}")

    def test_python_310_fstring_and_stdlib_compatibility(self) -> None:
        """Prevent Python 3.12+ f-string syntax (backslashes / reused quotes in expressions) from breaking Python 3.10 CI."""
        bs = "\\"
        for folder in ("scripts", "tests"):
            for py_file in sorted((REPO_ROOT / folder).rglob("*.py")):
                src = py_file.read_text(encoding="utf-8")
                tree = ast.parse(src, filename=str(py_file))
                for node in ast.walk(tree):
                    if isinstance(node, ast.JoinedStr):
                        seg = ast.get_source_segment(src, node) or ""
                        stripped = seg.lstrip("frbuFRBU")
                        quote = stripped[:3] if (stripped.startswith('"""') or stripped.startswith("'''")) else stripped[:1]
                        for val in node.values:
                            if isinstance(val, ast.FormattedValue):
                                expr_src = ast.get_source_segment(src, val.value) or ""
                                self.assertNotIn(
                                    bs,
                                    expr_src,
                                    f"Backslash inside f-string expression breaks Python 3.10: {py_file}:{val.lineno}",
                                )
                                self.assertNotIn(
                                    quote,
                                    expr_src,
                                    f"Reused quote inside f-string expression breaks Python 3.10: {py_file}:{val.lineno}",
                                )
                    if isinstance(node, ast.Attribute):
                        self.assertNotIn(
                            node.attr,
                            ("UTC", "batched"),
                            f"Python 3.11+ attribute {node.attr} used without 3.10 fallback in {py_file}:{node.lineno}",
                        )


if __name__ == "__main__":
    unittest.main()
