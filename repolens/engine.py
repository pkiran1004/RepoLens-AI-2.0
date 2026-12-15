"""Scanner, configuration evidence, candidate relationships and test recommendations."""
import collections
import hashlib
import csv
import fnmatch
import json
import os
import posixpath
import re
import stat
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from .parsers import LANG,SPECIAL,analyze,mask

SKIP={'.git','.svn','.hg','node_modules','vendor','venv','.venv','__pycache__','dist','build','target','coverage','.next','.idea','.pytest_cache','.mypy_cache','.terraform','bin','obj','.gradle','.cache'}
SECRET=re.compile(r'(^|[._-])(secrets?|credentials?|passwords?|tokens?|private[_-]?key)([._-]|$)',re.I)
SENSITIVE_VALUE=re.compile(r'(?i)(?:api[_-]?key|password|passwd|secret|access[_-]?token|client[_-]?secret)\s*[=:]\s*[\'\"][^\'\"\n]{4,}[\'\"]|-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,})\b')
MANIFEST={'package.json','requirements.txt','pyproject.toml','pom.xml','build.gradle','build.gradle.kts','go.mod','cargo.toml','gemfile','composer.json','pubspec.yaml','pipfile','dockerfile','compose.yaml','docker-compose.yml','docker-compose.yaml','compose.yml','jenkinsfile','makefile'}

def sensitive(n):
    n=n.lower(); return n.startswith('.env') or n in {'.npmrc','.pypirc','id_rsa','id_ed25519','kubeconfig','terraform.tfstate','.netrc'} or n.endswith(('.pem','.key','.p12','.pfx','.jks','.tfstate','.tfstate.backup','.tfvars','.tfvars.json')) or bool(SECRET.search(n))

def is_test(path):
    p=Path(path); n=p.name.lower()
    return any(x.lower() in {'tests','test','__tests__','spec','specs'} for x in p.parts[:-1]) or n.startswith('test_') or bool(re.search(r'(_test\.|\.test\.|\.spec\.|test\.java$|tests\.cs$|test\.kt$|_spec\.rb$)',n))

def classify(path,lang):
    p=Path(path); n=p.name.lower()
    if path.startswith('.github/workflows/') or n in {'jenkinsfile','.gitlab-ci.yml','azure-pipelines.yml','bitbucket-pipelines.yml'}: return 'CI/CD configuration'
    if is_test(path): return 'Test code / resource'
    if n.startswith('readme'): return 'Onboarding documentation'
    if lang in {'Terraform','HCL'}: return 'Infrastructure as code'
    if lang=='Docker' or n.startswith(('compose.','docker-compose.')): return 'Container / deployment configuration'
    if lang=='SQL': return 'Database script'
    if n in MANIFEST or n.endswith('.csproj'): return 'Dependency / build manifest'
    if n in {'main.py','app.py','manage.py','main.go','index.js','server.js','main.ts','program.cs','main.rs','app.ts','main.java','index.ts'}: return 'Candidate entry point'
    for term,role in [('controller','Request handling'),('route','Routing'),('service','Service / business logic'),('model','Data model'),('repository','Data access'),('middleware','Middleware'),('component','UI component'),('migration','Database migration'),('config','Configuration'),('util','Shared utility')]:
        if term in path.lower(): return role+' (path inference)'
    return 'Source / supporting file'

def dep(manifest,group,name):
    if isinstance(name,str) and re.fullmatch(r'[@\w./:+-]{1,200}',name): return dict(file=manifest,group=group,name=name)

def configuration(text,path,lang):
    n=Path(path).name.lower(); deps=[]; facts=[]; schema=[]; env=[]; notes=[]
    def add(group,name):
        d=dep(path,group,name)
        if d: deps.append(d)
    def fact(kind,name,line=1):
        if re.fullmatch(r'[\w./:@+\-]{1,180}',name): facts.append(dict(kind=kind,name=name,line=line))
    try:
        if n in {'package.json','composer.json'}:
            data=json.loads(text)
            for g in ('dependencies','devDependencies','peerDependencies','optionalDependencies','require','require-dev'):
                if isinstance(data.get(g),dict):
                    for k in data[g]: add(g,k)
            for k in data.get('scripts',{}) if isinstance(data.get('scripts'),dict) else []: fact('Script name (command not executed)',k)
        elif n.startswith('requirements') and n.endswith('.txt'):
            for l in text.splitlines():
                m=re.match(r'^\s*([\w.-]+)(?=\s*(?:[<>=!~;\[]|$))',l)
                if m: add('requirements',m[1])
        elif n in {'pyproject.toml','cargo.toml','pipfile'}:
            d=tomllib.loads(text)
            for x in d.get('project',{}).get('dependencies',[]):
                if isinstance(x,str):
                    m=re.match(r'[\w.-]+',x)
                    if m: add('project dependency',m[0])
            for g in ('dependencies','dev-dependencies','build-dependencies','packages','dev-packages'):
                for k in d.get(g,{}): add(g,k)
            for k in d.get('tool',{}).get('poetry',{}).get('dependencies',{}): add('poetry',k)
            for k in d.get('project',{}).get('scripts',{}): fact('Script name',k)
        elif n=='pom.xml' or n.endswith('.csproj'):
            if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper(): notes.append('XML with DTD/entity skipped.'); return deps,facts,schema,env,notes
            root=ET.fromstring(text)
            for x in root.iter():
                tag=x.tag.split('}')[-1]
                if tag=='dependency':
                    fields={c.tag.split('}')[-1]:c.text for c in x}; add('Maven',str(fields.get('groupId',''))+':'+str(fields.get('artifactId','')))
                if tag=='PackageReference': add('NuGet',x.get('Include',''))
        elif n=='go.mod':
            block=False
            for l in text.splitlines():
                l=l.strip()
                if l.startswith('require ('): block=True; continue
                if l==')': block=False; continue
                m=re.match(r'(?:require\s+)?([\w./-]+)\s+v[\d.]',l)
                if m and (block or l.startswith('require ')): add('Go module',m[1])
        elif n in {'build.gradle','build.gradle.kts'}:
            for m in re.finditer(r'\b(implementation|api|testImplementation|runtimeOnly)\s*\(?\s*[\'\"]([\w.-]+:[\w.-]+)',text): add(m[1],m[2])
        elif n=='gemfile':
            for m in re.finditer(r'\bgem\s+[\'\"]([\w.-]+)',text): add('Ruby gem',m[1])
    except (ValueError,TypeError,AttributeError,ET.ParseError,RecursionError): notes.append('Manifest parsing incomplete; verify file manually.')
    if lang=='Docker':
        for m in re.finditer(r'(?im)^\s*(FROM|EXPOSE|WORKDIR|ENTRYPOINT|CMD|RUN|COPY|ADD|USER|HEALTHCHECK)\b(?:\s+([\w./:@-]+))?',text):
            fact('Docker instruction',m[1].upper(),text.count('\n',0,m.start())+1)
            if m[1].upper()=='FROM' and m[2]: fact('Base image candidate',m[2],text.count('\n',0,m.start())+1)
    if lang in {'Terraform','HCL'}:
        for m in re.finditer(r'(?m)^\s*(resource|data|module|provider|variable|output)\s+"([\w.-]+)"(?:\s+"([\w.-]+)")?',text): fact('Terraform '+m[1],m[2]+('.'+m[3] if m[3] else ''),text.count('\n',0,m.start())+1)
    if lang=='YAML':
        for m in re.finditer(r'(?m)^\s*kind:\s*([\w.-]+)\s*$',text): fact('Kubernetes kind candidate',m[1],text.count('\n',0,m.start())+1)
        if path.startswith('.github/workflows/') or n in {'.gitlab-ci.yml','azure-pipelines.yml','bitbucket-pipelines.yml'}:
            for m in re.finditer(r'(?m)^\s*(?:-\s*)?(uses|stage|name):\s*([\w./@-]+)\s*$',text): fact('CI '+m[1],m[2],text.count('\n',0,m.start())+1)
    if lang=='SQL':
        for m in re.finditer(r'(?is)\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.]+)\s*\((.*?)\)\s*;',text):
            body=m[2]; cols=[]; refs=[]
            for part in re.split(r',\s*(?![^()]*\))',body):
                c=re.match(r'\s*([\w]+)\s+([\w]+)',part)
                if c and c[1].upper() not in {'PRIMARY','FOREIGN','UNIQUE','CONSTRAINT','CHECK'}: cols.append({'name':c[1],'type':c[2]})
                for r in re.finditer(r'(?i)\bREFERENCES\s+([\w.]+)\s*\(\s*(\w+)',part): refs.append({'table':r[1],'column':r[2]})
            schema.append(dict(table=m[1],columns=cols,references=refs,line=text.count('\n',0,m.start())+1))
    for p in [r'\b(?:os\.getenv|os\.environ\.get|os\.Getenv|System\.getenv|Environment\.GetEnvironmentVariable)\s*\(\s*[\'\"]([A-Za-z_][\w]*)[\'\"]',r'\bprocess\.env\.([A-Za-z_][\w]*)',r'\bos\.environ\s*\[\s*[\'\"]([A-Za-z_][\w]*)[\'\"]',r'\$env:([A-Za-z_][\w]*)']:
        env+=re.findall(p,text)
    return deps,facts,schema,sorted(set(env)),notes

def scan(root,out,max_files,max_bytes,enable_ts,ignore,include_unknown=False):
    from .advanced import content_evidence, fingerprints
    files=[]; skips=collections.Counter(); findings=[]; dependencies=[]; total_seen=0
    for base,dirs,names in os.walk(root,followlinks=False):
        b=Path(base); kept=[]
        for d in sorted(dirs):
            q=b/d; rel=q.relative_to(root).as_posix()
            if d.lower() in SKIP or q.is_symlink() or getattr(q,'is_junction',lambda:False)() or q.resolve()==out or sensitive(d) or any(fnmatch.fnmatch(rel,g) or fnmatch.fnmatch(d,g) for g in ignore): skips['excluded directories']+=1
            else: kept.append(d)
        dirs[:]=kept
        for name in sorted(names):
            total_seen+=1; p=b/name; rel=p.relative_to(root).as_posix()
            if p.is_symlink() or sensitive(name) or any(fnmatch.fnmatch(rel,g) or fnmatch.fnmatch(name,g) for g in ignore): skips['sensitive / linked / ignored files']+=1; continue
            n=name.lower(); lang=SPECIAL.get(n) or ('Docker' if n.startswith('dockerfile.') else None) or ('XML' if n.endswith('.csproj') else None) or LANG.get(p.suffix.lower())
            if not lang and include_unknown: lang='Unknown text'
            if not lang: skips['unsupported extension']+=1; continue
            if len(files)>=max_files: skips['file limit']+=1; continue
            try:
                s=p.stat()
                if not stat.S_ISREG(s.st_mode): skips['non-regular file']+=1; continue
                if s.st_size>max_bytes: skips['size limit']+=1; continue
                with p.open('rb') as f: raw=f.read(max_bytes+1)
                if len(raw)>max_bytes: skips['size limit']+=1; continue
                if b'\x00' in raw: skips['binary file']+=1; continue
                text=raw.decode('utf-8-sig')
            except (OSError,UnicodeError): skips['unreadable / non-UTF-8']+=1; continue
            a=analyze(text,lang,p.suffix.lower(),enable_ts)
            deps,facts,schema,env,notes=configuration(text,rel,lang); dependencies.extend(deps)
            facts.extend(content_evidence(text,lang,rel))
            f=dict(path=rel,language=lang,lines=len(text.splitlines()),nonblank_lines=sum(bool(x.strip()) for x in text.splitlines()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),fingerprints=fingerprints(text,lang,a['symbols']) if a['symbols'] else [],role=classify(rel,lang),test=is_test(rel),manifest=n in MANIFEST or n.endswith('.csproj'),**a,facts=facts,schema=schema,env=env)
            f['notes']+=notes
            files.append(f)
            def issue(category,line,detail): findings.append(dict(file=rel,line=line,category=category,detail=detail))
            if a['parse_status']=='failed': issue('Parse failure',1,'Source was not successfully parsed by the current interpreter.')
            for m in SENSITIVE_VALUE.finditer(text): issue('Potential secret',text.count('\n',0,m.start())+1,'Credential-like pattern detected; value omitted. Verify and rotate if real.')
            for sym in a['symbols']:
                if sym['branch_points']>=8: issue('Complexity review',sym['line'],sym['name']+' has multiple detected branch points; consider focused tests.')
                if sym['end']-sym['line']>=80: issue('Maintainability review',sym['line'],sym['name']+' spans at least 81 lines; inspect responsibilities.')
                for call in sym['calls']:
                    if call in {'eval','exec','os.system','pickle.loads','pickle.load','Runtime.exec','child_process.exec','shell_exec','system','subprocess.Popen'}: issue('Security review',sym['line'],f'{sym["name"]}: {call} call expression; verify trust boundary, not a confirmed vulnerability.')
    return files,dict(skips),findings,dependencies,total_seen

def relationships(files):
    aliases=collections.defaultdict(set); paths={f['path']:i for i,f in enumerate(files)}; symbols=collections.defaultdict(list); module_edges=set(); call_edges=set(); unresolved=0
    for i,f in enumerate(files):
        path=Path(f['path']); stem=path.with_suffix('').as_posix(); names={stem,stem.replace('/','.'),path.name,path.stem}
        if path.name=='__init__.py': names.add(path.parent.as_posix().replace('/','.'))
        for a in names: aliases[a].add(i)
        for j,s in enumerate(f['symbols']):
            s['id']=f'F{i}S{j}'
            if 'function' in s['kind']: symbols[s['name'].split('.')[-1].split('::')[-1]].append((i,j))
    for i,f in enumerate(files):
        parent=posixpath.dirname(f['path'])
        for imp in f['imports']:
            candidates=set()
            if imp.startswith('.'):
                if f['language']=='Python':
                    level=len(imp)-len(imp.lstrip('.')); dirs=parent.split('/') if parent else []; base='/'.join(dirs[:max(0,len(dirs)-level+1)]); module=imp[level:].replace('.','/'); target=posixpath.normpath(posixpath.join(base,module))
                else: target=posixpath.normpath(posixpath.join(parent,imp))
                for p in [target,target+'.py',target+'/__init__.py',target+'.js',target+'.ts',target+'.jsx',target+'.tsx',target+'/index.js',target+'/index.ts']:
                    if p in paths: candidates.add(paths[p])
            else: candidates.update(aliases.get(imp,set()))
            if len(candidates)==1:
                j=next(iter(candidates))
                if i!=j: module_edges.add((i,j))
        for j,s in enumerate(f['symbols']):
            for c in s['calls']:
                nm=re.split(r'\.|::|->',c)[-1]; family={'JavaScript','TypeScript','Vue','Svelte'} if f['language'] in {'JavaScript','TypeScript','Vue','Svelte'} else {f['language']}
                matches=[m for m in symbols.get(nm,[]) if files[m[0]]['language'] in family]; local=[m for m in matches if m[0]==i]; imported=[m for m in matches if (i,m[0]) in module_edges]
                chosen=local if len(local)==1 else imported if len(imported)==1 else matches
                if len(chosen)==1 and chosen[0]!=(i,j): call_edges.add((s['id'],files[chosen[0][0]]['symbols'][chosen[0][1]]['id']))
                else: unresolved+=1
    return sorted(module_edges),sorted(call_edges),unresolved

def explain(s):
    name=s['name']; typ=s['kind']; params=', '.join(s['parameters']) or 'none extracted'; calls=', '.join(s['calls']) or 'none extracted'
    return f'{name} is a {typ} declaration. Extracted parameters: {params}. Detected call expressions: {calls}. Detected branch points: {s["branch_points"]}. '+ ('Return expression forms: '+', '.join(s.get('return_forms',[]))+'. ' if s.get('return_forms') else '')+('The body contains a docstring. ' if s.get('doc_present') else '')+'Confirm its business purpose, side effects and runtime behavior from the implementation and tests.'

def make_tests(files):
    out=[]
    def add(level,ref,scenario,expected,priority='P2'):
        out.append(dict(id=f'TC-{len(out)+1:04}',level=level,source=ref,scenario=scenario,expected=expected,priority=priority,status='Proposed; not executed'))
    for f in files:
        if f['test']: continue
        for s in f['symbols']:
            if 'function' not in s['kind']: continue
            ref=f'{f["path"]}:{s["line"]}'; n=s['name']; params=', '.join(s['parameters'])
            add('Unit',ref,f'{n}: representative valid input'+(f' ({params})' if params else ''),'Result and side effects match the confirmed contract.')
            if params: add('Unit',ref,f'{n}: missing, invalid and boundary inputs','Defined error or fallback; no unexpected state changes.')
            if s['branch_points']: add('Unit / branch',ref,f'{n}: exercise {s["branch_points"]} detected branch points and error paths','Every reachable branch follows its expected contract.')
            if s['calls']: add('Integration',ref,f'{n}: isolate or exercise collaborators '+', '.join(s['calls']),'Collaborator success, failure and timeout behavior matches requirements.')
        for r in f['routes']:
            ref=f'{f["path"]}:{r["line"]}'; label=r['method']+' '+r['path']
            add('API / functional',ref,label+': valid and malformed requests','Documented status, schema and validation behavior.','P1')
            add('API / security',ref,label+': verify access controls and unauthorized inputs','Access follows confirmed authorization requirements; no sensitive data leakage.','P1')
        for t in f['schema']: add('Database',f'{f["path"]}:{t["line"]}',t['table']+': validate migration, key and reference constraints','Schema and integrity match intended design.','P1')
        if f['role'] in {'CI/CD configuration','Infrastructure as code','Container / deployment configuration'}: add('DevOps',f['path'],'Review configuration in a disposable environment; validate dry-run, permissions and rollback','Expected build / deployment without unintended changes.','P1')
    add('Regression','Project-wide','Run existing test suite after an isolated build','No unexpected regressions; record actual results.','P1')
    add('Non-functional','Project-wide','Agree on performance, accessibility, reliability and security requirements; test applicable targets','Measured results satisfy agreed acceptance criteria.','P2')
    return out

def build_report(root,out,max_files=3000,max_bytes=512000,enable_ts=True,ignore=(),include_unknown=False):
    files,skips,findings,deps,total=scan(root,out,max_files,max_bytes,enable_ts,ignore,include_unknown)
    edges,calls,unresolved=relationships(files)
    for f in files:
        for s in f['symbols']: s['explanation']=explain(s)
    signals=[('README recognized',15,any(Path(f['path']).name.lower().startswith('readme') for f in files)),('Test-like files recognized',20,any(f['test'] for f in files)),('Dependency/build manifest recognized',15,any(f['manifest'] for f in files)),('CI/CD configuration recognized',15,any(f['role']=='CI/CD configuration' for f in files)),('Candidate entry point recognized',10,any(f['role']=='Candidate entry point' or any(s['name']=='main' for s in f['symbols']) for f in files)),('No known AST/parser failures in scanned files',10,not any(f['parse_status'] in {'failed','partial syntax tree'} for f in files) if any(f['parse_status']=='parsed' for f in files) else None),('Deployment/IaC configuration recognized',15,any(f['role'] in {'Infrastructure as code','Container / deployment configuration'} for f in files))]
    available=sum(w for _,w,v in signals if v is not None); earned=sum(w for _,w,v in signals if v is True)
    score=dict(earned=earned,available=available,percent=round(100*earned/available) if available and files else None,signals=[dict(signal=n,weight=w,status='present' if v is True else 'not detected' if v is False else 'unknown') for n,w,v in signals],meaning='Artifact/readiness evidence index only, not quality, future success, security, coverage or production readiness.')
    future=[]
    for n,_,v in signals:
        if v is False: future.append({'evidence':n,'recommendation':'Confirm applicability and add or document the missing evidence if needed.'})
    for x in findings:
        if x['category'] in {'Potential secret','Security review','Complexity review','Parse failure','Maintainability review'}: future.append(dict(evidence=f'{x["file"]}:{x["line"]}',recommendation=x['detail']))
    if unresolved: future.append(dict(evidence=f'{unresolved} unmatched/ambiguous/self call expressions',recommendation='Use language-native semantic tools or runtime traces to confirm call targets.'))
    future.append(dict(evidence='Static analysis only',recommendation='Establish runtime contracts, test coverage, dependency vulnerability scanning, performance baselines and project-specific product requirements before predicting readiness.'))
    return dict(project=root.name,files=files,scanned_candidates=total,skips=skips,languages=dict(collections.Counter(f['language'] for f in files)),coverage=dict(collections.Counter(f['analysis'] for f in files)),findings=findings,dependencies=deps,module_edges=edges,call_edges=calls,unresolved_calls=unresolved,tests=make_tests(files),readiness=score,future=future,limits=dict(max_files=max_files,max_bytes=max_bytes,ignore=list(ignore),optional_parser=enable_ts,include_unknown=include_unknown),ai_status='Not requested',ai_files=[],ai_overview='')
