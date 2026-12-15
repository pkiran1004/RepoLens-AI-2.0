"""Ask or search an existing report without rescanning the source tree."""
import argparse
import json
from .advanced import read_artifact, search, impact
from .ai import ask


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',help='Existing report.json')
    p.add_argument('question',nargs='?',help='Evidence keyword query')
    p.add_argument('--impact',help='Exact file, symbol name or symbol ID')
    p.add_argument('--ollama-model',help='Optional trusted local model for question answering')
    p.add_argument('--timeout',type=int,default=180)
    p.add_argument('--limit',type=int,default=12)
    a=p.parse_args(argv)
    if not a.question and not a.impact: p.error('Supply a question or --impact')
    if not 1 <= a.limit <= 100 or a.timeout <= 0: p.error('Invalid limits')
    if a.ollama_model and 'cloud' in a.ollama_model.lower(): p.error('Choose a local model')
    try:
        report=json.loads(read_artifact(a.report))
        result={}
        if a.question:
            result.update(question=a.question,hits=search(report,a.question,a.limit))
            if a.ollama_model and result['hits']:
                try: result['answer']=ask(a.ollama_model,result,'Explain only the supplied evidence and identify unknowns.',a.timeout)
                except Exception as e: result['answer']='Local AI request failed: '+type(e).__name__
        if a.impact: result['impact']=impact(report,a.impact)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e: p.error('Invalid or unreadable report: '+type(e).__name__)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0

if __name__=='__main__': raise SystemExit(main())
