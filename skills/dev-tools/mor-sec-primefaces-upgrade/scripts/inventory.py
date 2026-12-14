#!/usr/bin/env python3
"""Inventory a PrimeFaces / JSF project before an upgrade.

Finds dependency versions (pom.xml, build.gradle, WEB-INF/lib jars, optional `mvn dependency:list`
output), Java level, Faces servlet mapping and context params, PrimeFaces tag usage, and every line
that matches a known breaking change (scripts/patterns.json) between the current and target version.

  python3 inventory.py <project> [--to 13.0] [--from 5.2] [--mvn-deps deps.txt] [--out upgrade-reports]
  python3 inventory.py --self-test
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKIP_DIRS = {'.git', '.svn', 'node_modules', 'target', 'build', 'out', '.gradle', '.idea',
             'ui-parity', 'upgrade-reports'}
# Reports land in the user's repo, so secret context-param values are never written out.
SECRET_PARAM = re.compile(r'SECRET|PASSWORD|PASSWD|KEY|TOKEN|CREDENTIAL', re.I)
PUBLIC_DEFAULTS = {'primefaces.SECRET': 'primefaces'}  # public, and the evidence for CVE-2017-1000486


def redact_param(name, value):
    if value and SECRET_PARAM.search(name) and value != PUBLIC_DEFAULTS.get(name):
        return '<set, redacted>'
    return value


PF_NAMESPACES = ('http://primefaces.org/ui', 'http://primefaces.prime.com.tr/ui', 'primefaces')
KIND_GLOBS = {
    'xhtml': ('*.xhtml', '*.jsf', '*.jspx', '*.taglib.xml'),
    'java': ('*.java',),
    'js': ('*.js',),
    'css': ('*.css', '*.scss', '*.less'),
    'config': ('web.xml', 'faces-config.xml', 'pom.xml', 'build.gradle', 'build.gradle.kts'),
}
# Jar file name -> coordinate, for jars without META-INF/maven metadata.
KNOWN_JARS = {
    'primefaces': 'org.primefaces:primefaces',
    'primefaces-extensions': 'org.primefaces.extensions:primefaces-extensions',
    'omnifaces': 'org.omnifaces:omnifaces',
    'jsf-impl': 'com.sun.faces:jsf-impl',
    'jsf-api': 'com.sun.faces:jsf-api',
    'javax.faces': 'org.glassfish:javax.faces',
    'jakarta.faces': 'org.glassfish:jakarta.faces',
    'myfaces-impl': 'org.apache.myfaces.core:myfaces-impl',
    'myfaces-api': 'org.apache.myfaces.core:myfaces-api',
    'commons-fileupload': 'commons-fileupload:commons-fileupload',
    'commons-collections': 'commons-collections:commons-collections',
    'commons-io': 'commons-io:commons-io',
    'atmosphere-runtime': 'org.atmosphere:atmosphere-runtime',
    'itext': 'com.lowagie:itext',
    'poi': 'org.apache.poi:poi',
}
KEY_PACKAGES = [  # shown first in the report
    'org.primefaces:primefaces', 'org.primefaces.extensions:primefaces-extensions', 'org.omnifaces:omnifaces',
    'com.sun.faces:jsf-impl', 'org.glassfish:javax.faces', 'org.glassfish:jakarta.faces',
    'org.apache.myfaces.core:myfaces-impl', 'commons-fileupload:commons-fileupload',
    'org.atmosphere:atmosphere-runtime', 'org.richfaces.ui:richfaces-components-ui', 'org.richfaces:richfaces',
]


# ---------------------------------------------------------------- versions

def vkey(v):
    """Comparable key for a Maven-style version, or None. 5.2 == 5.2.0; 17.0.0-M1 < 17.0.0."""
    if not v:
        return None
    m = re.match(r'^\s*(\d+(?:\.\d+)*)(.*)$', str(v))
    if not m:
        return None
    nums = [int(x) for x in m.group(1).split('.')]
    while len(nums) > 1 and nums[-1] == 0:
        nums.pop()
    pre = re.search(r'(^|[.\-_])(m\d+|rc\d*|cr\d*|alpha\d*|beta\d*|snapshot|ea)\b', m.group(2).lower())
    return (nums, 0 if pre else 1)


def vcmp(a, b):
    ka, kb = vkey(a), vkey(b)
    if ka is None or kb is None:
        raise ValueError(f'cannot compare {a!r} and {b!r}')
    return (ka > kb) - (ka < kb)


def in_range(version, rng):
    """rng: {'introduced': x, 'fixed': y} or {'introduced': x, 'last_affected': y}; bounds optional."""
    if vkey(version) is None:
        return None
    if rng.get('introduced') and vcmp(version, rng['introduced']) < 0:
        return False
    if rng.get('fixed') and vcmp(version, rng['fixed']) >= 0:
        return False
    if rng.get('last_affected') and vcmp(version, rng['last_affected']) > 0:
        return False
    return True


# ---------------------------------------------------------------- files

def walk(root, patterns):
    root = Path(root)
    for p in root.rglob('*'):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts[:-1]):
            continue
        if p.is_file() and any(p.match(g) for g in patterns):
            yield p


def strip_ns(tree):
    for el in tree.iter():
        if isinstance(el.tag, str) and '}' in el.tag:
            el.tag = el.tag.split('}', 1)[1]
    return tree


def parse_xml(path):
    try:
        return strip_ns(ET.parse(path).getroot())
    except (ET.ParseError, OSError):
        return None


def rel(path, root):
    try:
        return str(Path(path).relative_to(root))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------- dependencies

def _resolve(value, props, depth=0):
    if value is None or depth > 5:
        return value
    out = re.sub(r'\$\{([^}]+)\}', lambda m: props.get(m.group(1), m.group(0)), value.strip())
    return _resolve(out, props, depth + 1) if out != value and '${' in out else out


def maven_deps(root):
    poms = [(p, parse_xml(p)) for p in walk(root, ('pom.xml',))]
    poms = [(p, x) for p, x in poms if x is not None]
    # shortcut: properties are merged project-wide instead of following each parent chain;
    # enough for typical multi-module apps, wrong only if modules redefine one property differently.
    props, managed = {}, {}
    for _, x in poms:
        for prop in x.findall('./properties/*'):
            props.setdefault(prop.tag, (prop.text or '').strip())
        for key in ('version', 'parent/version'):
            v = x.findtext(key)
            if v:
                props.setdefault('project.version' if key == 'version' else 'project.parent.version', v.strip())
    for _, x in poms:
        for d in x.findall('./dependencyManagement/dependencies/dependency'):
            ga = f"{d.findtext('groupId', '').strip()}:{d.findtext('artifactId', '').strip()}"
            if d.findtext('version'):
                managed[ga] = _resolve(d.findtext('version'), props)
    deps = []
    for p, x in poms:
        for d in x.findall('./dependencies/dependency') + x.findall('./profiles/profile/dependencies/dependency'):
            g, a = _resolve(d.findtext('groupId', ''), props), _resolve(d.findtext('artifactId', ''), props)
            ga = f'{g}:{a}'
            v = _resolve(d.findtext('version'), props) if d.findtext('version') else managed.get(ga)
            deps.append({'package': ga, 'version': v if v and '${' not in v else None, 'raw_version': v,
                         'classifier': d.findtext('classifier'), 'scope': d.findtext('scope') or 'compile',
                         'source': rel(p, root)})
    return deps


def gradle_deps(root):
    deps = []
    props = {}
    for gp in walk(root, ('gradle.properties',)):
        for line in gp.read_text(errors='replace').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                props[k.strip()] = v.strip()
    for p in walk(root, ('build.gradle', 'build.gradle.kts')):
        text = p.read_text(errors='replace')
        for m in re.finditer(r'''\b(\w+)\s*=\s*['"]([\w.\-]+)['"]''', text):
            props.setdefault(m.group(1), m.group(2))
        for m in re.finditer(r'''['"]([\w.\-]+):([\w.\-]+):([\w.\-${}]+)(?::([\w\-]+))?['"]''', text):
            v = re.sub(r'\$\{?(\w+)\}?', lambda mm: props.get(mm.group(1), mm.group(0)), m.group(3))
            deps.append({'package': f'{m.group(1)}:{m.group(2)}', 'version': v if '$' not in v else None,
                         'raw_version': m.group(3), 'classifier': m.group(4), 'scope': 'gradle', 'source': rel(p, root)})
    return deps


def jar_deps(root):
    deps = []
    for p in walk(root, ('*.jar',)):
        coord = None
        try:
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.startswith('META-INF/maven/') and n.endswith('/pom.properties'):
                        kv = dict(line.split('=', 1) for line in z.read(n).decode('utf-8', 'replace').splitlines()
                                  if '=' in line and not line.startswith('#'))
                        coord = (f"{kv.get('groupId', '').strip()}:{kv.get('artifactId', '').strip()}", kv.get('version', '').strip())
                        break
        except (zipfile.BadZipFile, OSError):
            pass
        if not coord:
            m = re.match(r'^(.+?)-(\d[\w.\-]*)\.jar$', p.name)
            if m:
                coord = (KNOWN_JARS.get(m.group(1), f'?:{m.group(1)}'), m.group(2))
        if coord:
            deps.append({'package': coord[0], 'version': coord[1] or None, 'raw_version': coord[1],
                         'classifier': None, 'scope': 'jar', 'source': rel(p, root)})
    return deps


def mvn_list_deps(path):
    """Parse `mvn dependency:list -DoutputFile=...` (group:artifact:type[:classifier]:version:scope)."""
    deps = []
    for line in Path(path).read_text(errors='replace').splitlines():
        parts = line.strip().split(' ')[0].split(':')
        if len(parts) < 5:
            continue
        g, a = parts[0], parts[1]
        if len(parts) >= 6:
            classifier, v, scope = parts[3], parts[4], parts[5]
        else:
            classifier, v, scope = None, parts[3], parts[4]
        deps.append({'package': f'{g}:{a}', 'version': v, 'raw_version': v, 'classifier': classifier,
                     'scope': scope, 'source': f'{Path(path).name} (resolved)'})
    return deps


def find_dependencies(root, mvn_deps=None):
    deps = maven_deps(root) + gradle_deps(root) + jar_deps(root)
    if mvn_deps:
        deps += mvn_list_deps(mvn_deps)
    return deps


# ---------------------------------------------------------------- build, config, usage

def java_level(root):
    found = []
    for p in walk(root, ('pom.xml',)):
        x = parse_xml(p)
        if x is None:
            continue
        for key in ('maven.compiler.release', 'maven.compiler.source', 'maven.compiler.target', 'java.version'):
            v = x.findtext(f'./properties/{key}')
            if v:
                found.append({'value': v.strip(), 'from': f'{rel(p, root)} <{key}>'})
        for plugin in x.iter('plugin'):
            if plugin.findtext('artifactId') == 'maven-compiler-plugin':
                for key in ('release', 'source', 'target'):
                    v = plugin.findtext(f'./configuration/{key}')
                    if v:
                        found.append({'value': v.strip(), 'from': f'{rel(p, root)} compiler <{key}>'})
    for p in walk(root, ('build.gradle', 'build.gradle.kts')):
        for m in re.finditer(r'(sourceCompatibility|targetCompatibility|languageVersion\.set|JavaLanguageVersion\.of)\W+([\w.]+)',
                             p.read_text(errors='replace')):
            found.append({'value': m.group(2), 'from': f'{rel(p, root)} {m.group(1)}'})
    return found


def web_configs(root):
    out = []
    for p in walk(root, ('web.xml',)):
        x = parse_xml(p)
        if x is None:
            continue
        params = {n: redact_param(n, (c.findtext('param-value') or '').strip())
                  for c in x.findall('context-param') for n in [c.findtext('param-name', '').strip()]}
        faces = {s.findtext('servlet-name', '').strip() for s in x.findall('servlet')
                 if (s.findtext('servlet-class') or '').strip().endswith('faces.webapp.FacesServlet')}
        mappings = [m.findtext('url-pattern', '').strip() for m in x.findall('servlet-mapping')
                    if m.findtext('servlet-name', '').strip() in faces]
        filters = [(f.findtext('filter-class') or '').strip() for f in x.findall('filter')]
        out.append({'file': rel(p, root), 'version': x.get('version'), 'context_params': params,
                    'faces_servlet_mappings': mappings, 'filters': filters})
    for p in walk(root, ('faces-config.xml',)):
        x = parse_xml(p)
        if x is not None:
            out.append({'file': rel(p, root), 'version': x.get('version'),
                        'managed_beans_in_xml': len(x.findall('managed-bean'))})
    return out


def pf_prefixes(text):
    found = {m.group(1) for m in re.finditer(r'xmlns:(\w+)\s*=\s*"([^"]+)"', text) if m.group(2) in PF_NAMESPACES}
    return found or ({'p'} if '<p:' in text else set())


def component_usage(root):
    usage, files = Counter(), defaultdict(set)
    for p in walk(root, KIND_GLOBS['xhtml']):
        text = p.read_text(errors='replace')
        for prefix in pf_prefixes(text):
            for m in re.finditer(rf'<{re.escape(prefix)}:(\w+)', text):
                usage[f'p:{m.group(1)}'] += 1
                files[f'p:{m.group(1)}'].add(rel(p, root))
    return [{'tag': t, 'count': c, 'files': sorted(files[t])} for t, c in usage.most_common()]


def pattern_hits(root, frm, to, patterns_file=HERE / 'patterns.json'):
    if not Path(patterns_file).exists():
        return [], f'{patterns_file} missing'
    pats = json.loads(Path(patterns_file).read_text())['patterns']
    # Breaks at or below the current version are kept too: a compatibility flag (e.g.
    # primefaces.LEGACY_WIDGET_NAMESPACE) can keep old code alive until a later version removes the flag.
    selected = [dict(p, already_past=frm is not None and vcmp(p['breaks_in'], frm) <= 0)
                for p in pats if to is None or vcmp(p['breaks_in'], to) <= 0]
    by_kind = defaultdict(list)
    for p in selected:
        by_kind[p['kind']].append(p)
    hits = {p['id']: [] for p in selected}
    for kind, plist in by_kind.items():
        for f in walk(root, KIND_GLOBS.get(kind, ())):
            lines = f.read_text(errors='replace').splitlines()
            prefixes = pf_prefixes('\n'.join(lines)) if kind == 'xhtml' else {'p'}
            for p in plist:
                variants = {p['regex'].replace('<p:', f'<{pre}:') for pre in prefixes} | {p['regex']}
                rxs = [re.compile(r) for r in variants]
                for i, line in enumerate(lines, 1):
                    if any(rx.search(line) for rx in rxs):
                        hits[p['id']].append({'file': rel(f, root), 'line': i, 'text': line.strip()[:160]})
    results = [dict(p, count=len(hits[p['id']]), locations=hits[p['id']]) for p in selected if hits[p['id']]]
    results.sort(key=lambda r: (vkey(r['breaks_in']), r['id']))
    return results, None


# ---------------------------------------------------------------- report

def current_pf_version(deps):
    vs = sorted({d['version'] for d in deps if d['package'] == 'org.primefaces:primefaces' and vkey(d['version'])}, key=vkey)
    return vs[0] if vs else None


def build(root, frm=None, to=None, mvn_deps=None):
    deps = find_dependencies(root, mvn_deps)
    frm = frm or current_pf_version(deps)
    hits, warn = pattern_hits(root, frm, to)
    return {'project': str(Path(root).resolve()), 'from': frm, 'to': to, 'dependencies': deps,
            'java': java_level(root), 'config': web_configs(root), 'components': component_usage(root),
            'breaking_changes': hits, 'warnings': [w for w in [warn] if w]}


def to_markdown(inv):
    L = [f"# Inventory: {inv['project']}", '']
    L += [f"Range for breaking changes: PrimeFaces **{inv['from'] or 'unknown'}** → **{inv['to'] or 'all known versions'}**", '']
    L += ['## Key versions', '', '| Package | Version | Found in |', '|---|---|---|']
    deps = inv['dependencies']
    keyed = sorted(deps, key=lambda d: (KEY_PACKAGES.index(d['package']) if d['package'] in KEY_PACKAGES else 99, d['package']))
    for d in keyed:
        if d['package'] in KEY_PACKAGES or 'primefaces' in d['package'] or 'faces' in d['package']:
            ver = d['version'] or f"UNRESOLVED ({d['raw_version'] or 'no version'})"
            cls = f" ({d['classifier']})" if d.get('classifier') else ''
            L.append(f"| `{d['package']}`{cls} | {ver} | {d['source']} |")
    L += ['', f"All dependencies found: {len(deps)} (see inventory.json).", '']
    L += ['## Java level', '']
    L += [f"- {j['value']} — {j['from']}" for j in inv['java']] or ['- not declared (check the server JDK)']
    L += ['', '## Faces configuration', '']
    for c in inv['config']:
        L.append(f"- `{c['file']}` version {c.get('version') or '?'}")
        if 'faces_servlet_mappings' in c:
            L.append(f"  - Faces servlet mappings: {', '.join(c['faces_servlet_mappings']) or 'none found'}")
            for k, v in sorted(c['context_params'].items()):
                L.append(f"  - `{k}` = `{v}`")
            if c['filters']:
                L.append(f"  - filters: {', '.join(c['filters'])}")
            if 'primefaces.SECRET' not in c['context_params']:
                L.append('  - **`primefaces.SECRET` not set** (matters for CVE-2017-1000486 on PrimeFaces < 6)')
        if 'managed_beans_in_xml' in c:
            L.append(f"  - managed beans declared in XML: {c['managed_beans_in_xml']}")
    L += ['', '## PrimeFaces component usage', '', '| Tag | Uses | Files |', '|---|---|---|']
    for c in inv['components']:
        L.append(f"| `{c['tag']}` | {c['count']} | {len(c['files'])} |")
    in_range_hits = [h for h in inv['breaking_changes'] if not h.get('already_past')]
    past_hits = [h for h in inv['breaking_changes'] if h.get('already_past')]
    def section(hits):
        for h in hits:
            ui = ' **[UI]**' if h.get('ui') else ''
            L.append(f"### {h['breaks_in']} · `{h['id']}`{ui} — {h['count']} hit(s)")
            L.append(f"{h['message']}. Fix: {h['fix']}")
            for loc in h['locations'][:15]:
                L.append(f"- `{loc['file']}:{loc['line']}` `{loc['text']}`")
            if h['count'] > 15:
                L.append(f"- … {h['count'] - 15} more in inventory.json")
            L.append('')

    L += ['', '## Breaking-change hits in range', '']
    if not in_range_hits:
        L.append('None in range.')
    section(in_range_hits)
    if past_hits:
        L += ['## Older breaking changes still present in the code', '',
              'These broke at or before the current version, yet the code still uses them. Either they are dead code, '
              'or a compatibility flag keeps them working until a later version removes it. Fix them in this phase.', '']
        section(past_hits)
    L += ['## Check by hand', '',
          '- The jar that actually ships (WEB-INF/lib, server lib, EAR) — declared versions can differ.',
          '- Server product and version, and the JDK it runs on.',
          '- Transitive dependencies: pass `--mvn-deps` with `mvn dependency:list` output.']
    L += [f'- Warning: {w}' for w in inv['warnings']]
    return '\n'.join(L) + '\n'


def self_test():
    assert vcmp('5.2', '5.2.0') == 0
    assert vcmp('5.2.21', '5.2.3') > 0
    assert vcmp('17.0.0-M1', '17.0.0') < 0 and vcmp('17.0.0-M1', '16.0.4') > 0
    assert vcmp('4.0.0.Final', '4.0') == 0
    assert in_range('5.2', {'introduced': '5.0', 'fixed': '6.0'})
    assert not in_range('6.0', {'introduced': '5.0', 'fixed': '6.0'})
    assert in_range('2.2.20', {'introduced': '2.2', 'last_affected': '2.2.20'})
    assert in_range('${pf.version}', {'introduced': '1'}) is None
    assert pf_prefixes('<html xmlns:pf="http://primefaces.org/ui">') == {'pf'}
    assert redact_param('primefaces.SECRET', 'hunter2') == '<set, redacted>'
    assert redact_param('primefaces.SECRET', 'primefaces') == 'primefaces'
    assert redact_param('com.sun.faces.ClientStateSavingPassword', 'x') == '<set, redacted>'
    assert redact_param('primefaces.THEME', 'aristo') == 'aristo'
    print('inventory self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--from', dest='frm', help='current PrimeFaces version (default: detected)')
    ap.add_argument('--to', help='target PrimeFaces version (default: all known breaking changes)')
    ap.add_argument('--mvn-deps', help='output of mvn dependency:list -DoutputFile=...')
    ap.add_argument('--out', default='upgrade-reports')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.project:
        ap.error('project path required')
    inv = build(a.project, a.frm, a.to, a.mvn_deps)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'inventory.json').write_text(json.dumps(inv, indent=2))
    (out / 'inventory.md').write_text(to_markdown(inv))
    n = sum(h['count'] for h in inv['breaking_changes'])
    print(f"PrimeFaces {inv['from']} -> {inv['to'] or 'latest'}: {len(inv['components'])} tag types, "
          f"{len(inv['breaking_changes'])} breaking changes ({n} lines). Wrote {out}/inventory.md")


if __name__ == '__main__':
    sys.exit(main())
