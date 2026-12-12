#!/usr/bin/env python3
"""Inventory a WebSphere traditional (tWAS) / Java 8 project before moving it to Liberty + Semeru 25.

Finds: build files and Java level, dependency versions (pom.xml, build.gradle, bundled jars) checked
against Java 25 / jakarta minimums, code and config lines that break on Liberty, on Java 17-25 or on the
javax->jakarta move (rules.json), the Liberty features the code needs (javax and jakarta names), and any
existing Liberty server.xml or tWAS profile config.

  python3 inventory.py <project> [--out upgrade-reports]
  python3 inventory.py --self-test
"""
import argparse
import fnmatch
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKIP_DIRS = {'.git', '.svn', 'node_modules', 'target', 'build', 'out', '.gradle', '.idea', 'upgrade-reports'}
TEXT_SUFFIXES = {'.java', '.xml', '.xmi', '.properties', '.jsp', '.jspx', '.xhtml', '.sh', '.bat', '.cmd',
                 '.policy', '.options', '.env', '.yaml', '.yml', '.gradle', '.kts', '.wsdd', '.composite', '.security', ''}
SEVERITY_ORDER = {'blocker': 0, 'change': 1, 'review': 2}
PHASE_ORDER = {'liberty': 0, 'java': 1, 'jakarta': 2}


def vkey(v):
    """Comparable key for a Maven-style version, or None. 5.3 == 5.3.0; 7.0.0-M1 < 7.0.0."""
    m = re.match(r'^\s*(\d+(?:\.\d+)*)(.*)$', str(v or ''))
    if not m:
        return None
    nums = [int(x) for x in m.group(1).split('.')]
    while len(nums) > 1 and nums[-1] == 0:
        nums.pop()
    pre = re.search(r'(^|[.\-_])(m\d+|rc\d*|cr\d*|alpha\d*|beta\d*|snapshot|ea)\b', m.group(2).lower())
    return (nums, 0 if pre else 1)


def below(version, minimum):
    """True/False, or None when the version can't be read (unresolved ${property}, range, missing)."""
    kv, km = vkey(version), vkey(minimum)
    return None if kv is None or km is None else kv < km


def walk(root):
    for p in sorted(root.rglob('*')):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(root).parts[:-1]):
            yield p


def rel(p, root):
    return p.relative_to(root).as_posix()


def parse_xml(p):
    try:
        t = ET.parse(p).getroot()
    except (ET.ParseError, OSError):
        return None
    for el in t.iter():
        if isinstance(el.tag, str) and '}' in el.tag:
            el.tag = el.tag.split('}', 1)[1]
    return t


# ---------------------------------------------------------------- build files

def resolve(value, props, depth=0):
    if value is None or depth > 5:
        return value
    out = re.sub(r'\$\{([^}]+)\}', lambda m: props.get(m.group(1), m.group(0)), value.strip())
    return resolve(out, props, depth + 1) if out != value.strip() and '${' in out else out


def scan_build(root, files):
    deps, java, notes = [], {}, []
    props, trees = {}, {}
    for p in (f for f in files if f.name == 'pom.xml'):
        t = parse_xml(p)
        if t is None:
            notes.append(f'{rel(p, root)}: could not parse')
            continue
        trees[p] = t
        # shortcut: properties merged across all modules; fine for one multi-module build, not for unrelated poms
        for el in t.findall('properties/*'):
            props[el.tag] = (el.text or '').strip()
    for p, t in trees.items():
        for d in t.iter('dependency'):
            g, a, v = (resolve((d.findtext(k) or '').strip(), props) for k in ('groupId', 'artifactId', 'version'))
            if g and a:
                deps.append({'coord': f'{g}:{a}', 'version': v or None, 'source': rel(p, root)})
        for pl in t.iter('plugin'):
            g = resolve((pl.findtext('groupId') or 'org.apache.maven.plugins').strip(), props)
            a, v = (resolve((pl.findtext(k) or '').strip(), props) for k in ('artifactId', 'version'))
            if a:
                deps.append({'coord': f'{g}:{a}', 'version': v or None, 'source': rel(p, root)})
            if a == 'maven-compiler-plugin':
                for k in ('release', 'source', 'target'):
                    val = pl.findtext(f'configuration/{k}')
                    if val:
                        java.setdefault(k, resolve(val, props))
    for k in ('release', 'source', 'target'):
        if f'maven.compiler.{k}' in props:
            java.setdefault(k, props[f'maven.compiler.{k}'])
    for p in files:
        if p.name in ('build.gradle', 'build.gradle.kts'):
            text = p.read_text(errors='replace')
            for g, a, v in re.findall(r'["\']([\w.\-]+):([\w.\-]+):([\w.\-${}]+)["\']', text):
                deps.append({'coord': f'{g}:{a}', 'version': v, 'source': rel(p, root)})
            m = re.search(r'sourceCompatibility\s*=\s*[\'"]?(?:JavaVersion\.VERSION_)?([\d._]+)', text)
            if m:
                java.setdefault('source', m.group(1).replace('_', '.'))
        elif p.name == 'gradle-wrapper.properties':
            m = re.search(r'gradle-([\d.]+)-(?:bin|all)\.zip', p.read_text(errors='replace'))
            if m:
                deps.append({'coord': 'gradle', 'version': m.group(1), 'source': rel(p, root)})
        elif p.suffix == '.jar':
            m = re.match(r'^(.+?)-(\d[\w.\-]*)\.jar$', p.name)
            name, ver = (m.group(1), m.group(2)) if m else (p.stem, None)
            deps.append({'coord': f'jar:{name}', 'version': ver, 'source': rel(p, root)})
    return deps, java, notes


def check_deps(deps, rules):
    hits = []
    for d in deps:
        for r in rules['dependencies']:
            coord = d['coord']
            if coord.startswith('jar:'):  # bundled jar without metadata: match on artifact name only
                if not re.fullmatch(r['coord'].split(':', 1)[-1], coord[4:]):
                    continue
            elif not re.fullmatch(r['coord'], coord):
                continue
            if 'min' in r:
                b = below(d['version'], r['min'])
                if b is False:
                    continue
                status = 'UNKNOWN version' if b is None else f'below {r["min"]}'
            else:
                status = 'present'
            hits.append({**d, 'phase': r['phase'], 'severity': r['severity'], 'status': status,
                         'message': r['message'], 'fix': r['fix']})
    g = rules['tool_minimums']['gradle']
    for d in deps:
        if d['coord'] == 'gradle' and below(d['version'], g['min']) is not False:
            hits.append({**d, 'phase': 'java', 'severity': 'change', 'status': f'below {g["min"]}',
                         'message': g['message'], 'fix': f'Gradle wrapper {g["min"]}+'})
    return hits


# ---------------------------------------------------------------- code and config

def scan_patterns(root, files, rules):
    compiled = [(r, re.compile(r['regex'])) for r in rules['patterns']]
    hits = []
    for p in files:
        if p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        applicable = [(r, rx) for r, rx in compiled if any(fnmatch.fnmatch(p.name, g) for g in r['glob'])]
        if not applicable:
            continue
        try:
            lines = p.read_text(errors='replace').splitlines()
        except OSError:
            continue
        for r, rx in applicable:
            for n, line in enumerate(lines, 1):
                if rx.search(line):
                    hits.append({'id': r['id'], 'phase': r['phase'], 'severity': r['severity'],
                                 'file': rel(p, root), 'line': n, 'text': line.strip()[:160],
                                 'message': r['message'], 'fix': r['fix']})
                    if r.get('once_per_file'):
                        break
    return hits


def features_needed(root, files, rules):
    feats = sorted(rules['features'], key=lambda f: -len(f['package']))  # longest package prefix wins
    used, namespaces = Counter(), Counter()
    for p in files:
        if p.suffix != '.java':
            continue
        text = p.read_text(errors='replace')
        for pkg in re.findall(r'^\s*import\s+(?:static\s+)?((?:javax|jakarta)\.[\w.]+)', text, re.M):
            namespaces[pkg.split('.')[0]] += 1
            jx = 'javax' + pkg[len('jakarta'):] if pkg.startswith('jakarta.') else pkg
            for f in feats:
                if jx == f['package'] or jx.startswith(f['package'] + '.'):
                    used[f['package']] += 1
                    break
    descriptors = {'persistence.xml': 'javax.persistence', 'ejb-jar.xml': 'javax.ejb', 'webservices.xml': 'javax.xml.ws',
                   'faces-config.xml': 'javax.faces', 'batch.xml': 'javax.batch', 'web.xml': 'javax.servlet'}
    for p in files:
        if p.name in descriptors:
            used[descriptors[p.name]] += 1
        elif p.suffix in ('.jsp', '.jspx'):
            used['javax.servlet.jsp'] += 1
    by_pkg = {f['package']: f for f in feats}
    return [{'package': k, 'uses': n, 'javax_feature': by_pkg[k]['javax'], 'jakarta_feature': by_pkg[k]['jakarta']}
            for k, n in sorted(used.items())], dict(namespaces)


def server_configs(root, files):
    liberty, twas = [], set()
    for p in files:
        if p.name == 'server.xml':
            t = parse_xml(p)
            if t is not None and t.tag == 'server':
                liberty.append({'file': rel(p, root), 'features': [f.text.strip() for f in t.iter('feature') if f.text]})
            elif t is not None and t.tag.endswith('Server'):  # tWAS profile server.xml is XMI (process:Server)
                twas.add(rel(p, root))
        elif p.name in ('resources.xml', 'security.xml') and 'xmi:version' in p.read_text(errors='replace')[:500]:
            twas.add(rel(p, root))
    return liberty, sorted(twas)


# ---------------------------------------------------------------- report

def build(root):
    rules = json.loads((HERE / 'rules.json').read_text())
    files = list(walk(root))
    deps, java, notes = scan_build(root, files)
    feats, namespaces = features_needed(root, files, rules)
    liberty, twas = server_configs(root, files)
    return {'project': str(root), 'rules_generated': rules['generated'], 'java_level': java,
            'namespaces': namespaces, 'dependencies': deps, 'dependency_hits': check_deps(deps, rules),
            'pattern_hits': scan_patterns(root, files, rules), 'features': feats,
            'liberty_server_xml': liberty, 'twas_profile_config': twas, 'notes': notes}


def to_markdown(inv):
    out = [f'# Liberty / Semeru 25 inventory: {inv["project"]}', '',
           f'Rules dated {inv["rules_generated"]}. This is a floor: IBM\'s binary scanner/AMA and a build on JDK 25 find more.', '',
           f'- **Java level:** {inv["java_level"] or "not found"}',
           f'- **Namespaces in imports:** {inv["namespaces"] or "none"}',
           f'- **Existing Liberty server.xml:** {inv["liberty_server_xml"] or "none"}',
           f'- **tWAS profile config found:** {inv["twas_profile_config"] or "none"}'
           + (' (run the binary scanner with --generateConfig --configLocation on it)' if inv['twas_profile_config'] else ''), '']
    allhits = [dict(h, where=f'{h["file"]}:{h["line"]}', what=h['text']) for h in inv['pattern_hits']] + \
              [dict(h, id=h['coord'], where=h['source'], what=f'{h["coord"]} {h["version"] or "(no version)"}: {h["status"]}')
               for h in inv['dependency_hits']]
    counts = Counter((h['phase'], h['severity']) for h in allhits)
    out += ['## Summary', '', '| Phase | blocker | change | review |', '|---|---|---|---|']
    for ph in PHASE_ORDER:
        out.append(f'| {ph} | ' + ' | '.join(str(counts.get((ph, s), 0)) for s in SEVERITY_ORDER) + ' |')
    by = defaultdict(list)
    for h in allhits:
        by[h['phase']].append(h)
    titles = {'liberty': 'Blocks running on Liberty', 'java': 'Blocks Java 17-25 / Semeru', 'jakarta': 'Blocks javax -> jakarta'}
    for ph in PHASE_ORDER:
        out += ['', f'## {titles[ph]}', '']
        hs = sorted(by.get(ph, []), key=lambda h: (SEVERITY_ORDER[h['severity']], h['id'], h['where']))
        if not hs:
            out.append('None found.')
        groups = defaultdict(list)
        for h in hs:
            groups[(h['severity'], h['id'], h['message'], h['fix'])].append(h)
        for (sev, hid, msg, fix), items in groups.items():
            out += [f'### [{sev}] {hid} ({len(items)})', f'{msg}  ', f'**Fix:** {fix}', '']
            out += [f'- `{h["where"]}` {h["what"]}' for h in items[:25]]
            if len(items) > 25:
                out.append(f'- ... and {len(items) - 25} more (see JSON)')
            out.append('')
    out += ['', '## Liberty features this code needs', '',
            '| Package | Uses | javax feature (EE 8) | jakarta feature (EE 11) |', '|---|---|---|---|']
    out += [f'| {f["package"]} | {f["uses"]} | {f["javax_feature"]} | {f["jakarta_feature"]} |' for f in inv['features']]
    if inv['notes']:
        out += ['', '## Notes', ''] + [f'- {n}' for n in inv['notes']]
    return '\n'.join(out) + '\n'


def self_test():
    assert below('5.3.39', '7.0') and not below('7.0.1', '7.0') and below('7.0.0-M1', '7.0')
    assert below('${spring.version}', '7.0') is None
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / 'src/main/java/a').mkdir(parents=True)
        (root / 'src/main/resources/META-INF').mkdir(parents=True)
        (root / 'pom.xml').write_text(
            '<project xmlns="http://maven.apache.org/POM/4.0.0"><properties><maven.compiler.source>1.8</maven.compiler.source>'
            '<spring.version>5.3.39</spring.version></properties><dependencies>'
            '<dependency><groupId>org.springframework</groupId><artifactId>spring-core</artifactId><version>${spring.version}</version></dependency>'
            '<dependency><groupId>org.projectlombok</groupId><artifactId>lombok</artifactId><version>1.18.40</version></dependency>'
            '<dependency><groupId>cglib</groupId><artifactId>cglib</artifactId><version>3.3.0</version></dependency>'
            '</dependencies></project>')
        (root / 'src/main/java/a/A.java').write_text(
            'import javax.persistence.Entity;\nimport javax.servlet.jsp.PageContext;\nimport com.ibm.websphere.asynchbeans.WorkManager;\n'
            'class A { Object o = new sun.misc.BASE64Encoder(); String p = "IBMJSSE2"; }\n')
        (root / 'src/main/resources/META-INF/ejb-jar.xml').write_text(
            '<ejb-jar><enterprise-beans><entity>\n</entity></enterprise-beans></ejb-jar>')
        (root / 'jvm.options').write_text('-XX:+UseG1GC\n-Xmx1g\n')
        inv = build(root)
    ids = {h['id'] for h in inv['pattern_hits']}
    assert {'was-asynchbeans', 'sun-base64', 'ibm-security-providers', 'ejb2-entity-bean', 'hotspot-xx-flags'} <= ids, ids
    deps = {h['coord']: h['status'] for h in inv['dependency_hits']}
    assert deps.get('org.springframework:spring-core') == 'below 7.0', deps
    assert 'org.projectlombok:lombok' not in deps and deps.get('cglib:cglib') == 'present', deps
    feats = {f['package']: f['javax_feature'] for f in inv['features']}
    assert feats.get('javax.persistence') == 'jpa-2.2' and feats.get('javax.servlet.jsp') == 'jsp-2.3', feats
    assert inv['java_level'].get('source') == '1.8'
    assert '## Blocks running on Liberty' in to_markdown(inv)
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--out', default='upgrade-reports')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.project:
        ap.error('project is required')
    inv = build(Path(a.project).resolve())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'liberty-inventory.json').write_text(json.dumps(inv, indent=2))
    (out / 'liberty-inventory.md').write_text(to_markdown(inv))
    print(f'wrote {out}/liberty-inventory.md: {len(inv["pattern_hits"])} code/config hits, '
          f'{len(inv["dependency_hits"])} dependency hits, {len(inv["features"])} feature areas')


if __name__ == '__main__':
    sys.exit(main())
