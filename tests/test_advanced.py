import tempfile
import unittest
from pathlib import Path
import json
from unittest.mock import patch
from repolens.advanced import components, impact, enrich_advanced, snapshot, compare, parse_evidence, search, content_evidence, fingerprints
from repolens.engine import build_report
from repolens.parsers import analyze
from repolens.__main__ import main
from repolens.gui import command


class AdvancedTests(unittest.TestCase):
    def test_extra_languages(self):
        cases={'Elixir':'def run(x), do: x','Erlang':'run(X) -> X.','Haskell':'run x = x','F#':'let run x = x','OCaml':'let run x = x','Visual Basic':'Function run(x As Integer) As Integer','Nim':'proc run(x: int): int = x','Zig':'fn run(x: i32) i32 {return x;}','Julia':'function run(x)\n x\nend','Perl':'sub run { return 1; }','Tcl':'proc run {x} {return $x}','Solidity':'function run(uint x) public returns (uint) {return x;}','GDScript':'func run(x):\n return x','Fortran':'subroutine run(x)','VHDL':'function run(x: integer) return integer','Verilog':'function run(x);','Apex':'public int run(int x) {return x;}','Shader':'float run(float x) {return x;}','Clojure':'(defn run [x] x)'}
        for lang, source in cases.items():
            with self.subTest(language=lang):
                r=analyze(source,lang,'',False); self.assertTrue(any(s['name']=='run' for s in r['symbols']),r)
    def test_graph_cycles_deep(self):
        self.assertEqual(components(4,[(0,1),(1,0),(1,2),(2,3)]),[[0,1]])
        self.assertEqual(components(5000,[(i,i+1) for i in range(4999)]),[])
    def test_impact_snapshot_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'a.py').write_text('from b import helper\ndef run(x): return helper(x)'); (p/'b.py').write_text('def helper(x): return x')
            r=build_report(p,p/'out',enable_ts=False); enrich_advanced(r,impacts=['b.py','helper'])
            self.assertEqual(impact(r,'b.py')['matches'][0]['impacted_files'],['a.py']); self.assertIn('a.py',impact(r,'helper')['matches'][0]['impacted_files']); self.assertEqual(search(r,'helper')[0]['symbol'],'helper')
            old=snapshot(r); (p/'b.py').write_text('def helper(x): return x+1'); (p/'new.py').write_text('pass')
            r=build_report(p,p/'out',enable_ts=False); c=compare(snapshot(r),old); self.assertEqual(c['changed'],['b.py']); self.assertEqual(c['added'],['new.py'])
    def test_imported_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'input'; p.write_text('<testsuite><testcase/><testcase><failure/></testcase><testcase><skipped/></testcase></testsuite>'); r=parse_evidence(p,'junit'); self.assertEqual((r['tests'],r['failures'],r['skipped']),(3,1,1))
            p.write_text('<coverage lines-covered="9" lines-valid="10"/>'); self.assertEqual(parse_evidence(p,'cobertura')['covered'],9)
            p.write_text('SF:a/x.py\nDA:1,0\nDA:2,1\nend_of_record\nSF:b/x.py\nDA:1,1\nend_of_record'); r=parse_evidence(p,'lcov'); self.assertEqual((r['covered'],r['total']),(2,3))
            p.write_text('<!DOCTYPE x [<!ENTITY y "bad">]><x/>'); self.assertRaises(ValueError,parse_evidence,p,'junit')
    def test_contract_notebook(self):
        self.assertEqual(content_evidence('{"paths":{"/health":{}}}','OpenAPI','openapi.json')[0]['name'],'/health')
        self.assertEqual(content_evidence('{"cells":[{"cell_type":"code","source":["SECRET"]}]}','Notebook','demo.ipynb')[0]['name'],'cell-1')
    def test_full_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); src=p/'src'; src.mkdir(); (src/'custom.xyz').write_text('unknown'); (src/'.env').write_text('SECRET=123'); (src/'a.py').write_text('def run():\n return 1'); out=p/'out'
            self.assertEqual(main([str(src),'-o',str(out),'--include-unknown-text','--impact','run','--question','run','--no-tree-sitter']),0)
            r=json.loads((out/'report.json').read_text()); self.assertEqual(set(x['path'] for x in r['files']),{'custom.xyz','a.py'}); self.assertEqual(len(r['diagrams']),12); self.assertEqual(len(r['questions'][0]['hits']),1)
            for n in ['snapshot.json','sbom.cdx.json','traceability.csv','dependency-hotspots.csv','findings.sarif']: self.assertTrue((out/n).is_file())
    def test_clone_fingerprint(self):
        src='def run(x):\n a = x + 1\n b = a + 2\n c = b * 3\n d = c - 1\n e = d + 8\n f = e * 2\n return f\n'
        s=analyze(src,'Python','.py')['symbols']; self.assertEqual(len(fingerprints(src,'Python',s)),1)
    def test_gui_command(self):
        args=command('project & more','out','local',True,True); self.assertIn('project & more',args); self.assertIn('--ai-source',args); self.assertIn('--include-unknown-text',args)

if __name__=='__main__': unittest.main()
