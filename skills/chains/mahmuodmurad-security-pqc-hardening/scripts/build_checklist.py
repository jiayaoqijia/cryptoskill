#!/usr/bin/env python3
"""Regenerate references/00-master-checklist.md and the rule rows of templates/coverage-matrix.md
from the layer files (01-08), then audit the skill.

Checks: rule heading format, Rule/Why/Verify/Ref present, ID prefix matches its file, no duplicate IDs,
no reference to an undefined ID in any .md/.py/.sh/.yml/.json file, and master checklist == layer files
== coverage matrix in both directions.

Usage:
  python scripts/build_checklist.py [REPO_DIR]           # regenerate + audit
  python scripts/build_checklist.py [REPO_DIR] --check   # audit only; fail if generated files are stale (CI)
"""
import argparse, collections, pathlib, re, sys

_ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
_ap.add_argument("repo", nargs="?", default=str(pathlib.Path(__file__).resolve().parent.parent))
_ap.add_argument("--check", action="store_true", help="don't write; fail if generated files differ")
ARGS = _ap.parse_args()
repo = pathlib.Path(ARGS.repo)
stale = []


def emit(path, content):
    """Write generated content, or in --check mode record that it is stale."""
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == content:
        return
    if ARGS.check:
        stale.append(path.relative_to(repo).as_posix())
    else:
        path.write_text(content, encoding="utf-8", newline="\n")

ref = repo / "references"
LAYERS = [
    ("01-cross-cutting.md", "Cross-cutting", "XC"),
    ("02-mobile.md", "Mobile", "MOB"),
    ("03-web-frontend.md", "Web frontend", "FE"),
    ("04-backend-api.md", "Backend / API", "API"),
    ("05-servers-infra.md", "Servers / infra", "SRV"),
    ("06-databases.md", "Databases", "DB"),
    ("07-pqc.md", "Post-quantum crypto", "PQC"),
    ("08-verification-ci.md", "Verification / CI", "VER"),
]
HEAD = re.compile(r"^#### ([A-Z]+(?:-[A-Z0-9]+)+-\d{2}) · (MUST|SHOULD|MAY)\b ?(.*)$")
ID_ANY = re.compile(r"\b(?:XC|MOB|FE|API|SRV|DB|PQC|VER)-[A-Z0-9]+-\d{2}\b")

def esc(s):
    return s.replace("|", "\\|").strip()

rules = []          # (id, level, scope, rule, ref, file, layer)
errors = []
for fname, layer, prefix in LAYERS:
    text = (ref / fname).read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^(?=#### )", text)
    for b in blocks:
        first = b.splitlines()[0] if b.strip() else ""
        m = HEAD.match(first)
        if not first.startswith("#### "):
            continue
        if not m:
            errors.append(f"{fname}: malformed rule heading: {first}")
            continue
        rid, level, scope = m.group(1), m.group(2), m.group(3).strip(" ·")
        if not rid.startswith(prefix + "-"):
            errors.append(f"{fname}: {rid} has wrong prefix for this file")
        fields = {}
        for key in ("Rule", "Why", "Verify", "Ref"):
            fm = re.search(r"\*\*" + key + r":\*\*\s*(.+)", b)
            if not fm:
                errors.append(f"{rid}: missing **{key}:**")
            else:
                fields[key] = fm.group(1).strip()
        rules.append((rid, level, scope, fields.get("Rule", ""), fields.get("Ref", ""), fname, layer))

# duplicates
cnt = collections.Counter(r[0] for r in rules)
for rid, n in cnt.items():
    if n > 1:
        errors.append(f"duplicate rule ID {rid} ({n}x)")
defined = set(cnt)

# cross-references to undefined IDs anywhere in the repo's text files
for p in sorted(repo.rglob("*")):
    if ".git" in p.parts or not p.is_file() or p.suffix not in {".md", ".py", ".sh", ".yml", ".yaml", ".json"}:
        continue
    if p.name == "00-master-checklist.md":
        continue
    for rid in set(ID_ANY.findall(p.read_text(encoding="utf-8"))):
        if rid not in defined:
            errors.append(f"{p.relative_to(repo).as_posix()} references undefined ID {rid}")

# ---- write master checklist
out = []
out.append("# 00 — Master checklist (every rule, unique IDs)\n")
out.append("> **Generated from the layer files** `01`–`08`. Each ID here exists in exactly one layer file, and every rule in the layer files is listed here (1:1).")
out.append("> Do not edit rules here. Edit the layer file, then regenerate or update this table (see CONTRIBUTING.md).")
out.append("> Levels follow RFC 2119. Scope empty = applies to the whole layer. Open the layer file for **Why**, **Verify** and full context.\n")
by_layer = collections.OrderedDict((l, []) for _, l, _ in LAYERS)
for r in rules:
    by_layer[r[6]].append(r)
out.append("## Totals\n")
out.append("| Layer | File | Rules | MUST | SHOULD | MAY |")
out.append("|---|---|---|---|---|---|")
for fname, layer, _ in LAYERS:
    rs = by_layer[layer]
    c = collections.Counter(r[1] for r in rs)
    out.append(f"| {layer} | `references/{fname}` | {len(rs)} | {c['MUST']} | {c['SHOULD']} | {c['MAY']} |")
c = collections.Counter(r[1] for r in rules)
out.append(f"| **All** | | **{len(rules)}** | **{c['MUST']}** | **{c['SHOULD']}** | **{c['MAY']}** |\n")
for fname, layer, _ in LAYERS:
    out.append(f"## {layer} — `references/{fname}`\n")
    out.append("| ID | Level | Scope | Rule | Standard reference |")
    out.append("|---|---|---|---|---|")
    for rid, level, scope, rule, refs, _, _ in by_layer[layer]:
        out.append(f"| {rid} | {level} | {esc(scope)} | {esc(rule)} | {esc(refs)} |")
    out.append("")
master_text = "\n".join(out)
emit(ref / "00-master-checklist.md", master_text)

# ---- inject ID table into coverage matrix template
cm = repo / "templates" / "coverage-matrix.md"
if cm.exists():
    t = cm.read_text(encoding="utf-8")
    start, end = "<!-- BEGIN RULE ROWS (generated) -->", "<!-- END RULE ROWS (generated) -->"
    if start in t and end in t:
        rows = []
        for fname, layer, _ in LAYERS:
            rows.append(f"\n### {layer}\n")
            rows.append("| ID | Level | Scope | Status | Evidence / reason | Compliance | Notes |")
            rows.append("|---|---|---|---|---|---|---|")
            for rid, level, scope, *_ in by_layer[layer]:
                rows.append(f"| {rid} | {level} | {esc(scope)} |  |  |  |  |")
        new = t.split(start)[0] + start + "\n" + "\n".join(rows) + "\n\n" + end + t.split(end)[1]
        emit(cm, new)
        cm_ids = set(ID_ANY.findall(new.split(start)[1].split(end)[0]))
        if cm_ids != defined:
            errors.append(f"coverage matrix mismatch: missing={sorted(defined-cm_ids)} extra={sorted(cm_ids-defined)}")
    else:
        errors.append("coverage-matrix.md lacks generated-rows markers")

# ---- audit master <-> layers both directions (re-read written file)
master_ids = set(re.findall(r"^\| ((?:XC|MOB|FE|API|SRV|DB|PQC|VER)-[A-Z0-9]+-\d{2}) \|", master_text, re.M))
for s in stale:
    errors.append(f"{s} is out of date: run python scripts/build_checklist.py and commit the result")
if master_ids != defined:
    errors.append(f"master mismatch: missing={sorted(defined-master_ids)} extra={sorted(master_ids-defined)}")

print(f"rules: {len(rules)}  MUST={c['MUST']} SHOULD={c['SHOULD']} MAY={c['MAY']}")
for fname, layer, _ in LAYERS:
    print(f"  {layer:22s} {len(by_layer[layer])}")
print("ERRORS:" if errors else "AUDIT PASSED: master checklist == layer files == coverage matrix (both directions)")
for e in errors:
    print("  -", e)
sys.exit(1 if errors else 0)
