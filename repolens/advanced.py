"""Offline cross-language intelligence; no target commands or imports are executed."""
from collections import Counter, defaultdict, deque
from hashlib import sha256
from pathlib import Path
import json
import re
import stat
import xml.etree.ElementTree as ET

from .engine import SENSITIVE_VALUE
from .parsers import mask

MAX_ARTIFACT = 20_000_000


def read_artifact(path):
    path = Path(path)
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('Artifact must be a regular non-symlink file')
    with path.open('rb') as stream:
        raw = stream.read(MAX_ARTIFACT + 1)
    if len(raw) > MAX_ARTIFACT:
        raise ValueError('Artifact exceeds 20 MB limit')
    return raw.decode('utf-8-sig')


def components(count, edges):
    """Iterative Kosaraju SCC; handles very deep module graphs."""
    forward = [[] for _ in range(count)]
    reverse = [[] for _ in range(count)]
    for a, b in edges:
        forward[a].append(b)
        reverse[b].append(a)
    visited, order = set(), []
    for start in range(count):
        if start in visited:
            continue
        visited.add(start)
        stack = [(start, iter(forward[start]))]
        while stack:
            node, children = stack[-1]
            nxt = next(children, None)
            if nxt is None:
                order.append(node)
                stack.pop()
            elif nxt not in visited:
                visited.add(nxt)
                stack.append((nxt, iter(forward[nxt])))
    visited.clear()
    groups = []
    for start in reversed(order):
        if start in visited:
            continue
        group, queue = [], [start]
        visited.add(start)
        while queue:
            node = queue.pop()
            group.append(node)
            for nxt in reverse[node]:
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        if len(group) > 1 or start in forward[start]:
            groups.append(sorted(group))
    return sorted(groups)


def reachable(reverse, start):
    seen, queue = {start}, deque([start])
    while queue:
        for parent in reverse.get(queue.popleft(), ()):
            if parent not in seen:
                seen.add(parent)
                queue.append(parent)
    return seen - {start}


def graph_insights(report):
    files = report['files']
    edges = report['module_edges']
    reverse = defaultdict(set)
    for a, b in edges:
        reverse[b].add(a)
    counts = Counter(a for a, b in edges)
    rankings = sorted(range(len(files)), key=lambda i: (-len(reverse[i]), -counts[i], files[i]['path']))
    return dict(cycles=[[files[i]['path'] for i in g] for g in components(len(files), edges)],
                hotspots=[dict(file=files[i]['path'], direct_dependents=len(reverse[i]), imports=counts[i], transitive_dependents=len(reachable(reverse, i))) for i in rankings[:30]],
                caveat='Candidate import edges only; missing edges are not evidence of independence.')


def impact(report, target):
    """Reverse traversal for exact relative paths, exact symbol IDs or names."""
    files = report['files']
    file_ids = {f['path']: i for i, f in enumerate(files)}
    symbol_map = {s['id']: (f['path'], s) for f in files for s in f['symbols']}
    reverse = defaultdict(set)
    call_reverse = defaultdict(set)
    for a, b in report['module_edges']:
        reverse[b].add(a)
    for a, b in report['call_edges']:
        call_reverse[b].add(a)
    matches = []
    target = target.replace('\\', '/')
    if target in file_ids:
        i = file_ids[target]
        matches.append(dict(target=target, kind='file', impacted_files=sorted(files[j]['path'] for j in reachable(reverse, i)), impacted_symbols=[]))
    for sid, (file, s) in symbol_map.items():
        if target not in {sid, s['name'], file + ':' + s['name']}:
            continue
        callers = reachable(call_reverse, sid)
        matches.append(dict(target=f'{file}:{s["line"]} {s["name"]}', kind='symbol', impacted_files=sorted({symbol_map[c][0] for c in callers}), impacted_symbols=sorted(f'{symbol_map[c][0]}:{symbol_map[c][1]["line"]} {symbol_map[c][1]["name"]}' for c in callers)))
    return dict(query=target, matches=matches, caveat='Potential impact from candidate graph, not a proof of runtime impact.')


def snapshot(report):
    return dict(schema=1, project=report['project'], limits=report['limits'], skips=report['skips'], files={f['path']: dict(sha256=f.get('sha256'), language=f['language'], lines=f['lines'], symbols=len(f['symbols'])) for f in report['files']})


def compare(current, old):
    if old.get('schema') != 1 or not isinstance(old.get('files'), dict):
        raise ValueError('Expected a RepoLens snapshot.json (schema 1)')
    before, after = old['files'], current['files']
    common = before.keys() & after.keys()
    return dict(added=sorted(after.keys()-before.keys()), absent=sorted(before.keys()-after.keys()), changed=sorted(k for k in common if before[k].get('sha256') != after[k].get('sha256')), unchanged=sum(before[k].get('sha256') == after[k].get('sha256') for k in common), comparable=old.get('limits') == current.get('limits') and old.get('project') == current.get('project'), caveat='Absent means not scanned now, not necessarily deleted. Changed scan filters and limits affect comparisons.')


def project_profiles(files):
    names = {Path(f['path']).name.lower() for f in files}
    paths = [f['path'].lower() for f in files]
    langs = {f['language'] for f in files}
    signals = {
        'Python application / library': bool({'pyproject.toml','setup.py','requirements.txt'} & names) or 'Python' in langs,
        'Web frontend': bool({'HTML','CSS','Vue','Svelte'} & langs) or bool({'vite.config.ts','next.config.js','angular.json'} & names),
        'JavaScript / Node workspace': 'package.json' in names,
        'JVM / Android': bool({'pom.xml','build.gradle','build.gradle.kts','androidmanifest.xml'} & names),
        '.NET': any(p.endswith(('.csproj','.fsproj','.sln')) for p in paths),
        'Go / Rust / native systems': bool({'go.mod','cargo.toml','cmakelists.txt','makefile'} & names),
        'Data / ML / notebooks': 'Notebook' in langs or any('notebook' in p or 'train' in Path(p).stem for p in paths),
        'Database / analytics': 'SQL' in langs or 'dbt_project.yml' in names,
        'Infrastructure / platform': bool({'Terraform','HCL','Docker','Ansible','Kubernetes'} & langs) or any(f['role'] in {'CI/CD configuration','Infrastructure as code','Container / deployment configuration'} for f in files),
        'Mobile / cross-platform': bool({'pubspec.yaml','androidmanifest.xml','info.plist'} & names),
        'Game / embedded / hardware': bool({'project.godot','platformio.ini'} & names) or bool({'Verilog','VHDL','GDScript','Shader'} & langs),
        'Documentation / static content': bool({'Markdown','AsciiDoc','Text'} & langs),
        'API contracts / service interfaces': bool({'GraphQL','Protocol Buffers','OpenAPI'} & langs),
    }
    return [k for k, present in signals.items() if present] or ['Unclassified scanned project']


def content_evidence(text, lang, path):
    """Metadata only: avoid literal source and arbitrary string values."""
    n = Path(path).name.lower()
    facts = []
    def add(kind, name, line):
        if len(facts) < 300 and re.fullmatch(r'[\w./:{}@+\-<>*]{1,180}', name):
            facts.append(dict(kind=kind, name=name, line=line))
    if n.endswith('.ipynb'):
        try:
            notebook = json.loads(text)
            for i, cell in enumerate(notebook.get('cells', [])):
                kind = cell.get('cell_type','unknown')
                if kind in {'code','markdown','raw'}:
                    add('Notebook cell '+kind, f'cell-{i+1}', 1)
        except (ValueError, AttributeError, TypeError, RecursionError):
            pass
    patterns = {
        'GraphQL': [('GraphQL definition', r'(?m)^\s*(?:type|input|interface|enum|scalar|union|fragment|query|mutation|subscription)\s+(\w+)')],
        'Protocol Buffers': [('Protobuf declaration', r'\b(?:message|service|rpc|enum)\s+(\w+)')],
        'OpenAPI': [('OpenAPI path candidate', r'(?m)^\s*["\']?(/[\w/{}.-]+)["\']?\s*:')],
        'HTML': [('HTML element ID', r'\bid=["\']([\w.-]+)["\']')],
        'CSS': [('CSS selector candidate', r'(?m)^\s*([.#][\w-]+)\s*\{')],
        'Make': [('Make target candidate',r'(?m)^([\w.-]+):(?:\s|$)')],
        'CMake': [('CMake target candidate',r'(?i)\b(?:add_executable|add_library)\s*\(\s*([\w.-]+)')],
        'Verilog': [('Hardware module',r'\bmodule\s+(\w+)')],
        'VHDL': [('Hardware entity',r'(?i)\bentity\s+(\w+)\s+is')],
    }
    for kind, pattern in patterns.get(lang, []):
        for m in re.finditer(pattern, text):
            add(kind, m[1], text.count('\n',0,m.start())+1)
    if n in {'openapi.json','swagger.json'}:
        try:
            for p in json.loads(text).get('paths', {}):
                add('OpenAPI path candidate', p, 1)
        except (ValueError, AttributeError, TypeError, RecursionError):
            pass
    if lang in {'YAML','OpenAPI','Ansible','Kubernetes'}:
        for m in re.finditer(r'(?m)^\s*(?:kind|apiVersion):\s*([\w./-]+)\s*$',text):
            add('YAML resource clue',m[1],text.count('\n',0,m.start())+1)
    return facts


def fingerprints(text, language, symbols):
    """Exact normalized body candidates, not semantic clone detection."""
    lines = mask(text,language).splitlines()
    results = []
    for s in symbols:
        if 'function' not in s['kind'] or s['end']-s['line'] < 5:
            continue
        block = '\n'.join(lines[s['line']-1:s['end']])
        tokens = re.findall(r'\w+|[^\w\s]', block)
        if len(tokens) >= 35:
            results.append(dict(line=s['line'],name=s['name'],fingerprint=sha256(' '.join(tokens).encode()).hexdigest()))
    return results


def parse_evidence(path, kind):
    """Import user-supplied existing results, never run target tests."""
    text = read_artifact(path)
    if kind == 'lcov':
        found = {}
        source = None
        for line in text.splitlines():
            if line.startswith('SF:'):
                source = line[3:].replace('\\','/')
            elif line.startswith('DA:') and source:
                parts = line[3:].split(',')
                if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                    found[(source,int(parts[0]))] = max(int(parts[1]),found.get((source,int(parts[0])),0))
            elif line == 'end_of_record':
                source = None
        return dict(kind=kind, covered=sum(v>0 for v in found.values()), total=len(found), caveat='Imported LCOV line counts; source identities are taken from the input but not exported. Verify report age and mapping.')
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise ValueError('XML DTD/entity declarations are not allowed')
    root = ET.fromstring(text)
    if kind == 'junit':
        cases = list(root.iter('testcase'))
        return dict(kind=kind, tests=len(cases), failures=sum(c.find('failure') is not None for c in cases), errors=sum(c.find('error') is not None for c in cases), skipped=sum(c.find('skipped') is not None for c in cases), caveat='Imported JUnit testcase elements; not executed or freshness-verified.')
    if kind == 'cobertura':
        covered, total = int(root.attrib['lines-covered']), int(root.attrib['lines-valid'])
        if not 0 <= covered <= total:
            raise ValueError('Invalid coverage totals')
        return dict(kind=kind,covered=covered,total=total,caveat='Imported Cobertura summary, not measured by RepoLens.')
    raise ValueError('Unsupported result format')


def enrich_advanced(report, prior=None, impacts=(), evidence=()):
    clones = defaultdict(list)
    for f in report['files']:
        for item in f.get('fingerprints',[]):
            clones[item['fingerprint']].append(f'{f["path"]}:{item["line"]} {item["name"]}')
    snap = snapshot(report)
    report['advanced'] = dict(profiles=project_profiles(report['files']), graph=graph_insights(report), duplicate_candidates=[v for v in clones.values() if len(v)>1], impacts=[impact(report,x) for x in impacts], comparison=compare(snap,prior) if prior is not None else None, imported_evidence=list(evidence), snapshot=snap)
    return report


def search(report, question, limit=12):
    terms = set(re.findall(r'[\w.-]+',question.lower())) - {'the','a','an','how','what','does','is','in','to','of','and','where','which','explain'}
    hits = []
    for f in report['files']:
        for s in f['symbols'] or [dict(name='',line=1,end=f['lines'],explanation=f['role'],calls=[],parameters=[])]:
            heading=f['path']+' '+s['name']
            body=' '.join([s['explanation'],*s.get('calls',[]),*s.get('parameters',[]),f['role'],f['language']])
            score=sum(4*(t in heading.lower())+int(t in body.lower()) for t in terms)
            if score:
                hits.append((score,dict(file=f['path'],line=s['line'],end=s['end'],symbol=s['name'],evidence=s['explanation'])))
    return [h for _,h in sorted(hits,key=lambda x:(-x[0],x[1]['file'],x[1]['line']))[:limit]]


def write_exports(report,out):
    adv = report['advanced']
    (out/'snapshot.json').write_text(json.dumps(adv['snapshot'],indent=2),encoding='utf-8')
    # CycloneDX component inventory: names only, no claim of resolved versions or transitive completeness.
    packages=sorted({d['name'] for d in report['dependencies']})
    bom=dict(bomFormat='CycloneDX',specVersion='1.5',version=1,metadata={'component':{'type':'application','name':report['project']},'properties':[{'name':'repolens:scope','value':'Declared package names only; incomplete, versions not resolved'}]},components=[{'type':'library','name':name} for name in packages])
    (out/'sbom.cdx.json').write_text(json.dumps(bom,indent=2),encoding='utf-8')
    # SARIF candidates for compatible review tools; never report confirmed vulnerabilities.
    rules=sorted({x['category'] for x in report['findings']})
    from urllib.parse import quote
    sarif={'version':'2.1.0','$schema':'https://json.schemastore.org/sarif-2.1.0.json','runs':[{'tool':{'driver':{'name':'RepoLens AI','version':'3.0.0','rules':[{'id':f'REPOLENS-{i:03}','name':name} for i,name in enumerate(rules)]}},'results':[{'ruleId':f'REPOLENS-{rules.index(x["category"]):03}','level':'note','message':{'text':x['detail']},'locations':[{'physicalLocation':{'artifactLocation':{'uri':quote(x['file'],safe='/')},'region':{'startLine':max(1,x['line'])}}}]} for x in report['findings']]}]}
    (out/'findings.sarif').write_text(json.dumps(sarif,indent=2),encoding='utf-8')
    from .report import csv_write
    csv_write(out/'dependency-hotspots.csv',adv['graph']['hotspots'],['file','direct_dependents','imports','transitive_dependents'])
    trace=[dict(test_id=t['id'],source=t['source'],level=t['level'],priority=t['priority'],verification='Not executed') for t in report['tests']]
    csv_write(out/'traceability.csv',trace,['test_id','source','level','priority','verification'])
