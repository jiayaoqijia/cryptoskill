"""Tests for scripts/validate_skill.py (standard library only).

Run with:  python -m unittest discover -s tests
"""

import importlib.util
import unittest
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "validate_skill.py"
_spec = importlib.util.spec_from_file_location("validate_skill", _SCRIPT)
validate_skill = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validate_skill)


def _frontmatter(*lines: str) -> str:
    return "\n".join(["---", *lines, "---", "# body"])


class ParseFrontmatterTests(unittest.TestCase):
    def test_quoted_empty_name_is_empty(self):
        for quoted in ('""', "''"):
            fields = validate_skill._parse_frontmatter(_frontmatter(f"name: {quoted}"))
            self.assertEqual(fields["name"], "")

    def test_quotes_do_not_count_towards_value(self):
        fields = validate_skill._parse_frontmatter(
            _frontmatter('name: "my-skill"', "description: 'short one'")
        )
        self.assertEqual(fields["name"], "my-skill")
        self.assertEqual(fields["description"], "short one")

    def test_unquoted_and_unbalanced_values_are_kept(self):
        fields = validate_skill._parse_frontmatter(
            _frontmatter("name: my-skill", 'description: say "hi" to it')
        )
        self.assertEqual(fields["name"], "my-skill")
        self.assertEqual(fields["description"], 'say "hi" to it')


if __name__ == "__main__":
    unittest.main()
