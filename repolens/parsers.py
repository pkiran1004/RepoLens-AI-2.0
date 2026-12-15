"""Language-aware source extraction. No source is imported or executed."""
import ast
import bisect
import re
from functools import lru_cache

LANG = {'.py':'Python','.pyw':'Python','.js':'JavaScript','.mjs':'JavaScript','.cjs':'JavaScript','.jsx':'JavaScript','.ts':'TypeScript','.tsx':'TypeScript','.java':'Java','.go':'Go','.cs':'C#','.c':'C','.h':'C/C++','.cc':'C++','.cpp':'C++','.cxx':'C++','.hpp':'C++','.rs':'Rust','.rb':'Ruby','.php':'PHP','.kt':'Kotlin','.kts':'Kotlin','.swift':'Swift','.scala':'Scala','.sh':'Shell','.bash':'Shell','.zsh':'Shell','.ps1':'PowerShell','.sql':'SQL','.tf':'Terraform','.hcl':'HCL','.yaml':'YAML','.yml':'YAML','.json':'JSON','.toml':'TOML','.xml':'XML','.md':'Markdown','.rst':'Text','.html':'HTML','.css':'CSS','.scss':'CSS','.txt':'Text','.ini':'INI','.cfg':'Configuration','.properties':'Configuration','.vue':'Vue','.svelte':'Svelte','.dart':'Dart','.lua':'Lua','.r':'R','.groovy':'Groovy','.gradle':'Groovy','.proto':'Protocol Buffers','.graphql':'GraphQL','.gql':'GraphQL','.bat':'Batch','.cmd':'Batch','.ipynb':'Notebook','.lock':'Lockfile'}
SPECIAL = {'dockerfile':'Docker','containerfile':'Docker','makefile':'Make','jenkinsfile':'Jenkins','gemfile':'Ruby','procfile':'Configuration','go.mod':'Go manifest','go.sum':'Lockfile','cargo.lock':'Lockfile','package-lock.json':'Lockfile','yarn.lock':'Lockfile','pnpm-lock.yaml':'Lockfile','cmakelists.txt':'CMake','requirements.txt':'Text','pipfile':'TOML'}
GRAMMARS = {'JavaScript':('javascript','language'),'TypeScript':('typescript','language_typescript'),'Java':('java','language'),'Go':('go','language'),'C#':('c_sharp','language'),'C':('c','language'),'C/C++':('cpp','language'),'C++':('cpp','language'),'Rust':('rust','language'),'Ruby':('ruby','language'),'PHP':('php','language_php'),'Kotlin':('kotlin','language'),'Swift':('swift','language'),'Scala':('scala','language'),'Shell':('bash','language'),'Lua':('lua','language'),'Dart':('dart','language')}
# Rules apply to masked text; raw source is never included in the symbol inventory.
ID=r'[A-Za-z_$][\w$]*'
CALL=re.compile(r'(?<![\w$])('+ID+r'(?:\s*(?:\.|::|->)\s*'+ID+r')*)\s*\(')
CONTROL={'if','for','while','switch','catch','return','sizeof','typeof','new','match','with','assert','elif','except','function','def','fun','fn','select','when','super','class','foreach','using','synchronized','lock','case','throw','delete','print'}
BRANCH=re.compile(r'\b(?:if|else if|elif|for|while|case|catch|except|match|switch|when|unless)\b|&&|\|\|')
CLASS_PAT=r'\b(?:class|interface|struct|enum|trait|record|object|protocol|extension)\s+(?P<name>'+ID+r')'
C_FUNC=r'(?m)(?:^|(?<=[;{}]))[ \t]*(?:(?:public|private|protected|static|final|virtual|override|async|extern|inline|export|abstract|internal|sealed|unsafe|constexpr|suspend|native|synchronized|unsigned|const|volatile|friend|explicit)\s+)*(?:(?:[\w$:<>,.?\[\]*&]+)[ \t]+)+(?P<name>'+ID+r'(?:::'+ID+r')*)\s*\((?P<params>[^(){};\n]*)\)\s*(?:const\b\s*|noexcept\b\s*|throws\s+[\w., ]+\s*)*(?:\{|=>)'
RULES={
 'JavaScript': [r'\b(?:async\s+)?function\s*\*?\s*(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)',r'\b(?:const|let|var)\s+(?P<name>'+ID+r')\s*=\s*(?:async\s*)?\((?P<params>[^()]*?)\)\s*=>',r'\b(?:const|let|var)\s+(?P<name>'+ID+r')\s*=\s*(?:async\s+)?(?P<params>'+ID+r')\s*=>',r'(?m)(?:^|(?<=[;{}]))\s*(?:async\s+|static\s+)*(?P<name>'+ID+r')\s*\((?P<params>[^(){};]*?)\)\s*\{'],
 'TypeScript': [r'\b(?:async\s+)?function\s*\*?\s*(?P<name>'+ID+r')(?:<[^>\n]+>)?\s*\((?P<params>[^()]*?)\)',r'\b(?:const|let|var)\s+(?P<name>'+ID+r')\s*(?::[^=\n]+)?=\s*(?:async\s*)?\((?P<params>[^()]*?)\)\s*(?::[^=\n]+)?=>',r'\b(?:const|let|var)\s+(?P<name>'+ID+r')\s*=\s*(?:async\s+)?(?P<params>'+ID+r')\s*=>',r'(?m)(?:^|(?<=[;{}]))\s*(?:(?:async|static|public|private|protected|readonly|override)\s+)*(?P<name>'+ID+r')\s*\((?P<params>[^(){};]*?)\)\s*(?::[^{};\n]+)?\s*\{'],
 'Go':[r'\bfunc\s*(?:\([^()]*\)\s*)?(?P<name>'+ID+r')\s*(?:\[[^\]]+\])?\s*\((?P<params>[^()]*?)\)'],
 'Rust':[r'\bfn\s+(?P<name>'+ID+r')(?:<[^>]+>)?\s*\((?P<params>[^()]*?)\)'],
 'Kotlin':[r'\bfun\s+(?:<[^>]+>\s*)?(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Swift':[r'\bfunc\s+(?P<name>'+ID+r')(?:<[^>]+>)?\s*\((?P<params>[^()]*?)\)'],
 'Scala':[r'\bdef\s+(?P<name>'+ID+r')(?:\[[^\]]+\])?\s*\((?P<params>[^()]*?)\)'],
 'Ruby':[r'(?m)^\s*def\s+(?P<name>(?:self\.)?'+ID+r'[!?=]?)(?:\s*\((?P<params>[^()]*?)\))?'],
 'PHP':[r'\bfunction\s*&?\s*(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Shell':[r'(?m)^\s*(?:function\s+)?(?P<name>'+ID+r')\s*\(\s*\)\s*\{',r'(?m)^\s*function\s+(?P<name>'+ID+r')\s*\{'],
 'PowerShell':[r'(?im)\bfunction\s+(?P<name>[\w:-]+)\s*(?:\((?P<params>[^()]*)\))?'],
 'Lua':[r'\bfunction\s+(?P<name>[\w.:]+)\s*\((?P<params>[^()]*?)\)'],
 'R':[r'(?m)\b(?P<name>'+ID+r')\s*(?:<-|=)\s*function\s*\((?P<params>[^()]*?)\)'],
 'Java':[C_FUNC], 'C#':[C_FUNC], 'C':[C_FUNC], 'C++':[C_FUNC], 'C/C++':[C_FUNC], 'Dart':[C_FUNC], 'Groovy':[C_FUNC],
}
RULES['Vue']=RULES['JavaScript']; RULES['Svelte']=RULES['JavaScript']
# Additional adapter coverage; unsupported syntax stays explicitly heuristic.
LANG.update({'.fs':'F#','.fsx':'F#','.vb':'Visual Basic','.ex':'Elixir','.exs':'Elixir','.erl':'Erlang','.hrl':'Erlang','.hs':'Haskell','.lhs':'Haskell','.clj':'Clojure','.cljs':'Clojure','.ml':'OCaml','.mli':'OCaml','.nim':'Nim','.zig':'Zig','.jl':'Julia','.m':'MATLAB / Objective-C','.mm':'Objective-C++','.pl':'Perl','.pm':'Perl','.tcl':'Tcl','.sol':'Solidity','.gd':'GDScript','.v':'Verilog','.sv':'Verilog','.vhd':'VHDL','.vhdl':'VHDL','.asm':'Assembly','.s':'Assembly','.f90':'Fortran','.f':'Fortran','.cob':'COBOL','.cpy':'COBOL','.adoc':'AsciiDoc','.pug':'Template','.j2':'Template','.jinja':'Template','.jinja2':'Template','.hbs':'Template','.ejs':'Template','.liquid':'Template','.less':'CSS','.sass':'CSS','.sln':'.NET solution','.fsproj':'XML','.vbproj':'XML','.plist':'XML','.gradle.kts':'Kotlin','.bicep':'Bicep','.nix':'Nix','.cue':'CUE','.rego':'Rego','.tfvars':'Terraform','.psm1':'PowerShell','.service':'Systemd','.conf':'Configuration','.csv':'CSV','.tsv':'TSV','.parquet':'Data file','.rmd':'R Markdown','.qmd':'Quarto','.puml':'PlantUML','.mmd':'Mermaid','.shader':'Shader','.glsl':'Shader','.hlsl':'Shader','.svelte':'Svelte','.sbt':'Scala','.tex':'LaTeX','.cmake':'CMake','.mjs':'JavaScript','.feature':'Gherkin','.robot':'Robot Framework','.cshtml':'Razor','.razor':'Razor','.abap':'ABAP','.apex':'Apex','.cls':'Apex','.prisma':'Prisma','.http':'HTTP requests','.rest':'HTTP requests','.thrift':'Thrift','.avsc':'Avro'})
SPECIAL.update({'openapi.yaml':'OpenAPI','openapi.yml':'OpenAPI','openapi.json':'OpenAPI','swagger.yaml':'OpenAPI','swagger.yml':'OpenAPI','swagger.json':'OpenAPI','ansible.cfg':'Ansible','playbook.yml':'Ansible','playbook.yaml':'Ansible','kustomization.yaml':'Kubernetes','chart.yaml':'Kubernetes','project.godot':'Configuration','platformio.ini':'INI','justfile':'Make','rakefile':'Ruby','vagrantfile':'Ruby','build':'Bazel','build.bazel':'Bazel','workspace':'Bazel','workspace.bazel':'Bazel','module.bazel':'Bazel','meson.build':'Meson','authors':'Text','license':'Text','changelog':'Text','readme':'Text','notice':'Text','version':'Text','pipfile.lock':'Lockfile'})
RULES.update({
 'Elixir':[r'(?m)^\s*defp?\s+(?P<name>'+ID+r')(?:\s*\((?P<params>[^()]*?)\))?'],
 'Erlang':[r'(?m)^\s*(?P<name>[a-z][\w]*)\s*\((?P<params>[^()]*?)\)\s*->'],
 'Haskell':[r'(?m)^(?P<name>[a-z][\w]*)\s*(?P<params>[^=:\n]*?)\s*=(?!=)'],
 'F#':[r'(?m)^\s*let\s+(?:rec\s+)?(?P<name>'+ID+r')\s+(?P<params>[^=\n]+)='],
 'OCaml':[r'(?m)^\s*let\s+(?:rec\s+)?(?P<name>'+ID+r')\s+(?P<params>[^=\n]+)='],
 'Visual Basic':[r'(?im)\b(?:Sub|Function)\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Nim':[r'(?m)^\s*(?:proc|func|method|iterator)\s+(?P<name>'+ID+r')\*?\s*\((?P<params>[^()]*?)\)'],
 'Zig':[r'\bfn\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Julia':[r'(?m)^\s*function\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Perl':[r'\bsub\s+(?P<name>'+ID+r')\s*(?:\((?P<params>[^()]*?)\))?'],
 'Tcl':[r'(?m)^\s*proc\s+(?P<name>'+ID+r')\s*\{(?P<params>[^{}]*?)\}'],
 'Solidity':[r'\bfunction\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'GDScript':[r'(?m)^\s*func\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Fortran':[r'(?im)\b(?:function|subroutine)\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'VHDL':[r'(?i)\b(?:function|procedure)\s+(?P<name>'+ID+r')\s*\((?P<params>[^()]*?)\)'],
 'Verilog':[r'(?m)\b(?:function|task)\s+(?:automatic\s+)?(?P<name>'+ID+r')\s*(?:\((?P<params>[^()]*?)\))?'],
 'Apex':[C_FUNC], 'Shader':[C_FUNC],
 'Clojure':[r'\(defn-?\s+(?P<name>[\w!?*-]+)\s*\[(?P<params>[^\]]*)\]'],
})
# Keep offsets/newlines, mask strings and comments so basic extraction does not match them.
def mask(text,lang):
    # Single-line comments are language dependent; #include and PHP tags are not comments here.
    comments = [r'/\*[\s\S]*?\*/',r'//[^\n]*'] if lang not in {'Ruby','Shell','PowerShell','R','Lua','SQL'} else []
    if lang in {'Ruby','Shell','PowerShell','R','PHP','Elixir','Nim','Julia','Perl','Tcl','GDScript'}: comments.append(r'#[^\n]*')
    if lang in {'Lua','SQL','Haskell','VHDL'}: comments.append(r'--[^\n]*')
    strings=[r'"(?:\\.|[^"\\])*"',r"'(?:\\.|[^'\\])*'",r'`(?:\\.|[^`\\])*`']
    return re.sub('|'.join(strings+comments),lambda m: ''.join('\n' if c=='\n' else ' ' for c in m.group()),text)

def symbol(name,kind,line,end,parameters=None,calls=None,branches=0,**extra):
    return dict(name=name,kind=kind,line=line,end=end,parameters=parameters or [],calls=sorted(set(calls or [])),branch_points=branches,**extra)

def dotted(n):
    if isinstance(n,ast.Name): return n.id
    if isinstance(n,ast.Attribute): return dotted(n.value)+'.'+n.attr
    return '?'

def within(n):
    for child in ast.iter_child_nodes(n):
        if isinstance(child,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.Lambda)): continue
        yield child
        yield from within(child)

class PythonVisitor(ast.NodeVisitor):
    def __init__(self): self.scope=[]; self.symbols=[]; self.imports=[]; self.routes=[]; self.env=[]
    def visit_Import(self,n): self.imports += [x.name for x in n.names]
    def visit_ImportFrom(self,n):
        base='.'*n.level+(n.module or '')
        self.imports += [base] if base else []
        self.imports += [base+('' if base.endswith('.') else '.')+x.name for x in n.names if x.name!='*'] if base else []
    def visit_ClassDef(self,n):
        name='.'.join(self.scope+[n.name]); self.symbols.append(symbol(name,'class',n.lineno,n.end_lineno,bases=[dotted(b) for b in n.bases],doc_present=bool(ast.get_docstring(n)),confidence='syntax'))
        self.scope.append(n.name); self.generic_visit(n); self.scope.pop()
    def visit_FunctionDef(self,n):
        name='.'.join(self.scope+[n.name]); nodes=[x for stmt in n.body if not isinstance(stmt,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) for x in [stmt,*within(stmt)]]; args=n.args
        params=[a.arg for a in args.posonlyargs+args.args+args.kwonlyargs]+(['*'+args.vararg.arg] if args.vararg else [])+(['**'+args.kwarg.arg] if args.kwarg else [])
        returns=[x for x in nodes if isinstance(x,ast.Return)]
        types=sorted({type(x.value).__name__ if x.value else 'None' for x in returns})
        self.symbols.append(symbol(name,'async function' if isinstance(n,ast.AsyncFunctionDef) else 'function',n.lineno,n.end_lineno,params,[dotted(x.func) for x in nodes if isinstance(x,ast.Call) and dotted(x.func)!='?'],sum(isinstance(x,(ast.If,ast.For,ast.AsyncFor,ast.While,ast.IfExp,ast.ExceptHandler,ast.Match,ast.BoolOp)) for x in nodes),return_annotation=dotted(n.returns) if n.returns and isinstance(n.returns,(ast.Name,ast.Attribute)) else ('declared' if n.returns else 'not declared'),return_forms=types,steps=[{'line':getattr(x,'lineno',n.lineno),'operation':type(x).__name__} for x in n.body],raises=sorted({dotted(x.exc.func if isinstance(x.exc,ast.Call) else x.exc) for x in nodes if isinstance(x,ast.Raise) and x.exc}),doc_present=bool(ast.get_docstring(n)),confidence='syntax'))
        for d in n.decorator_list:
            if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr in {'get','post','put','delete','patch','route','websocket'} and d.args and isinstance(d.args[0],ast.Constant) and isinstance(d.args[0].value,str) and d.args[0].value.startswith('/'):
                self.routes.append(dict(method=d.func.attr.upper(),path=clean_route(d.args[0].value),handler=name,line=d.lineno))
        self.scope.append(n.name); self.generic_visit(n); self.scope.pop()
    visit_AsyncFunctionDef=visit_FunctionDef

def clean_route(s):
    return re.sub(r'[^\w/{}:<>.*\-]','_',s[:160]).split('?')[0]

def imports_for(text,lang):
    rules={
      'JavaScript':[r'\b(?:from\s*|require\s*\(\s*|import\s*\(\s*|import\s*)[\'\"]([@\w./-]+)[\'\"]'],
      'Java':[r'(?m)^\s*import\s+(?:static\s+)?([\w.*]+)'], 'Kotlin':[r'(?m)^\s*import\s+([\w.*]+)'], 'Scala':[r'(?m)^\s*import\s+([\w.*]+)'],
      'C#':[r'(?m)^\s*(?:global\s+)?using\s+(?:static\s+)?([\w.]+)\s*;'],
      'C':[r'(?m)^\s*#\s*include\s*[<\"]([\w./-]+)[>\"]'],
      'Rust':[r'(?m)^\s*(?:pub\s+)?(?:use|mod)\s+([\w:]+)'],
      'Ruby':[r'\b(?:require|require_relative)\s*[\( ]*[\'\"]([\w./-]+)[\'\"]'],
      'PHP':[r'(?m)^\s*use\s+([\w\\]+)',r'\b(?:require|include)(?:_once)?\s*[\( ]*[\'\"]([\w./-]+)[\'\"]'],
      'Shell':[r'(?m)^\s*(?:source|\.)\s+[\'\"]?([\w./-]+)'],
      'PowerShell':[r'(?im)^\s*Import-Module\s+[\'\"]?([\w./-]+)'],
      'Swift':[r'(?m)^\s*import\s+([\w.]+)'],'Lua':[r'\brequire\s*\(?\s*[\'\"]([\w./-]+)[\'\"]'],'Dart':[r'\bimport\s+[\'\"]([\w:./-]+)[\'\"]'], 'R':[r'\b(?:library|require)\s*\(\s*[\'\"]?([\w.]+)'],
    }
    if lang=='Go':
        blocks=re.findall(r'(?ms)^\s*import\s*(\([^)]*\)|(?:[\w.]+\s+)?"[^"\n]+")',text)
        return sorted(set(x for b in blocks for x in re.findall(r'"([\w./-]+)"',b)))
    if lang in {'TypeScript','Vue','Svelte'}: lang='JavaScript'
    if lang in {'C++','C/C++'}: lang='C'
    return sorted({x for pattern in rules.get(lang,[]) for x in re.findall(pattern,text)})

def routes_for(text,lang):
    patterns=[r'\b[\w.]+\.(?P<method>get|post|put|patch|delete|all|use)\s*\(\s*[\'\"](?P<route>/[^\'\"\n]*)[\'\"]',r'@(?P<method>Get|Post|Put|Patch|Delete|Request)Mapping\s*\(\s*(?:value\s*=\s*)?"(?P<route>/[^"\n]*)"',r'\[Http(?P<method>Get|Post|Put|Patch|Delete)\s*\(\s*"(?P<route>[^"\n]*)"',r'\b(?P<method>HandleFunc|Handle)\s*\(\s*"(?P<route>/[^"\n]*)"']
    if lang not in {'JavaScript','TypeScript','Java','Kotlin','C#','Go','PHP','Ruby','Vue','Svelte'}: return []
    return [dict(method=m['method'].upper(),path=clean_route(m['route']),handler='not resolved',line=text.count('\n',0,m.start())+1) for p in patterns for m in re.finditer(p,text)]

@lru_cache(maxsize=32)
def ts_parser(lang,suffix):
    if lang not in GRAMMARS: return None
    import importlib
    from tree_sitter import Language, Parser
    module, fn=GRAMMARS[lang]
    if suffix=='.tsx': fn='language_tsx'
    grammar=importlib.import_module('tree_sitter_'+module)
    return Parser(Language(getattr(grammar,fn)()))

TS_FUNCTIONS={'function_declaration','function_definition','method_declaration','method_definition','constructor_declaration','function_item','function_statement','local_function_statement','function_definition_statement','method','singleton_method','function_declaration_statement'}
TS_CLASSES={'class_declaration','class_definition','interface_declaration','struct_declaration','struct_item','enum_declaration','enum_item','trait_item','record_declaration','object_declaration','protocol_declaration','type_declaration','class','module'}
TS_CALLS={'call_expression','method_invocation','invocation_expression','function_call_expression','function_call','call','macro_invocation'}

def node_text(n,raw): return raw[n.start_byte:n.end_byte].decode('utf-8','replace') if n else ''
def safe_ident(s): return s if re.fullmatch(r'[\w$:.<>~-]{1,160}',s) else ''
def ts_extract(text,lang,suffix):
    parser=ts_parser(lang,suffix)
    if parser is None: return None
    raw=text.encode('utf-8'); root=parser.parse(raw).root_node; result=[]; stack=[(root,())]
    while stack:
        n,scope=stack.pop(); nxt=scope; kind=None; name=n.child_by_field_name('name')
        if n.type in TS_FUNCTIONS: kind='function'
        elif n.type in TS_CLASSES: kind='class/type'
        elif n.type=='variable_declarator':
            value=n.child_by_field_name('value')
            if value and value.type in {'arrow_function','function_expression','function'}: kind='function'
        if kind and name is None and n.type=='function_definition':
            d=n.child_by_field_name('declarator')
            while d is not None:
                if d.type in {'identifier','field_identifier','qualified_identifier'}: name=d; break
                d=d.child_by_field_name('declarator')
        nm=safe_ident(node_text(name,raw))
        if kind and nm:
            nxt=scope+(nm,); params=[]; calls=[]; branches=0; p=n.child_by_field_name('parameters'); body=n.child_by_field_name('body')
            if n.type=='variable_declarator':
                p=value.child_by_field_name('parameters') or value.child_by_field_name('parameter'); body=value.child_by_field_name('body')
            if p:
                for child in p.named_children or [p]:
                    pn=child.child_by_field_name('name') or child.child_by_field_name('pattern') or child.child_by_field_name('declarator')
                    ident=safe_ident(node_text(pn or child,raw)); params.append(ident or 'structured parameter')
            todo=[body] if body else []
            while todo:
                q=todo.pop()
                if q.type in TS_FUNCTIONS|TS_CLASSES: continue
                if q.type in TS_CALLS:
                    target=q.child_by_field_name('function') or q.child_by_field_name('name') or q.child_by_field_name('method')
                    x=safe_ident(node_text(target,raw)); calls.extend([x] if x else [])
                if q.type.startswith(('if_','for_','while_','catch_','switch_','match_')): branches+=1
                todo.extend(q.named_children)
            result.append(symbol('.'.join(nxt),kind,n.start_point[0]+1,n.end_point[0]+1,params,calls,branches,confidence='syntax tree',return_annotation='not resolved'))
        stack.extend((child,nxt) for child in reversed(n.named_children))
    return result,root.has_error

def heuristic(text,lang):
    mtext=mask(text,lang); starts=[0]+[m.end() for m in re.finditer('\n',text)]
    line=lambda p:bisect.bisect_right(starts,p)
    # Pair braces once, avoiding quadratic scans across nested functions.
    pairs={}; st=[]
    for m in re.finditer(r'[{}]',mtext):
        if m.group()=='{': st.append(m.start())
        elif st: pairs[st.pop()]=m.start()+1
    results=[]; found=set()
    patterns=[('function',p) for p in RULES.get(lang,[])]
    if lang in RULES and lang not in {'Shell','PowerShell','R','Lua','C'}: patterns.append(('class/type',CLASS_PAT))
    if lang=='Go': patterns.append(('class/type',r'\btype\s+(?P<name>'+ID+r')\s+(?:struct|interface)\b'))
    for kind,pattern in patterns:
        for m in re.finditer(pattern,mtext):
            nm=m['name']; key=(m.start('name'),nm)
            if nm in CONTROL or key in found: continue
            found.add(key); end=m.end(); b=mtext.find('{',m.end()-1,min(len(mtext),m.end()+320))
            # Only use a brace if no statement delimiter precedes it; Ruby/Lua are line-only candidates.
            if lang not in {'Ruby','Lua','R','Elixir','Erlang','Haskell','F#','OCaml','Visual Basic','Nim','Julia','GDScript','Fortran','VHDL','Verilog','Clojure'} and b>=0 and b in pairs and not re.search(r'[;}]',mtext[m.end():b]): end=pairs[b]
            elif end==m.end():
                nl=mtext.find('\n',m.end()); end=len(mtext) if nl<0 else nl
            body=mtext[m.end():end]; params=[]
            if 'params' in m.groupdict() and m['params']:
                for p in m['params'].split(','):
                    p=p.split('=')[0].strip(); p=re.sub(r'[^\w$* &.:<>?\[\]-]','',p).strip()
                    if p: params.append(p[:100])
            calls=[re.sub(r'\s+','',x.group(1)) for x in CALL.finditer(body) if x.group(1) not in CONTROL and x.group(1)!=nm]
            results.append(symbol(nm,kind,line(m.start('name')),line(max(m.start('name'),end-1)),params,calls if kind=='function' else [],len(BRANCH.findall(body)) if kind=='function' else 0,confidence='heuristic',return_annotation='not resolved',return_count=len(re.findall(r'\breturn\b',body)),steps=[{'line':line(m.end()+x.start()),'operation':x.group(0)} for x in re.finditer(r'\b(?:if|for|while|return|raise|throw|catch|switch|match|await)\b',body)] if kind=='function' else []))
    return sorted(results,key=lambda s:(s['line'],s['name']))

def analyze(text,lang,suffix,enable_ts=True):
    result=dict(symbols=[],imports=[],routes=[],parse_status='not applicable',analysis='inventory',notes=[])
    if lang=='Python':
        try:
            tree=ast.parse(text); p=PythonVisitor(); p.visit(tree)
            result.update(symbols=p.symbols,imports=sorted(set(p.imports)),routes=p.routes,parse_status='parsed',analysis='Python AST')
        except (SyntaxError,ValueError,RecursionError) as e:
            result.update(parse_status='failed',analysis='Python AST failed',notes=[f'Python parser error near line {getattr(e,"lineno",None)}.'])
        return result
    if lang not in RULES: return result
    result.update(imports=imports_for(text,lang),routes=routes_for(text,lang))
    if enable_ts and lang in GRAMMARS:
        try:
            parsed=ts_extract(text,lang,suffix)
            if parsed:
                syms,error=parsed
                # Some grammar node types are not mapped. Preserve baseline candidates missing by name/line.
                seen={(s['name'].split('.')[-1],s['line']) for s in syms}
                syms.extend(s for s in heuristic(text,lang) if (s['name'].split('.')[-1],s['line']) not in seen)
                result.update(symbols=sorted(syms,key=lambda s:s['line']),parse_status='partial syntax tree' if error else 'parsed',analysis='Tree-sitter + heuristics'); return result
        except (ImportError,AttributeError,TypeError,ValueError,OSError,RuntimeError) as e:
            result['notes'].append('Optional syntax parser unavailable or incompatible: '+type(e).__name__)
    result.update(symbols=heuristic(text,lang),parse_status='heuristic only',analysis='language heuristics')
    return result
