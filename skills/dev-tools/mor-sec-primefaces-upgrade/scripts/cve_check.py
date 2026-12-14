#!/usr/bin/env python3
"""CVE report for a PrimeFaces / JSF project, and before/after comparison.

  python3 cve_check.py <project> --label before [--mvn-deps deps.txt] [--osv] [--out upgrade-reports]
  python3 cve_check.py --compare upgrade-reports/cve-before.json upgrade-reports/cve-after.json [--out upgrade-reports]
  python3 cve_check.py --self-test

Matches dependencies against references/cve-catalog.json (curated floor) and, with --osv, cross-checks
every resolved coordinate against OSV.dev. Only public package coordinates are sent to OSV.
Statuses: AFFECTED, NOT AFFECTED, NOT PRESENT, UNKNOWN. Config and code findings that bear on
exploitability are listed as evidence; judging them is left to the reader.
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import PUBLIC_DEFAULTS, find_dependencies, in_range, rel, vkey, walk, web_configs  # noqa: E402

CATALOG = Path(__file__).resolve().parent.parent / 'references' / 'cve-catalog.json'
OSV = 'https://api.osv.dev/v1'
RANK = {'AFFECTED': 5, 'UNKNOWN': 3, 'NOT AFFECTED': 2, 'NOT PRESENT': 1}
OPEN = {'AFFECTED'}


def _post(url, payload, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _get(url, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def range_text(affected):
    parts = []
    for r in affected:
        lo = f">= {r['introduced']}" if r.get('introduced') else ''
        hi = f"< {r['fixed']}" if r.get('fixed') else (f"<= {r['last_affected']}" if r.get('last_affected') else '')
        parts.append(' '.join(x for x in (lo, hi) if x) or 'all versions')
    return '; '.join(parts) or 'not mapped'


KNOWN_DEFAULTS = PUBLIC_DEFAULTS  # setting the public default is the same as not setting it


def config_state(entry, configs, root):
    """Report what each config_check finds in this project. Evidence only: whether a finding raises or
    lowers risk differs per check, so the agent judges exploitability from these notes."""
    notes = []
    for chk in entry.get('config_checks', []):
        name = chk.get('context_param')
        if name:
            webs = [c for c in configs if 'context_params' in c]
            default = chk.get('default_value', KNOWN_DEFAULTS.get(name))
            found = [(c['file'], c['context_params'][name]) for c in webs
                     if c['context_params'].get(name) and c['context_params'][name] != default]
            if found:
                notes.append(f"`{name}` = `{found[0][1]}` in {found[0][0]} → {chk.get('if_present', '')}")
            else:
                notes.append(f"`{name}` not set{' (or left at the public default)' if default else ''} → {chk.get('if_missing', '')}")
        elif chk.get('pattern') and root:
            glob = Path(chk.get('file', '*')).name  # '**/*.xhtml' -> '*.xhtml'
            rx = re.compile(chk['pattern'])
            hits = [rel(p, root) for p in walk(root, (glob,)) if rx.search(p.read_text(errors='replace'))]
            if hits:
                notes.append(f"`{chk['pattern']}` found in {len(hits)} file(s), e.g. {hits[0]} → {chk.get('if_present', '')}")
            else:
                notes.append(f"`{chk['pattern']}` not found in {chk.get('file')} → {chk.get('if_missing', '')}")
    return notes


def evaluate(entry, deps, configs, root=None):
    pkg = entry['package'].removeprefix('bundled-in:')
    occ = [d for d in deps if d['package'] == pkg]
    if not occ:
        return {'status': 'NOT PRESENT', 'occurrences': [], 'config_notes': []}
    results = []
    for d in occ:
        if not entry.get('affected'):
            st = 'UNKNOWN'
        else:
            hits = [in_range(d['version'], r) for r in entry['affected']]
            st = 'UNKNOWN' if None in hits else ('AFFECTED' if any(hits) else 'NOT AFFECTED')
        results.append({'version': d['version'] or d.get('raw_version'), 'source': d['source'], 'status': st})
    status = max((r['status'] for r in results), key=RANK.get)
    notes = config_state(entry, configs, root) if status == 'AFFECTED' else []
    return {'status': status, 'occurrences': results, 'config_notes': notes}


def osv_check(deps):
    coords = sorted({(d['package'], d['version']) for d in deps
                     if d['version'] and vkey(d['version']) and not d['package'].startswith('?:')})
    if not coords:
        return {'queried': False, 'error': 'no resolved coordinates', 'by_coord': {}}
    try:
        res = _post(f'{OSV}/querybatch', {'queries': [
            {'package': {'ecosystem': 'Maven', 'name': g}, 'version': v} for g, v in coords]})
    except Exception as e:  # network off, proxy, rate limit: report, don't fail the scan
        return {'queried': False, 'error': f'{type(e).__name__}: {e}', 'by_coord': {}}
    by_coord, details = {}, {}
    for (g, v), r in zip(coords, res.get('results', [])):
        ids = [x['id'] for x in r.get('vulns', [])]
        for vid in ids:
            if vid not in details and len(details) < 150:
                try:
                    j = _get(f'{OSV}/vulns/{vid}')
                    details[vid] = {'aliases': j.get('aliases', []), 'summary': j.get('summary') or (j.get('details') or '')[:160]}
                except Exception as e:
                    details[vid] = {'aliases': [], 'summary': f'(details unavailable: {e})'}
        by_coord[f'{g}@{v}'] = [dict(id=vid, **details.get(vid, {'aliases': [], 'summary': ''})) for vid in ids]
    return {'queried': True, 'error': None, 'by_coord': by_coord}


def scan(project, label, mvn_deps=None, use_osv=False, catalog=CATALOG):
    cat = json.loads(Path(catalog).read_text())
    deps = find_dependencies(project, mvn_deps)
    configs = web_configs(project)
    results = []
    for e in cat['entries']:
        ev = evaluate(e, deps, configs, project)
        results.append({k: e.get(k) for k in ('id', 'aliases', 'package', 'severity', 'cvss', 'kev', 'summary',
                                               'preconditions', 'verify', 'references')}
                       | {'affected_range': range_text(e.get('affected', []))} | ev)
    # The catalogue repeats a CVE once per coordinate (e.g. Mojarra under three groupIds): report it once.
    merged = {}
    for r in results:
        m = merged.get(r['id'])
        if m is None:
            merged[r['id']] = r
            continue
        m['occurrences'] += r['occurrences']
        m['config_notes'] += [n for n in r['config_notes'] if n not in m['config_notes']]
        if r['status'] != 'NOT PRESENT':
            m['package'] = r['package'] if m['status'] == 'NOT PRESENT' else f"{m['package']}, {r['package']}"
            m['affected_range'] = r['affected_range'] if m['status'] == 'NOT PRESENT' else m['affected_range']
        if RANK[r['status']] > RANK[m['status']]:
            m['status'] = r['status']
    results = list(merged.values())
    osv = osv_check(deps) if use_osv else {'queried': False, 'error': 'not requested (--osv)', 'by_coord': {}}
    osv_only = []
    if osv['queried']:
        known = {}
        for r in results:
            for i in [r['id']] + (r.get('aliases') or []):
                known[i] = r
        for coord, vulns in osv['by_coord'].items():
            for v in vulns:
                ids = [v['id']] + v.get('aliases', [])
                match = next((known[i] for i in ids if i in known), None)
                if match:
                    match.setdefault('osv_confirms', []).append(coord)
                else:
                    osv_only.append({'coord': coord, **v})
        for r in results:  # catalogue says affected but OSV is silent: a disagreement worth a human look
            if r['status'] in OPEN and not r.get('osv_confirms') and not r['package'].startswith('bundled-in:'):
                r['osv_disagrees'] = True
    return {'label': label, 'generated_at': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
            'project': str(Path(project).resolve()), 'catalog_generated': cat.get('generated'),
            'transitive_included': bool(mvn_deps), 'dependencies': deps, 'results': results,
            'osv': {'queried': osv['queried'], 'error': osv['error'], 'osv_only': osv_only}}


def report_md(rep):
    res = sorted(rep['results'], key=lambda r: (-RANK[r['status']], -(r.get('cvss') or 0)))
    open_ = [r for r in res if r['status'] in OPEN]
    L = [f"# CVE report ({rep['label']}): {rep['project']}", '',
         f"Generated {rep['generated_at']}. Catalogue dated {rep['catalog_generated']}. "
         f"Transitive dependencies included: {'yes' if rep['transitive_included'] else 'NO (pass --mvn-deps)'}. "
         f"OSV cross-check: {'yes' if rep['osv']['queried'] else 'no — ' + str(rep['osv']['error'])}.", '']
    kev = [r for r in open_ if r.get('kev')]
    if kev:
        L += [f"> **Actively exploited (CISA KEV): {', '.join(r['id'] for r in kev)}.** Apply the stopgaps below now, whatever phase is chosen.", '']
    L += [f"**{len(open_)} affected**, {sum(r['status'] == 'UNKNOWN' for r in res)} unknown, "
          f"{sum(r['status'] == 'NOT AFFECTED' for r in res)} not affected, {sum(r['status'] == 'NOT PRESENT' for r in res)} not present.", '',
          '| CVE | Severity | KEV | Package @ version (where) | Affected range | Status |', '|---|---|---|---|---|---|']
    for r in res:
        if r['status'] == 'NOT PRESENT':
            continue
        where = '<br>'.join(f"{o['version']} ({o['source']})" for o in r['occurrences'])
        flag = ' ⚠ OSV silent' if r.get('osv_disagrees') else (' ✓ OSV' if r.get('osv_confirms') else '')
        L.append(f"| {r['id']} | {r.get('severity') or '?'} {r.get('cvss') or ''} | {'yes' if r.get('kev') else ''} | "
                 f"`{r['package']}` {where} | {r['affected_range']} | **{r['status']}**{flag} |")
    L += ['', '## Evidence for affected and unknown entries', '']
    for r in res:
        if r['status'] not in OPEN | {'UNKNOWN'}:
            continue
        L += [f"### {r['id']} — {r['status']}", '', r.get('summary') or '', '',
              f"- Found: {'; '.join(f'{o['version']} in {o['source']} → {o['status']}' for o in r['occurrences'])}",
              f"- Affected range: {r['affected_range']}",
              f"- Preconditions: {r.get('preconditions') or 'none recorded'}"]
        L += [f"- Config: {n}" for n in r['config_notes']]
        L += [f"- Verify: {r.get('verify') or 'n/a'}",
              f"- Sources: {', '.join(r.get('references') or [])}", '']
    if rep['osv']['osv_only']:
        L += ['## OSV-only advisories (not in the catalogue — assess each one)', '',
              '| Advisory | Aliases | Coordinate | Summary |', '|---|---|---|---|']
        for o in rep['osv']['osv_only']:
            L.append(f"| {o['id']} | {', '.join(o.get('aliases', []))} | `{o['coord']}` | {o.get('summary', '')} |")
        L.append('')
    absent = [r['id'] for r in res if r['status'] == 'NOT PRESENT']
    if absent:
        L += [f"Not present in this project: {', '.join(absent)}.", '']
    return '\n'.join(L)


def compare(before, after):
    b = {r['id']: r for r in before['results']}
    a = {r['id']: r for r in after['results']}
    for side, rep in ((b, before), (a, after)):
        for o in rep['osv']['osv_only']:
            key = next((x for x in o.get('aliases', []) if x.startswith('CVE-')), o['id'])
            side.setdefault(key, {'id': key, 'status': 'AFFECTED', 'occurrences': [{'version': o['coord'], 'source': 'OSV'}],
                                  'severity': None, 'cvss': None, 'kev': False, 'osv_only': True})
    if after['osv']['queried']:  # an OSV-only advisory OSV no longer reports, on a package still present, is fixed, not gone
        after_deps = {}
        for d in after.get('dependencies', []):
            after_deps.setdefault(d['package'], []).append({'version': f"{d['package']}@{d['version']}", 'source': d['source']})
        for cid, r in b.items():
            pkg = r['occurrences'][0]['version'].split('@')[0] if r.get('osv_only') else None
            if pkg and cid not in a and pkg in after_deps:
                a[cid] = {'id': cid, 'status': 'NOT AFFECTED', 'occurrences': after_deps[pkg]}
    rows = []
    for cid in sorted(set(b) | set(a)):
        sb = b.get(cid, {}).get('status', 'NOT PRESENT')
        sa = a.get(cid, {}).get('status', 'NOT PRESENT')
        if sb in OPEN and sa not in OPEN | {'UNKNOWN'}:
            change = 'MITIGATED'
        elif sb in OPEN and sa in OPEN:
            change = 'STILL OPEN'
        elif sb not in OPEN and sa in OPEN:
            change = 'NEW'
        elif 'UNKNOWN' in (sb, sa):
            change = 'NEEDS REVIEW'
        else:
            continue
        ver = lambda r: ', '.join(str(o['version']) for o in r.get('occurrences', [])) or '—'
        meta = a.get(cid) or b.get(cid)
        rows.append({'id': cid, 'change': change, 'before': sb, 'after': sa, 'from': ver(b.get(cid, {})),
                     'to': ver(a.get(cid, {})), 'severity': meta.get('severity'), 'cvss': meta.get('cvss'),
                     'kev': meta.get('kev'), 'package': meta.get('package', '')})
    order = {'NEW': 0, 'STILL OPEN': 1, 'NEEDS REVIEW': 2, 'MITIGATED': 3}
    rows.sort(key=lambda r: (order[r['change']], -(r['cvss'] or 0)))
    return {'before': before['label'], 'after': after['label'], 'rows': rows,
            'osv_both': before['osv']['queried'] and after['osv']['queried']}


def diff_md(d):
    c = lambda k: sum(r['change'] == k for r in d['rows'])
    L = ['# CVEs before → after', '',
         f"**{c('MITIGATED')} mitigated, {c('STILL OPEN')} still open, {c('NEW')} newly introduced, {c('NEEDS REVIEW')} need review.**",
         '' if d['osv_both'] else '> OSV was not queried for both scans; the comparison covers the curated catalogue only.', '',
         '| CVE | Change | Before | After | Version before → after | Severity | KEV |', '|---|---|---|---|---|---|---|']
    for r in d['rows']:
        L.append(f"| {r['id']} | **{r['change']}** | {r['before']} | {r['after']} | {r['from']} → {r['to']} | "
                 f"{r['severity'] or '?'} {r['cvss'] or ''} | {'yes' if r['kev'] else ''} |")
    L += ['', 'MITIGATED means the after-scan found the resolved version outside the affected range '
          '(or the package removed) — not merely that a version was edited.']
    return '\n'.join(L) + '\n'


def self_test():
    entry = {'id': 'CVE-X', 'package': 'org.primefaces:primefaces', 'affected': [{'introduced': '5.0', 'fixed': '6.0'}],
             'config_checks': [{'context_param': 'primefaces.SECRET', 'if_missing': 'm', 'if_present': 'p'}]}
    dep = lambda v: [{'package': 'org.primefaces:primefaces', 'version': v, 'raw_version': v, 'source': 'pom.xml'}]
    web = lambda params: [{'file': 'web.xml', 'context_params': params}]
    r = evaluate(entry, dep('5.2'), web({}))
    assert r['status'] == 'AFFECTED' and 'not set' in r['config_notes'][0]
    r = evaluate(entry, dep('5.2'), web({'primefaces.SECRET': 'x9!'}))
    assert r['status'] == 'AFFECTED' and '`x9!`' in r['config_notes'][0]  # evidence, never an automatic downgrade
    assert 'not set' in evaluate(entry, dep('5.2'), web({'primefaces.SECRET': 'primefaces'}))['config_notes'][0]
    assert evaluate(entry, dep('13.0.30'), web({}))['status'] == 'NOT AFFECTED'
    assert evaluate(entry, dep(None), web({}))['status'] == 'UNKNOWN'
    assert evaluate(entry, [], web({}))['status'] == 'NOT PRESENT'
    mk = lambda st, v: {'label': 'x', 'osv': {'queried': False, 'osv_only': []}, 'results': [
        {'id': 'CVE-X', 'status': st, 'occurrences': [{'version': v}], 'severity': 'CRITICAL', 'cvss': 9.8, 'kev': True}]}
    assert compare(mk('AFFECTED', '5.2'), mk('NOT AFFECTED', '13.0.30'))['rows'][0]['change'] == 'MITIGATED'
    assert compare(mk('NOT AFFECTED', '5.2'), mk('AFFECTED', '13.0.30'))['rows'][0]['change'] == 'NEW'
    assert compare(mk('AFFECTED', '5.2'), mk('UNKNOWN', '?'))['rows'][0]['change'] == 'NEEDS REVIEW'
    osv_b = {'label': 'b', 'results': [], 'osv': {'queried': True, 'osv_only': [
        {'id': 'GHSA-x', 'aliases': ['CVE-2021-29425'], 'coord': 'commons-io:commons-io@2.4'}]}}
    dep = lambda v: [{'package': 'commons-io:commons-io', 'version': v, 'source': 'pom.xml'}]
    r = compare(osv_b, {'label': 'a', 'results': [], 'dependencies': dep('2.19.0'), 'osv': {'queried': True, 'osv_only': []}})['rows'][0]
    assert (r['change'], r['after']) == ('MITIGATED', 'NOT AFFECTED'), r  # bumped, not removed
    r = compare(osv_b, {'label': 'a', 'results': [], 'dependencies': [], 'osv': {'queried': True, 'osv_only': []}})['rows'][0]
    assert r['after'] == 'NOT PRESENT', r  # removed
    print('cve_check self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--label', default='before')
    ap.add_argument('--mvn-deps')
    ap.add_argument('--osv', action='store_true', help='cross-check every coordinate against OSV.dev')
    ap.add_argument('--catalog', default=str(CATALOG))
    ap.add_argument('--compare', nargs=2, metavar=('BEFORE_JSON', 'AFTER_JSON'))
    ap.add_argument('--out', default='upgrade-reports')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.compare:
        d = compare(*(json.loads(Path(p).read_text()) for p in a.compare))
        (out / 'cve-diff.json').write_text(json.dumps(d, indent=2))
        (out / 'cve-diff.md').write_text(diff_md(d))
        print(f"Wrote {out}/cve-diff.md: " + ', '.join(f"{k} {sum(r['change'] == k for r in d['rows'])}"
                                                      for k in ('MITIGATED', 'STILL OPEN', 'NEW', 'NEEDS REVIEW')))
        return
    if not a.project:
        ap.error('project path required (or --compare)')
    rep = scan(a.project, a.label, a.mvn_deps, a.osv, a.catalog)
    (out / f'cve-{a.label}.json').write_text(json.dumps(rep, indent=2))
    (out / f'cve-{a.label}.md').write_text(report_md(rep))
    n = sum(r['status'] in OPEN for r in rep['results'])
    print(f"{n} affected CVE(s); OSV {'checked' if rep['osv']['queried'] else 'not checked'}. Wrote {out}/cve-{a.label}.md")


if __name__ == '__main__':
    sys.exit(main())
