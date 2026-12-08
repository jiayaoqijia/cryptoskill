#!/usr/bin/env python3
"""Validate Agent Skill structure, frontmatter, schemas, YAML/JSON syntax, and links."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from _common import REPO_ROOT, extract_frontmatter, load_json, load_yaml_or_json, validate_against_schema


_ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
_NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")

_REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "LICENSE",
    "NOTICE",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "ROADMAP.md",
    "agents/openai.yaml",
    "schemas/scope.schema.json",
    "schemas/inventory.schema.json",
    "schemas/finding.schema.json",
    "schemas/risk-register.schema.json",
    "schemas/report.schema.json",
    "schemas/cbom.schema.json",
    "templates/scope-manifest.yaml",
    "templates/inventory-template.json",
    "templates/risk-register-template.csv",
    "templates/cbom-template.json",
    "templates/security-report-template.md",
]


def validate_skill_repo(root: Path) -> list[str]:
    """Validate skill repository integrity and return list of error strings."""
    errors: list[str] = []

    for rel in _REQUIRED_FILES:
        if not (root / rel).is_file():
            errors.append(f"Missing required file: {rel}")

    skill_md = root / "SKILL.md"
    if skill_md.is_file():
        text = skill_md.read_text(encoding="utf-8")
        line_count = len(text.splitlines())
        if line_count >= 500:
            errors.append(f"SKILL.md exceeds 500-line limit ({line_count} lines).")
        try:
            fm, _ = extract_frontmatter(text)
            for key in fm:
                if key not in _ALLOWED_FRONTMATTER_KEYS:
                    errors.append(f"Unsupported SKILL.md frontmatter field: {key!r}")
            name = fm.get("name")
            desc = fm.get("description")
            if not isinstance(name, str) or not _NAME_RE.fullmatch(name) or "--" in name:
                errors.append(f"Invalid skill name in frontmatter: {name!r}")
            if not isinstance(desc, str) or not desc.strip():
                errors.append("Missing or empty description in SKILL.md frontmatter.")
            elif len(desc) > 1024:
                errors.append(f"SKILL.md description exceeds 1024 characters ({len(desc)}).")
        except Exception as exc:
            errors.append(f"Failed parsing SKILL.md frontmatter: {exc}")

    openai_yaml = root / "agents" / "openai.yaml"
    if openai_yaml.is_file():
        try:
            oai = load_yaml_or_json(openai_yaml)
            if not isinstance(oai, dict) or "interface" not in oai or "policy" not in oai:
                errors.append("agents/openai.yaml must define top-level 'interface' and 'policy' mappings.")
        except Exception as exc:
            errors.append(f"Invalid YAML in agents/openai.yaml: {exc}")

    # Validate all JSON and YAML files parse cleanly
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in (".git", "__pycache__", ".venv") for part in path.parts):
            continue
        suffix = path.suffix.lower()
        rel = path.relative_to(root).as_posix()
        if suffix == ".json":
            try:
                load_json(path)
            except Exception as exc:
                errors.append(f"Invalid JSON in {rel}: {exc}")
        elif suffix in (".yaml", ".yml"):
            try:
                load_yaml_or_json(path)
            except Exception as exc:
                errors.append(f"Invalid YAML in {rel}: {exc}")

    # Validate relative Markdown links in core docs
    md_dirs = [
        root / "SKILL.md",
        root / "README.md",
        root / "CONTRIBUTING.md",
        root / "SECURITY.md",
        root / "ROADMAP.md",
        root / "CHANGELOG.md",
        root / "rules" / "README.md",
        root / "templates" / "security-report-template.md",
    ]
    for folder in ("references", "workflows", "integrations"):
        folder_path = root / folder
        if folder_path.is_dir():
            md_dirs.extend(sorted(folder_path.glob("*.md")))

    for md_file in md_dirs:
        if not md_file.is_file():
            continue
        content = md_file.read_text(encoding="utf-8")
        # Strip fenced code blocks so regex doesn't check synthetic markdown examples
        stripped = re.sub(r"```[\s\S]*?```", "", content)
        for match in _MD_LINK_RE.finditer(stripped):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path_str = target.split("#", 1)[0]
            if not target_path_str:
                continue
            resolved = (md_file.parent / target_path_str).resolve()
            if not resolved.exists():
                rel_md = md_file.relative_to(root).as_posix()
                errors.append(f"Broken relative link in {rel_md}: {target!r}")

    # Validate templates against schemas
    schema_checks = [
        ("templates/inventory-template.json", "schemas/inventory.schema.json"),
        ("templates/cbom-template.json", "schemas/cbom.schema.json"),
    ]
    for data_rel, schema_rel in schema_checks:
        dp = root / data_rel
        sp = root / schema_rel
        if dp.is_file() and sp.is_file():
            errs = validate_against_schema(load_json(dp), load_json(sp))
            for err in errs:
                errors.append(f"Template {data_rel} failed {schema_rel}: {err}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the CryptoGuard Agent Skill repository.")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="Path to skill repository root.")
    args = parser.parse_args(argv)

    errors = validate_skill_repo(args.root.resolve())
    if errors:
        print(f"SKILL VALIDATION FAILED ({len(errors)} error(s)):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("SKILL VALIDATION PASSED: frontmatter, schemas, YAML/JSON files, and markdown links are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
