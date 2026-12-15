"""Editable Mermaid and offline SVG graph exports. Edges are static candidates."""
import html
import re
from pathlib import Path

def esc(x): return html.escape(str(x),quote=True)
def safe(x): return re.sub(r'[^\w ./():@+\-]','_',str(x))[:180]

def write_graph(out,name,title,nodes,edges,limit=100):
    # All nodes and edges are represented in Mermaid; SVG limits avoid unreadable large diagrams.
    lines=['flowchart LR']+[f'  {k}["{safe(v)}"]' for k,v in nodes.items()]+[f'  {a} --> {b}' for a,b in edges if a in nodes and b in nodes]
    (out/(name+'.mmd')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    subset=dict(list(nodes.items())[:limit]); subset_edges=[(a,b) for a,b in edges if a in subset and b in subset][:250]
    h=max(100,75+len(subset)*33); width=1040; pos={k:63+i*33 for i,k in enumerate(subset)}
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}" role="img"><title>{esc(title)}</title><rect width="100%" height="100%" fill="#f8fafc"/><defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8Z" fill="#64748b"/></marker></defs><text x="18" y="25" font-family="sans-serif" font-size="15" font-weight="bold" fill="#172554">{esc(title)}</text>']
    if not subset: svg.append('<text x="18" y="60" font-family="sans-serif" fill="#475569">No relevant evidence detected.</text>')
    for i,(a,b) in enumerate(subset_edges):
        bend=620+(i%13)*28
        svg.append(f'<path d="M550 {pos[a]} C{bend} {pos[a]},{bend} {pos[b]},550 {pos[b]}" fill="none" stroke="#64748b" stroke-opacity=".65" marker-end="url(#a)"/>')
    for k,v in subset.items(): svg.append(f'<rect x="18" y="{pos[k]-12}" width="532" height="25" rx="5" fill="#e0eaf7" stroke="#a7bdd9"/><text x="27" y="{pos[k]+4}" font-family="monospace" font-size="12" fill="#172554">{esc(v[:72])}</text>')
    svg.append('</svg>'); (out/(name+'.svg')).write_text(''.join(svg),encoding='utf-8')
    return dict(name=name,title=title,nodes=len(nodes),edges=len(edges),svg_nodes=len(subset),svg_edges=len(subset_edges))

def generate(report,out):
    d=out/'diagrams'; d.mkdir(); files=report['files']; results=[]
    def add(name,title,nodes,edges): results.append(write_graph(d,name,title,nodes,edges))
    nodes={f'F{i}':f['path'] for i,f in enumerate(files)}
    add('module-dependencies','Candidate internal module dependencies',nodes,[(f'F{a}',f'F{b}') for a,b in report['module_edges']])
    sn={s['id']:f'{f["path"]}: {s["name"]}' for f in files for s in f['symbols'] if 'function' in s['kind']}
    add('function-calls','Candidate function call graph',sn,report['call_edges'])
    cn={s['id']:f'{f["path"]}: {s["name"]}' for f in files for s in f['symbols'] if 'class' in s['kind']}; ce=[]
    for f in files:
        for s in f['symbols']:
            if s['id'] not in cn: continue
            for base in s.get('bases',[]):
                matches=[k for k,v in cn.items() if v.split(': ')[-1]==base]
                if len(matches)==1: ce.append((s['id'],matches[0]))
    add('class-types','Class/type inventory and detected Python inheritance',cn,ce)
    # Directory edges are factual containment, not a runtime architecture.
    paths={'':'D0'}; dn={'D0':report['project']}; de=[]
    for f in files:
        parts=f['path'].split('/'); parent=''
        for part in parts:
            p=(parent+'/'+part).lstrip('/')
            if p not in paths:
                k=f'D{len(paths)}'; paths[p]=k; dn[k]=p; de.append((paths[parent],k))
            parent=p
    add('directory-tree','Scanned directory containment',dn,de)
    tn={}; te=[]; tablemap={}
    for f in files:
        for t in f['schema']:
            k=f'T{len(tn)}'; tn[k]=t['table']+' ('+', '.join(c['name'] for c in t['columns'])+')'; tablemap.setdefault(t['table'],[]).append(k)
    for f in files:
        for t in f['schema']:
            src=tablemap[t['table']]
            for r in t['references']:
                dst=tablemap.get(r['table'],[])
                if len(src)==len(dst)==1: te.append((src[0],dst[0]))
    add('database-relationships','SQL table and foreign-key candidates',tn,te)
    an={}; ae=[]
    for i,f in enumerate(files):
        for r in f['routes']:
            k=f'R{len(an)}'; an[k]=r['method']+' '+r['path']; an[f'F{i}']=f['path']; ae.append((k,f'F{i}'))
    add('api-map','Candidate API routes to source files',an,ae)
    rn={'P0':report['project']}; re=[]; roles={}
    for i,f in enumerate(files):
        role=f['role']; k=roles.setdefault(role,f'A{len(roles)+1}'); rn[k]=role; rn[f'F{i}']=f['path']; re.append((k,f'F{i}'))
    re.extend(('P0',k) for k in roles.values()); add('architecture-inventory','Logical role grouping (not runtime topology)',rn,re)
    depn={'P0':report['project']}; dee=[]
    for i,f in enumerate(files):
        if f['role'] in {'CI/CD configuration','Infrastructure as code','Container / deployment configuration'} or f['facts']:
            k=f'F{i}'; depn[k]=f['path']; dee.append(('P0',k))
            for j,fact in enumerate(f['facts']):
                v=f'F{i}X{j}'; depn[v]=fact['kind']+': '+fact['name']; dee.append((k,v))
    add('deployment-evidence','Build, deployment and configuration evidence',depn,dee)
    if 'advanced' in report:
        groups=report['advanced']['graph']['cycles']; n={}; e=[]
        for i,group in enumerate(groups):
            k=f'C{i}'; n[k]=f'Cycle group {i+1}'
            for j,path in enumerate(group):
                v=f'C{i}F{j}'; n[v]=path; e.append((k,v))
        add('dependency-cycles','Candidate cyclic dependency groups',n,e)
        n={}; e=[]
        for i,result in enumerate(report['advanced']['impacts']):
            for j,match in enumerate(result['matches']):
                k=f'I{i}M{j}'; n[k]=match['target']
                for q,file in enumerate(match['impacted_files']):
                    v=f'I{i}M{j}F{q}'; n[v]=file; e.append((k,v))
        add('change-impact','Potential downstream change impact',n,e)
        n={}; e=[]; refs={}
        for i,t in enumerate(report['tests']):
            k=refs.setdefault(t['source'],f'R{len(refs)}'); n[k]=t['source']; v=f'Q{i}'; n[v]=t['id']+' '+t['level']; e.append((k,v))
        add('test-traceability','Proposed tests mapped to source evidence',n,e)
        n={}; e=[]
        for f in files:
            for s in f['symbols']:
                if not s.get('steps'): continue
                k=s['id']; n[k]=f'{f["path"]}: {s["name"]}'
                for j,step in enumerate(s['steps']):
                    v=f'{k}O{j}'; n[v]=str(step['line'])+' '+step['operation']; e.append((k,v))
        add('function-operations','Detected function operations (not execution order)',n,e)
    return results
