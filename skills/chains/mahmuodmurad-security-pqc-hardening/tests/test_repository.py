# pqc-scan: ignore-file
"""Repository integrity checks for the skill. Run: python -m unittest discover -s tests -v"""
import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def read(rel):
    with open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as fh:
        return fh.read()


class SkillPackageTest(unittest.TestCase):
    def test_skill_frontmatter(self):
        text = read("SKILL.md")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        fm = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
        self.assertEqual(fm["name"].strip(), "security-pqc-hardening")
        self.assertRegex(fm["name"].strip(), r"^[a-z0-9-]{1,64}$")
        desc = fm["description"].strip()
        self.assertTrue(0 < len(desc) <= 1024, "description must be 1-1024 characters")
        self.assertNotIn("<", desc)

    def test_skill_md_is_concise(self):
        self.assertLess(len(read("SKILL.md").splitlines()), 500)

    def test_referenced_files_exist(self):
        for rel in re.findall(r"`((?:references|templates|examples|scripts)/[\w./-]+\.(?:md|yml|py|sh))`", read("SKILL.md")):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)

    def test_plugin_manifests(self):
        plugin = json.loads(read(".claude-plugin/plugin.json"))
        market = json.loads(read(".claude-plugin/marketplace.json"))
        self.assertEqual(plugin["name"], "security-pqc-hardening")
        self.assertEqual(market["plugins"][0]["name"], plugin["name"])
        self.assertEqual(market["plugins"][0]["source"], "./")
        self.assertIn("name", market["owner"])
        changelog = read("CHANGELOG.md")
        latest = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.M).group(1)
        self.assertEqual(plugin["version"], latest)
        self.assertEqual(market["plugins"][0]["version"], latest)

    def test_rule_count_in_readme_matches_checklist(self):
        total = re.search(r"\| \*\*All\*\* \| \| \*\*(\d+)\*\*", read("references/00-master-checklist.md")).group(1)
        readme = read("README.md")
        for n in re.findall(r"(\d{3}) (?:concrete, checkable )?rules", readme):
            self.assertEqual(n, total, "README rule count is stale")
        for name in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
            for n in re.findall(r"(\d{3}) checkable", read(name)):
                self.assertEqual(n, total, f"{name} rule count is stale")

    def test_checklist_in_sync(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_checklist.py"), ROOT, "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_scripts_carry_version(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import pqc_scan  # noqa: E402
        latest = re.search(r"^## \[(\d+\.\d+\.\d+)\]", read("CHANGELOG.md"), re.M).group(1)
        self.assertEqual(pqc_scan.__version__, latest)


if __name__ == "__main__":
    unittest.main()
