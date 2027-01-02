#!/usr/bin/env python3
"""Reference and version integrity check for the NEXORA skill tree.

Checks, in order:
  1. Every module path referenced from any Markdown file exists on disk.
  2. Every module file is reachable from README.md or SKILL.md, so the maps stay complete.
  3. README.md, SKILL.md and CHANGELOG.md agree on the current version.

Usage:
    python3 tests/check_references.py

Exit code 0 means clean. Exit code 1 means at least one problem was printed.
Standard library only, no dependencies, no network.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE_DIRS = (
    "agents",
    "core",
    "editorial",
    "engines",
    "evaluation",
    "security",
    "templates",
    "tests",
    "workflows",
)
ROOT_FILES = ("SKILL.md", "README.md", "CHANGELOG.md")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
CODE_RE = re.compile(r"`([^`\n]+?\.(?:md|py))`")
VERSION_IN_TEXT_RE = re.compile(r"(?:Version:|System v)(\d+\.\d+\.\d+|\d+\.\d+)")


def module_files() -> list[Path]:
    found = []
    for directory in MODULE_DIRS:
        base = ROOT / directory
        if not base.is_dir():
            continue
        found.extend(sorted(p for p in base.rglob("*") if p.is_file()))
    return found


def normalise(raw: str) -> str | None:
    value = raw.strip()
    if "://" in value or value.startswith("#") or value.startswith("mailto:"):
        return None
    value = value.split("#", 1)[0]
    if "*" in value:
        return None
    if value.startswith("./"):
        value = value[2:]
    if not value.endswith((".md", ".py")):
        return None
    first = value.split("/", 1)[0]
    if first in MODULE_DIRS or value in ROOT_FILES or "/" not in value:
        return value
    return None


def resolve(origin: Path, ref: str) -> Path | None:
    """Resolve a reference from the referencing file's directory first, then from the repo root."""
    for base in (origin.parent, ROOT):
        candidate = (base / ref).resolve()
        if candidate.exists():
            return candidate
    return None


def references(text: str) -> set[str]:
    found: set[str] = set()
    for match in LINK_RE.findall(text):
        norm = normalise(match)
        if norm:
            found.add(norm)
    for match in CODE_RE.findall(text):
        norm = normalise(match)
        if norm:
            found.add(norm)
    return found


def main() -> int:
    problems: list[str] = []
    md_files = sorted(ROOT.rglob("*.md"))
    md_files = [p for p in md_files if ".git" not in p.parts]

    all_refs: set[str] = set()
    for path in md_files:
        text = path.read_text(encoding="utf-8")
        refs = references(text)
        all_refs |= refs
        for ref in sorted(refs):
            if resolve(path, ref) is None:
                problems.append(f"missing target: {ref} (referenced in {path.relative_to(ROOT)})")

    maps = ""
    for name in ("README.md", "SKILL.md"):
        candidate = ROOT / name
        if candidate.exists():
            maps += candidate.read_text(encoding="utf-8")

    for path in module_files():
        rel = path.relative_to(ROOT).as_posix()
        if rel.endswith(".py"):
            continue
        if rel not in maps:
            problems.append(f"unmapped module: {rel} is not mentioned in README.md or SKILL.md")

    readme = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").exists() else ""
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8") if (ROOT / "SKILL.md").exists() else ""
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8") if (ROOT / "CHANGELOG.md").exists() else ""

    readme_version = re.search(r"Version:\s*(\d+\.\d+\.\d+|\d+\.\d+)", readme)
    skill_version = re.search(r"System v(\d+\.\d+\.\d+|\d+\.\d+)", skill)
    changelog_version = re.search(r"##\s*(\d+\.\d+\.\d+|\d+\.\d+)", changelog)

    versions = {
        "README.md": readme_version.group(1) if readme_version else None,
        "SKILL.md": skill_version.group(1) if skill_version else None,
        "CHANGELOG.md": changelog_version.group(1) if changelog_version else None,
    }
    present = {name: value for name, value in versions.items() if value}
    if len(set(present.values())) > 1:
        rendered = ", ".join(f"{name}={value}" for name, value in versions.items())
        problems.append(f"version mismatch: {rendered}")

    checked = len(all_refs)
    if problems:
        print(f"FAIL: {len(problems)} problem(s) across {checked} referenced paths")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print(f"OK: {checked} referenced paths resolve, every module is mapped, versions agree ({present.get('README.md')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
