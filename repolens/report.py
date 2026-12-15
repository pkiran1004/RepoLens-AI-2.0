"""Offline HTML, Markdown, CSV and JSON reports."""
import csv
import html
import json
from pathlib import Path

def esc(v): return html.escape(str(v),quote=True)
def flat(v): return ', '.join(map(str,v)) if isinstance(v,list) else str(v)
def mdclean(v): return html.escape(flat(v),quote=False).replace('|','\\|').replace('\n',' ')

class Document:
    def __init__(self): self.h=[]; self.m=[]; self.nav=[]; self.n=0
    def heading(self,v,level=2):
        self.n+=1; k=f'section-{self.n}'; self.h.append(f'<h{level} id="{k}">{esc(v)}</h{level}>'); self.m.append('#'*level+' '+mdclean(v)+'\n')
        if level==2: self.nav.append((k,v))
    def para(self,v): self.h.append('<p>'+esc(v)+'</p>'); self.m.append(html.escape(str(v),quote=False)+'\n')
    def table(self,headers,rows):
        rows=list(rows); self.h.append('<div class="tablewrap"><table><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(flat(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'); self.m+=['| '+' | '.join(map(mdclean,headers))+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(mdclean,r))+' |' for r in rows]+['']
        if not rows: self.para('No applicable evidence detected in scanned files.')
    def diagram(self,d):
        name=d['name']; self.heading(d['title'],3); self.para(f'{d["nodes"]} nodes, {d["edges"]} edges; SVG preview shows {d["svg_nodes"]} nodes and {d["svg_edges"]} edges. Mermaid contains all generated graph nodes and edges.')
        self.h.append(f'<p><a href="diagrams/{name}.mmd">Editable Mermaid</a> · <a href="diagrams/{name}.svg">Open SVG</a></p><div class="diagram"><img src="diagrams/{name}.svg" alt="{esc(d["title"])}"></div>'); self.m.append(f'[SVG](diagrams/{name}.svg) · [Mermaid source](diagrams/{name}.mmd)\n')
    def save(self,out,title):
        css='''*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#172554;font:15px/1.55 system-ui,sans-serif}main{max-width:1300px;margin:auto;background:white;padding:36px}h1{font-size:2rem;line-height:1.2}h2{border-bottom:2px solid #dbeafe;padding-bottom:8px;margin-top:42px}h3{margin-top:28px}p{white-space:pre-wrap;overflow-wrap:anywhere}nav{display:flex;flex-wrap:wrap;gap:8px 18px;background:#eff6ff;padding:18px;border-radius:8px}a{color:#1d4ed8}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:9px;border-bottom:1px solid #dbe4ef;vertical-align:top;overflow-wrap:anywhere}th{background:#e0eaf7}tr:nth-child(even){background:#f8fafc}.tablewrap{overflow:auto}.diagram{max-height:650px;overflow:auto;border:1px solid #dbe4ef;border-radius:6px}.diagram img{width:100%;display:block}button{background:#1e40af;color:white;border:none;border-radius:6px;padding:12px 18px;cursor:pointer}input{padding:10px;border:1px solid #94a3b8;border-radius:6px;margin-left:8px;width:min(380px,90%)}.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}@media(max-width:700px){main{padding:16px}}@media print{main{padding:0}.toolbar,nav{display:none}.tablewrap,.diagram{overflow:visible;max-height:none}tr{break-inside:avoid}h2,h3{break-after:avoid}.diagram img{max-height:700px;object-fit:contain}body{background:white}}'''
        nav='<nav aria-label="Report sections">'+''.join(f'<a href="#{k}">{esc(v)}</a>' for k,v in self.nav)+'</nav>'
        toolbar='<div class="toolbar"><button onclick="window.print()">Print / Save PDF</button><input id="search" placeholder="Filter all table rows" aria-label="Filter table rows"></div>'
        script='<script>document.getElementById("search").addEventListener("input",function(){const q=this.value.toLowerCase();document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q));});</script>'
        (out/'report.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\' file:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>'+esc(title)+'</title><style>'+css+'</style></head><body><main>'+toolbar+nav+''.join(self.h)+'</main>'+script+'</body></html>',encoding='utf-8')
        (out/'report.md').write_text('\n'.join(self.m),encoding='utf-8')

def csv_write(path,rows,fields):
    def safe(v):
        v=flat(v); return "'"+v if v.lstrip().startswith(('=','+','-','@','\t','\r')) else v
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows({k:safe(r.get(k,'')) for k in fields} for r in rows)

def render(r,out):
    d=Document(); fs=r['files']; syms=[(f,s) for f in fs for s in f['symbols']]; tests=[f for f in fs if f['test']]; title='RepoLens AI 2.0 — '+r['project']; d.heading(title,1)
    d.para('Local read-only repository analysis. Facts are bounded by scanned files. Python AST and optional syntax trees extract declarations; heuristics are approximate. No project source, commands, dependencies or tests were executed. Graphs are not verified runtime traces. AI output is advisory and may be wrong. Do not distribute reports without inspecting them for confidential metadata.')
    d.heading('Executive overview'); d.para(f'{len(fs)} files analyzed · {sum(f["lines"] for f in fs)} physical lines · {len(syms)} symbol candidates · {len(tests)} test-like files · {len(r["tests"])} proposed test scenarios · {len(r["findings"])} review findings.')
    d.table(['Language','Files','Lines','Symbols'],[(k,v,sum(f['lines'] for f in fs if f['language']==k),sum(len(f['symbols']) for f in fs if f['language']==k)) for k,v in r['languages'].items()]); d.para('Business purpose is not automatically verified by static analysis. Use the README, requirements and AI narrative (if enabled) to confirm it.')
    d.heading('Beginner onboarding and learning path'); d.para('1. Read recognized README files and the project inventory. 2. Identify the entry points and manifest requirements. 3. Read the candidate module graph and inspect imported files. 4. Follow function call candidates and review parameters, branches and return forms. 5. Review API/database and environment/configuration sections. 6. Discuss missing requirements with maintainers. 7. Build and run tests in an isolated, authorized environment.')
    priority={'Onboarding documentation':0,'Dependency / build manifest':1,'Candidate entry point':2,'Routing':3,'Request handling':3,'Service / business logic':4,'Data model':5,'Database script':5,'Test code / resource':6}
    d.table(['Read order','Source','Reason'],[(i+1,f['path'],f['role']) for i,f in enumerate(sorted(fs,key=lambda f:(priority.get(f['role'].split(' (')[0],7),f['path'])))])
    d.heading('Analysis coverage and limitations'); d.table(['Method','Files'],r['coverage'].items()); d.table(['Skipped category','Count'],r['skips'].items()); d.para('Scan limits: '+str(r['limits'])+'. Ignored directory counts are not file counts. File classification, routes, SQL, framework matches and static call targets can be incomplete or false positives. No dynamic dispatch, reflection, runtime dependency resolution, coverage measurement, vulnerability database audit, or semantic type checking.')
    d.heading('Technology stack and dependencies'); d.table(['Manifest','Group','Package / module name'],[(x['file'],x['group'],x['name']) for x in r['dependencies']]); d.para('Declared names only; installed versions, compatibility and vulnerabilities are not established.'); d.table(['Source','Import candidates'],[(f['path'],f['imports']) for f in fs if f['imports']])
    d.heading('Project structure and architecture'); d.table(['Path','Language','Physical / nonblank lines','Role','Analysis'],[(f['path'],f['language'],f'{f["lines"]} / {f["nonblank_lines"]}',f['role'],f['analysis']) for f in fs]); d.table(['Importer','Candidate imported file'],[(fs[a]['path'],fs[b]['path']) for a,b in r['module_edges']]); d.para('Architecture roles are grouped from file names and configuration clues; confirm actual deployed services and network connections.')
    d.heading('Entry points and execution flow'); d.table(['Source','Reason'],[(f['path'],f['role']) for f in fs if f['role']=='Candidate entry point' or any(s['name']=='main' for s in f['symbols'])]); lookup={s['id']:f'{f["path"]}:{s["line"]} {s["name"]}' for f,s in syms}; d.table(['Caller','Candidate callee'],[(lookup[a],lookup[b]) for a,b in r['call_edges']]); d.para(f'{r["unresolved_calls"]} call expressions have no unique non-self match. Execution order and sequence diagrams require runtime evidence.')
    d.heading('Detailed file and function reference')
    for f in fs:
        d.heading(f['path'],3); d.para(f'{f["language"]} · {f["lines"]} lines · {f["role"]} · {f["analysis"]} · parser status: {f["parse_status"]}. '+(' '.join(f['notes']) if f['notes'] else ''))
        if f['imports']: d.para('Import candidates: '+', '.join(f['imports']))
        if f['env']: d.para('Environment variable names: '+', '.join(f['env']))
        for s in f['symbols']:
            d.heading(f'{s["name"]} — lines {s["line"]}–{s["end"]}',4); d.para(s['explanation']); d.table(['Attribute','Extracted evidence'],[('Symbol ID',s['id']),('Kind',s['kind']),('Confidence',s['confidence']),('Parameters',s['parameters']),('Return annotation',s.get('return_annotation','not applicable')),('Return expression forms',s.get('return_forms',[])),('Raised exception expressions',s.get('raises',[])),('Base classes',s.get('bases',[])),('Branch indicators',s['branch_points']),('Calls',s['calls']),('Return keyword count',s.get('return_count','not measured'))]);
            if s.get('steps'): d.table(['Line','Detected statement / keyword (not runtime order)'],[(step['line'],step['operation']) for step in s['steps']])
        if not f['symbols']: d.para('No mapped function/class declarations extracted; inspect supporting content directly.')
        if f['facts']: d.table(['Configuration evidence','Name','Line'],[(x['kind'],x['name'],x['line']) for x in f['facts']])
    d.heading('API and request handling'); d.table(['Source','Method/decorator','Route candidate','Handler'],[(f'{f["path"]}:{a["line"]}',a['method'],a['path'],a['handler']) for f in fs for a in f['routes']]); d.para('Endpoint registration, authentication, request and response schemas are not verified; controller prefixes may be missing.')
    d.heading('Database and data model'); d.table(['Source','Table candidate','Column candidates','References'],[(f'{f["path"]}:{t["line"]}',t['table'],[c['name']+' '+c['type'] for c in t['columns']],[x['table']+'.'+x['column'] for x in t['references']]) for f in fs for t in f['schema']]); d.para('Simple CREATE TABLE extraction only; ORM models, migrations and live schema may differ.')
    d.heading('Configuration, environment and DevOps'); d.table(['Source','Kind','Evidence','Line'],[(f['path'],x['kind'],x['name'],x['line']) for f in fs for x in f['facts']]); d.table(['Source','Variable names'],[(f['path'],f['env']) for f in fs if f['env']]); d.para('Verify setup instructions, runtime versions, variable values, build commands, permissions, resource sizing, deployment sequencing and rollback with project documentation. No installation or deployment performed.')
    d.heading('Architecture and technical diagrams')
    for g in r['diagrams']: d.diagram(g)
    d.heading('Security and maintainability review'); d.table(['Source','Category','Review note'],[(f'{x["file"]}:{x["line"]}',x['category'],x['detail']) for x in r['findings']]); d.para('Pattern findings are review candidates. Absence of findings does not establish security. Use language-specific linters, secret scanners, SAST and dependency audits separately.')
    d.heading('Testing strategy and existing tests'); d.table(['Test file','Language','Extracted symbols'],[(f['path'],f['language'],len(f['symbols'])) for f in tests]); d.para('Actual pass rate and line/branch coverage: unknown. Suggested approach: establish requirements, prepare isolated test data, verify unit contracts, integrate services with controlled fixtures, perform system/API and regression tests, then test security/performance/accessibility where applicable. Record expected vs actual and link defects to evidence.')
    d.heading('Project-specific test case catalog'); d.table(['ID','Priority','Level','Source','Scenario','Expected result','Status'],[(x['id'],x['priority'],x['level'],x['source'],x['scenario'],x['expected'],x['status']) for x in r['tests']]); d.para('Expected results are generic contract placeholders until verified. Export test-cases.csv for test management.')
    d.heading('Readiness evidence index and future scope'); sc=r['readiness']; d.para(f'Artifact evidence index: {sc["percent"] if sc["percent"] is not None else "unknown"}'+('%' if sc['percent'] is not None else '')+f' ({sc["earned"]}/{sc["available"]} available points). '+sc['meaning']); d.table(['Signal','Weight','Status'],[(s['signal'],s['weight'],s['status']) for s in sc['signals']]); d.table(['Evidence','Recommended next action'],[(x['evidence'],x['recommendation']) for x in r['future']]); d.para('Product potential, scalability, business value, performance and actual release readiness are not inferable from file presence alone.')
    d.heading('Interview preparation and troubleshooting'); d.table(['Question','Where to investigate'],[('What problem does this project solve?','README, requirements, entry points'),('What happens when the application starts?','Entry points, call graph, deployment configuration'),('How do components communicate?','Imports, routes and module graph'),('How is data stored?','SQL schema and model files'),('How would you test a failure?','Test case catalog, branch indicators, existing tests'),('How is the project deployed and rolled back?','CI/CD, Docker and IaC evidence'),('What would you improve first?','Review findings, future scope and requirements')]); d.para('If startup fails, verify runtime versions, dependency installation, environment variables, ports and logs in an isolated environment. If a route fails, confirm registration and input contract. If a test fails, isolate the fixture and compare actual behavior with the agreed contract.')
    if 'advanced' in r:
        a=r['advanced']; d.heading('Advanced project intelligence'); d.para('Project profile candidates: '+', '.join(a['profiles']))
        d.para(a['graph']['caveat']); d.table(['File','Direct dependents','Imports','Transitive dependents'],[(x['file'],x['direct_dependents'],x['imports'],x['transitive_dependents']) for x in a['graph']['hotspots']])
        d.heading('Dependency cycles',3); d.table(['Cycle members (candidate SCC)'],[(x,) for x in a['graph']['cycles']])
        d.heading('Normalized duplicate candidates',3); d.para('Equal token fingerprints after comment/string masking; not semantic duplication. Review before refactoring.'); d.table(['Matching declarations'],[(x,) for x in a['duplicate_candidates']])
        d.heading('Change impact analysis',3)
        for i in a['impacts']:
            d.para(i['query']+' — '+i['caveat']); d.table(['Target','Kind','Potentially affected files','Potentially affected symbols'],[(x['target'],x['kind'],x['impacted_files'],x['impacted_symbols']) for x in i['matches']])
        d.heading('Snapshot comparison',3)
        if a['comparison']:
            c=a['comparison']; d.para(c['caveat']+' Matching project name and limits: '+str(c['comparable'])); d.table(['Status','File'],[(k,x) for k in ('added','absent','changed') for x in c[k]]); d.para('Unchanged files: '+str(c['unchanged']))
        else: d.para('No earlier snapshot supplied. Use snapshot.json for a future comparison.')
        d.heading('Imported test and coverage evidence',3)
        for e in a['imported_evidence']: d.table(['Metric','Imported value'],e.items())
        if not a['imported_evidence']: d.para('No existing test or coverage result files supplied. Actual test and coverage results are unknown.')
        d.para('Additional exports: snapshot.json, sbom.cdx.json (declared package-name inventory, not a resolved SBOM), dependency-hotspots.csv, traceability.csv, findings.sarif.')
    if r.get('questions'):
        d.heading('Project questions and source-linked search')
        for q in r['questions']:
            d.heading(q['question'],3); d.table(['File','Line range','Symbol','Evidence'],[(h['file'],f'{h["line"]}–{h["end"]}',h['symbol'],h['evidence']) for h in q['hits']]); d.para(q['answer'] or 'No AI answer requested or available; keyword matches only.')
    d.heading('Optional local AI explanations'); d.para(r['ai_status']);
    if r['ai_overview']: d.heading('AI project narrative',3); d.para(r['ai_overview'])
    for a in r['ai_files']: d.heading(a['file']+' — '+', '.join(a['symbols']),3); d.para(a['text'])
    d.save(out,title); (out/'report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8')
    csv_write(out/'test-cases.csv',r['tests'],['id','priority','level','source','scenario','expected','status']); csv_write(out/'symbols.csv',[dict(file=f['path'],language=f['language'],**s) for f,s in syms],['id','file','language','kind','name','line','end','parameters','calls','branch_points','confidence','explanation']); csv_write(out/'findings.csv',r['findings'],['file','line','category','detail']); csv_write(out/'files.csv',fs,['path','language','lines','nonblank_lines','bytes','role','analysis','parse_status'])
