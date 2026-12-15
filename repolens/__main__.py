import argparse
import sys
from pathlib import Path
from datetime import datetime
from . import __version__
from .engine import build_report
from .diagrams import generate
from .report import render
from .ai import enrich, ask
from .advanced import enrich_advanced, write_exports, read_artifact, parse_evidence, search
import json
import xml.etree.ElementTree as ET

def main(argv=None):
    p=argparse.ArgumentParser(description='RepoLens AI: read-only local project analyzer.')
    p.add_argument('project',type=Path); p.add_argument('--output','-o',type=Path,help='New or empty output directory (default: timestamped directory in current folder)'); p.add_argument('--max-files',type=int,default=3000); p.add_argument('--max-bytes',type=int,default=512000); p.add_argument('--ignore',action='append',default=[],help='Repeatable glob for relative paths or names'); p.add_argument('--no-tree-sitter',action='store_true'); p.add_argument('--ollama-model',help='Installed local Ollama model tag; metadata sent to loopback'); p.add_argument('--ai-source',action='store_true',help='Explicitly allow source excerpts in local model prompts; secret filtering is not exhaustive'); p.add_argument('--ai-max-requests',type=int,default=100); p.add_argument('--ai-timeout',type=int,default=180); p.add_argument('--version',action='version',version=__version__)
    p.add_argument('--ai-deep',action='store_true',help='Request one AI explanation per symbol plus inventory-only files, subject to budget.')
    p.add_argument('--include-unknown-text',action='store_true',help='Inventory bounded UTF-8 files with unrecognized names/extensions (review confidentiality).')
    p.add_argument('--compare',type=Path,help='Previous snapshot.json to compare against')
    p.add_argument('--impact',action='append',default=[],help='Relative file path, symbol name or report symbol ID; repeatable')
    p.add_argument('--junit',action='append',type=Path,default=[],help='Existing JUnit XML test results; never execute tests')
    p.add_argument('--cobertura',action='append',type=Path,default=[],help='Existing Cobertura XML coverage results')
    p.add_argument('--lcov',action='append',type=Path,default=[],help='Existing LCOV coverage results')
    p.add_argument('--question',action='append',default=[],help='Search for source-linked evidence; with local AI, get an advisory answer')
    a=p.parse_args(argv); root=a.project.resolve(); out=(a.output or Path('repolens-report-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))).resolve()
    if not root.is_dir(): p.error('Project directory does not exist.')
    if out==root or out in root.parents: p.error('Output must not overwrite the project or an ancestor.')
    if out.exists() and (not out.is_dir() or any(out.iterdir())): p.error('Output must be new or empty.')
    if min(a.max_files,a.max_bytes,a.ai_max_requests,a.ai_timeout)<=0: p.error('Limits must be positive.')
    if (a.ai_source or a.ai_deep) and not a.ollama_model: p.error('--ai-source and --ai-deep require --ollama-model.')
    if a.ollama_model and 'cloud' in a.ollama_model.lower(): p.error('Choose an installed local model; cloud-tagged models are not accepted.')
    try:
        prior=json.loads(read_artifact(a.compare)) if a.compare else None
        evidence=[parse_evidence(path,kind) for kind in ('junit','cobertura','lcov') for path in getattr(a,kind)]
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,ET.ParseError) as e: p.error('Invalid imported artifact: '+type(e).__name__)
    out.mkdir(parents=True,exist_ok=True)
    print('Scanning repository (read-only)...',flush=True)
    report=build_report(root,out,a.max_files,a.max_bytes,not a.no_tree_sitter,a.ignore,a.include_unknown_text)
    try: enrich_advanced(report,prior,a.impact,evidence)
    except (ValueError,TypeError,AttributeError) as e: p.error('Invalid snapshot: '+type(e).__name__)
    report['diagrams']=generate(report,out)
    report['questions']=[]
    for q in a.question:
        report['questions'].append({'question':q,'hits':search(report,q),'answer':''})
    if a.ollama_model:
        print('Requesting optional local AI explanations; static analysis is complete.',flush=True); enrich(report,root,a.ollama_model,a.ai_max_requests,a.ai_timeout,a.ai_source,a.ai_deep)
    # Explicit questions use the same local model, with separately bounded one-request-per-question budget.
    if a.ollama_model:
        for q in report['questions'][:10]:
            if not q['hits']: continue
            try: q['answer']=ask(a.ollama_model,q,'Answer the question from evidence only; identify unknowns and cite paths/lines.',a.ai_timeout)
            except Exception as e: q['answer']='Local AI answer failed: '+type(e).__name__; break
    write_exports(report,out)
    render(report,out)
    print(f'Analyzed {len(report["files"])} files; {sum(len(f["symbols"]) for f in report["files"])} symbol candidates; {len(report["tests"])} proposed tests.')
    print('Report:',out/'report.html'); print('AI:',report['ai_status']); return 0
if __name__=='__main__': sys.exit(main())
