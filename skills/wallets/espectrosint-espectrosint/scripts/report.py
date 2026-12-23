#!/usr/bin/env python3
"""Turn a case folder into one HTML file that opens offline, on any screen.

Usage:
  report.py FOLDER                 (writes FOLDER/report.html)
  report.py FOLDER --out FILE
  report.py FOLDER --no-credit     (leaves out the line naming this skill)

The page has no scripts and loads nothing from the network.
Standard library only. Python 3.9+.
"""
import argparse
import os
import sys
import urllib.parse
from html import escape

from case import read

CREDIT = "https://espectrosint.com/?utm_source=skill&utm_medium=report"
FOUND = ("confirmed", "probable", "candidate")
LABEL = 30  # characters of a name shown inside the drawing
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

CSS = """/* Hallmark · checked form · scope: app · theme: none (system face) · reference: OpenSanctions fact sheet */
/* Hallmark · pre-emit critique: P4 H4 E4 S4 R5 V3 · weakest: V, a fact sheet is a familiar form; the graded connection map is what sets it apart */
/* System face on purpose: the file opens offline and carries names in any script. */
:root {
  color-scheme: light dark;
  --font: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif;
  --font-code: ui-monospace, Menlo, Consolas, monospace;
  --ground: oklch(95.5% .006 130); --card: oklch(99.4% .003 130); --rule: oklch(88% .008 130);
  --ink: oklch(24% .015 130); --muted: oklch(47% .015 130); --edge: oklch(60% .015 130);
  --accent: oklch(44% .115 135); --accent-ink: oklch(99% .003 130);
  --space-1: 4px; --space-2: 8px; --space-3: 12px; --space-4: 16px; --space-6: 24px; --space-8: 32px;
  --small: 14px; --body: 16px; --head: 20px; --title: 30px;
}
@media (prefers-color-scheme: dark) { :root {
  --ground: oklch(17% .006 130); --card: oklch(21.5% .007 130); --rule: oklch(32% .01 130);
  --ink: oklch(95% .006 130); --muted: oklch(73% .012 130); --edge: oklch(58% .015 130);
  --accent: oklch(84% .19 128); --accent-ink: oklch(20% .03 130);
} }
* { box-sizing: border-box; }
html, body { overflow-x: clip; }
body { margin: 0; background: var(--ground); color: var(--ink); font: var(--body)/1.5 var(--font); }
h1, h2, p, ul { margin: 0; padding: 0; }
h1 { font-size: var(--title); line-height: 1.2; overflow-wrap: break-word; min-width: 0; text-wrap: balance; }
h2 { font-size: var(--head); line-height: 1.3; margin-bottom: var(--space-1); }
li { list-style: none; }
a { color: inherit; text-decoration-color: var(--edge); text-underline-offset: 3px; cursor: pointer; }
a:hover { text-decoration-color: currentColor; text-decoration-thickness: 2px; }
a:active { color: var(--accent); }
summary { cursor: pointer; }
summary:hover { color: var(--ink); }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; border-radius: 4px; }
.page { max-width: 1120px; margin: 0 auto; padding: var(--space-8) var(--space-6);
  display: grid; grid-template-columns: minmax(0, 1fr) 184px; gap: var(--space-4) var(--space-6); align-items: start; }
.sections { display: grid; gap: var(--space-4); min-width: 0; grid-column: 1; }
.card { background: var(--card); border: 1px solid var(--rule); border-radius: 12px; padding: var(--space-6);
  min-width: 0; scroll-margin-top: var(--space-4); }
.top { display: grid; gap: var(--space-4); justify-items: start; }
.answer { font-size: 18px; max-width: 65ch; overflow-wrap: break-word; }
.about { max-width: 65ch; overflow-wrap: break-word; }
.small { font-size: var(--small); color: var(--muted); }
nav { position: sticky; top: var(--space-8); grid-column: 2; grid-row: 1 / span 2; }
nav a { display: flex; justify-content: space-between; gap: var(--space-3); padding: var(--space-2) var(--space-3);
  text-decoration: none; border-radius: 8px; font-size: var(--small); }
nav a:hover { background: var(--card); }
nav b { font-weight: 400; color: var(--muted); font-variant-numeric: tabular-nums; }
.grade { display: inline-block; font-size: var(--small); line-height: 1.4; padding: 1px var(--space-2);
  border-radius: 4px; border: 1px solid var(--edge); white-space: nowrap; }
.confirmed { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.candidate { border-style: dashed; }
.row { display: grid; grid-template-columns: 104px minmax(0, 1fr) 176px; gap: var(--space-1) var(--space-4);
  padding: var(--space-4) 0; border-bottom: 1px solid var(--rule); }
.row:last-child { border-bottom: 0; padding-bottom: 0; }
.plain { grid-template-columns: minmax(0, 1fr) 176px; }
.dated { grid-template-columns: 104px minmax(0, 1fr) auto; }
.steps { grid-template-columns: minmax(0, 1fr); }
.fact { overflow-wrap: anywhere; }
.why { max-width: 65ch; }
.source { overflow-wrap: anywhere; }
.source span { display: block; }
.source code { display: block; font: 12px/1.5 var(--font-code); padding-top: var(--space-1); }
time { font-variant-numeric: tabular-nums; white-space: nowrap; }
svg { display: block; max-width: 100%; height: auto; margin-top: var(--space-6); }
svg text { font: 14px var(--font); fill: var(--ink); }
svg rect { fill: var(--card); stroke: var(--edge); }
svg .target rect { fill: var(--ink); stroke: var(--ink); }
svg .target text { fill: var(--card); }
.edge { fill: none; stroke-linejoin: round; stroke: var(--edge); stroke-width: 1.5; }
.edge.confirmed { stroke: var(--accent); stroke-width: 2.5; }
.edge.probable { stroke: var(--accent); stroke-width: 2; stroke-dasharray: 8 5; }
.edge.candidate { stroke-dasharray: 2 5; }
.tall { display: none; }
.legend { display: flex; flex-wrap: wrap; gap: var(--space-2) var(--space-6); margin-top: var(--space-4); }
.legend li { display: flex; align-items: center; gap: var(--space-2); }
.legend svg { margin: 0; }
@media (max-width: 860px) {
  .page { grid-template-columns: minmax(0, 1fr); gap: var(--space-4); }
  nav { position: static; grid-area: auto; display: flex; flex-wrap: wrap; gap: 0 var(--space-1); }
  nav a { min-height: 44px; align-items: center; }
}
@media (max-width: 620px) {
  :root { --title: 25px; --head: 18px; }
  .page { padding: var(--space-4); }
  .card { padding: var(--space-4); }
  .answer { font-size: 17px; }
  .row { grid-template-columns: minmax(0, 1fr); justify-items: start; }
  .source { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--space-4); }
  .source > a, summary { padding: var(--space-3) 0; }
  .source details[open] { flex-basis: 100%; }
  .wide { display: none; }
  .tall { display: block; }
}
@media print {
  :root { color-scheme: light; --ground: oklch(99.4% .005 130); --card: oklch(99.4% .005 130);
    --rule: oklch(80% .008 130); --edge: oklch(55% .015 130); --ink: oklch(20% .015 130); --muted: oklch(40% .015 130);
    --accent: oklch(44% .115 135); --accent-ink: oklch(99.4% .005 130); }
  .page { display: block; padding: 0; }
  nav { display: none; }
  body, .card { background: none; }
  .card { border: 0; padding: var(--space-4) 0; }
  .row, svg { break-inside: avoid; }
  h2 { break-after: avoid; }
  .grade, svg { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
}
"""


def day(value):
    """'2024-05-31 10:00 UTC' or '2024-05' in a form nobody misreads."""
    parts = value.split(" ")[0].split("-")
    if len(parts) > 1:
        parts[1] = MONTHS[int(parts[1]) - 1]
    if len(parts) > 2:
        parts[2] = str(int(parts[2]))
    return '<time datetime="%s">%s</time>' % (escape(value.split(" ")[0]), escape(" ".join(reversed(parts))))


def grade(name):
    return '<span class="grade %s">%s</span>' % (name, name)


def source(entry):
    if entry["grade"] == "unverified" and "source" not in entry:
        return ""  # nothing was tried
    out = ""
    url = entry.get("source")
    if url:
        host = urllib.parse.urlsplit(url).netloc.split("@")[-1]
        out = '<a href="%s" rel="noopener noreferrer">%s</a> ' % (
            escape(url), escape(host[4:] if host.startswith("www.") else host))
    if "sha256" in entry:
        out += "<details><summary>Saved %s</summary><code>%s</code><code>SHA-256 %s</code></details>" % (
            day(entry["checked"]), escape(entry["checked"]), entry["sha256"])
    else:
        out += "<span>%s %s</span>" % (
            "Tried" if entry["grade"] == "unverified" else "Checked", day(entry["checked"]))
    if "no_copy" in entry:
        out += "<span>No copy: %s</span>" % escape(entry["no_copy"])
    return '<div class="source small">%s</div>' % out


def fact(entry, why=True):
    return '<div class="fact"><p>%s</p>%s</div>' % (
        escape(entry["fact"]), '<p class="why small">%s</p>' % escape(entry["why"]) if why else "")


# ---------- the connection map ----------

def tree(pairs, target):
    """Walk the links outward from the target. Return [(name, depth, parent)]."""
    names = list(dict.fromkeys(n for a, b, _ in pairs for n in (a, b)))
    names.sort(key=lambda n: n.casefold() != target.casefold())
    near = {n: [b if a == n else a for a, b, _ in pairs if n in (a, b)] for n in names}
    parent, depth = {}, {}
    for root in names:
        if root in depth:
            continue
        depth[root], parent[root], queue = 0, None, [root]
        while queue:
            here = queue.pop(0)
            for n in near[here]:
                if n not in depth:
                    depth[n], parent[n] = depth[here] + 1, here
                    queue.append(n)
    order = []

    def visit(n):
        order.append((n, depth[n], parent[n]))
        for child in names:
            if parent[child] == n:
                visit(child)
    for root in names:
        if parent[root] is None:
            visit(root)
    return order


def short(name):
    return name if len(name) <= LABEL else name[:LABEL - 1] + "…"


def box_width(name):
    return 24 + sum(14 if ord(c) > 0x2E7F else 8 for c in short(name))


def place(order, wide):
    """Return {name: (x, y)}. Wide spreads the levels in columns; tall indents them."""
    if not wide:
        return {n: (level * 24, i * 48) for i, (n, level, _) in enumerate(order)}
    columns = {}
    for n, level, _ in order:
        columns[level] = max(columns.get(level, 0), box_width(n))
    left = {level: sum(w + 56 for i, w in columns.items() if i < level) for level in columns}
    y, spots = 0, {}
    for n, level, _ in reversed(order):
        children = [spots[c][1] for c, _, parent in order if parent == n]
        if children:
            spots[n] = (left[level], (children[0] + children[-1]) / 2)
        else:
            spots[n], y = (left[level], y), y - 48
    return {n: (x, spot_y - y - 48) for n, (x, spot_y) in spots.items()}


def draw(pairs, target, wide):
    order = tree(pairs, target)
    spots = place(order, wide)
    parent = {n: p for n, _, p in order}
    level = {n: depth for n, depth, _ in order}
    edge = {}  # where the boxes of each level end
    for n, (x, _) in spots.items():
        edge[level[n]] = max(edge.get(level[n], 0), x + box_width(n))
    right = max(edge.values())
    lines = []
    for a, b, name in pairs:
        if (level[a], spots[a][1]) > (level[b], spots[b][1]):
            a, b = b, a
        (ax, ay), (bx, by) = spots[a], spots[b]
        ay, by = ay + 18, by + 18
        gap = edge[level[a]]
        if wide and level[a] == level[b]:
            path = "M%g %gH%gC%g %g %g %g %g %gH%g" % (
                ax + box_width(a), ay, gap, gap + 26, ay, gap + 26, by, gap, by, bx + box_width(b))
        elif wide:
            path = "M%g %gH%gC%g %g %g %g %g %g" % (ax + box_width(a), ay, gap, gap + 28, ay, bx - 28, by, bx, by)
        elif parent[b] == a:
            path = "M%g %gV%gH%g" % (ax + 12, ay + 18, by, bx)
        else:  # a second connection goes round the outside, in a lane of its own
            right += 14
            path = "M%g %gH%gV%gH%g" % (ax + box_width(a), ay, right, by, bx + box_width(b))
        lines.append('<path class="edge %s" d="%s"/>' % (name, path))
    if wide and any(level[a] == level[b] == max(edge) for a, b, _ in pairs):
        right += 26
    boxes = []
    for n, (x, y) in spots.items():
        boxes.append('<g%s><title>%s</title><rect x="%g" y="%g" width="%g" height="36" rx="6"/>'
                     '<text x="%g" y="%g">%s</text></g>' % (
                         ' class="target"' if n.casefold() == target.casefold() else "",
                         escape(n), x, y, box_width(n), x + 12, y + 23, escape(short(n))))
    width = right + 3
    height = max(y for _, y in spots.values()) + 38
    said = "; ".join("%s to %s, %s" % p for p in pairs)
    return '<svg class="%s" role="img" aria-label="%s" width="%g" height="%g" viewBox="-1 -1 %g %g">%s</svg>' % (
        "wide" if wide else "tall", escape(said), width, height, width, height, "".join(lines + boxes))


# ---------- the page ----------

def page(case, credit=True):
    target = case["target"]
    by_grade = {}
    for entry in case["findings"]:
        by_grade.setdefault(entry["grade"], []).append(entry)
    found = [e for g in FOUND for e in by_grade.get(g, [])]
    dated = sorted((e for e in found if "when" in e and e["grade"] != "candidate"), key=lambda e: e["when"])
    strongest = {}
    for e in found:  # found runs from the strongest grade to the weakest
        if "link" in e:
            strongest.setdefault(frozenset(e["link"]), (*e["link"], e["grade"]))
    pairs = list(strongest.values())

    def rows(entries, style="", first=lambda e: "", last=source, why=True):
        return "<ul>%s</ul>" % "".join(
            '<li class="row %s">%s%s%s</li>' % (style, first(e), fact(e, why), last(e)) for e in entries)

    def none(text):
        return '<p class="small">%s</p>' % text

    def graded(entry):
        own = '<p class="small">own word</p>' if entry.get("self_declared") else ""
        return "<div>%s%s</div>" % (grade(entry["grade"]), own)

    sections = []
    if case["next"]:
        sections.append(("next", "Next steps", len(case["next"]), "<ul>%s</ul>" % "".join(
            '<li class="row steps"><p class="fact">%s</p></li>' % escape(s) for s in case["next"])))
    groups = {}
    for e in case["findings"]:  # headings keep the order they were written in
        if e["grade"] in FOUND:
            groups.setdefault(e.get("group", "Findings").strip(), [])
    for e in found:
        groups[e.get("group", "Findings").strip()].append(e)
    for i, (title, entries) in enumerate(groups.items(), 1):
        sections.append(("findings-%d" % i, escape(title), len(entries), rows(entries, first=graded)))
    if not found:
        sections.append(("findings", "Findings", 0, none("None.")))
    if pairs:
        used = [g for g in FOUND if any(p[2] == g for p in pairs)]
        legend = "".join('<li><svg width="32" height="4" aria-hidden="true"><path class="edge %s" d="M0 2H32"/></svg>%s</li>'
                         % (g, g) for g in used)
        sections.append(("connections", "Connections", len(pairs),
                         draw(pairs, target, True) + draw(pairs, target, False)
                         + '<ul class="legend small">%s</ul>' % legend))
    if dated:
        sections.append(("timeline", "Timeline", len(dated), rows(
            dated, "dated", first=lambda e: "<div>%s</div>" % day(e["when"]),
            last=lambda e: "<div>%s</div>" % grade(e["grade"]), why=False)))
    if by_grade.get("absent"):
        sections.append(("absent", "Not found", len(by_grade["absent"]), rows(by_grade["absent"], "plain")))
    if by_grade.get("rejected"):
        sections.append(("rejected", "Rejected", len(by_grade["rejected"]), rows(by_grade["rejected"], "plain")))
    gaps = by_grade.get("unverified", [])
    sections.append(("unverified", "Could not verify", len(gaps),
                     rows(gaps, "plain") if gaps else none("No failed source was recorded.")))

    menu = "".join('<a href="#%s">%s <b>%d</b></a>' % (key, title, n) for key, title, n, _ in sections)
    body = "".join('<section class="card" id="%s" aria-labelledby="h-%s"><h2 id="h-%s">%s</h2>%s</section>'
                   % (key, key, key, title, content) for key, title, _, content in sections)
    top = '<header class="card top"><h1>%s</h1><p class="small">%s</p><p class="answer">%s</p>%s%s</header>' % (
        escape(target), escape(case["question"]), escape(case.get("answer", "No answer recorded.")),
        grade(case["grade"]) if "grade" in case else "",
        '<p class="about">%s</p>' % escape(case["about"]) if case.get("about") else "")
    foot = '<footer class="small">Dates in UTC.%s</footer>' % (
        ' Made with the <a href="%s" rel="noopener noreferrer">Espectrosint skill</a>.' % escape(CREDIT) if credit else "")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            '<meta name="description" content="Findings, sources and gaps of one investigation.">'
            '<meta name="robots" content="noindex"><meta name="referrer" content="no-referrer">'
            '<title>%s: case report</title><style>%s</style></head><body><main class="page">%s'
            '<nav aria-label="Sections">%s</nav><div class="sections">%s%s</div></main></body></html>\n') % (
                escape(target), CSS, top, menu, body, foot)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--out")
    parser.add_argument("--no-credit", action="store_true")
    args = parser.parse_args()
    case = read(args.folder)
    if "answer" not in case:
        sys.exit('Write the answer first: case.py answer %s "..." --grade ...' % args.folder)
    out = args.out or os.path.join(args.folder, "report.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page(case, credit=not args.no_credit))
    print(os.path.abspath(out))
    if not any(e["grade"] == "unverified" for e in case["findings"]):
        print("No failed source is recorded. If any source blocked you or timed out, add it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
