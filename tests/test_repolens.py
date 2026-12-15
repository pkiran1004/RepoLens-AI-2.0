import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from repolens.parsers import analyze,mask
from repolens.engine import build_report,configuration
from repolens.diagrams import generate
from repolens.report import render
from repolens.ai import enrich
from repolens.__main__ import main

class RepoLensTests(unittest.TestCase):
    def test_languages(self):
        samples=[('Python','.py','def add(a,b):\n return a+b','add'),('JavaScript','.js','function add(a,b) { return a+b; }','add'),('TypeScript','.ts','const add = (x: number): number => { return x; };','add'),('Java','.java','class A { public int add(int a) { return a; } }','add'),('Go','.go','func add(x int) int { return x }','add'),('C#','.cs','class A { public int add(int a) { return a; } }','add'),('C','.c','int add(int a) { return a; }','add'),('C++','.cpp','int add(int a) { return a; }','add'),('Rust','.rs','fn add(a: i32) -> i32 { a }','add'),('Ruby','.rb','def add(a)\n a\nend','add'),('PHP','.php','<?php function add($a) { return $a; }','add'),('Kotlin','.kt','fun add(a: Int): Int { return a }','add'),('Swift','.swift','func add(a: Int) -> Int { return a }','add'),('Scala','.scala','def add(a: Int): Int = { a }','add'),('Shell','.sh','add() { echo a; }','add'),('PowerShell','.ps1','function Get-Total { return 1 }','Get-Total'),('Lua','.lua','function add(a)\n return a\nend','add'),('R','.r','add <- function(a) { a }','add'),('Dart','.dart','int add(int a) { return a; }','add'),('Groovy','.groovy','int add(int a) { return a }','add')]
        for lang,ext,text,name in samples:
            with self.subTest(lang=lang): self.assertIn(name,[s['name'] for s in analyze(text,lang,ext,False)['symbols']])
    def test_python_precise(self):
        r=analyze('class A:\n def run(self, x):\n  if x:\n   return helper(x)\n  raise ValueError()','Python','.py'); s=r['symbols'][1]; self.assertEqual(s['name'],'A.run'); self.assertEqual(s['parameters'],['self','x']); self.assertIn('helper',s['calls']); self.assertEqual(s['branch_points'],1); self.assertEqual(s['raises'],['ValueError'])
    def test_python_malformed(self): self.assertEqual(analyze('def (','Python','.py')['parse_status'],'failed')
    def test_mask(self):
        r=analyze('// function fake() {}\nconst s="function alsoFake() {}";\nfunction real() {}','JavaScript','.js',False); self.assertEqual([s['name'] for s in r['symbols']],['real'])
    def test_config(self):
        _,_,tables,_,_=configuration('CREATE TABLE a (id INT); CREATE TABLE b (id INT, a INT REFERENCES a(id));','schema.sql','SQL'); self.assertEqual(len(tables),2); self.assertEqual(tables[1]['references'][0]['table'],'a')
        d,_,_,_,_=configuration('{"dependencies":{"express":"1"}}','package.json','JSON'); self.assertEqual(d[0]['name'],'express')
    def test_scan_and_export(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'project'; root.mkdir(); out=Path(t)/'report'; out.mkdir()
            (root/'a.py').write_text('from b import helper\ndef run(x):\n return helper(x)\npassword = "SECRET_EXAMPLE_9876"\n')
            (root/'b.py').write_text('def helper(x):\n return x\n'); (root/'other.js').write_text('function helper(x) {return x;}')
            (root/'.env').write_text('DO_NOT_SCAN=hidden'); (root/'skip.py').write_text('def ignored(): pass'); (root/'large.py').write_text('x'*3000)
            (root/'bad.py').write_text('def broken('); (root/'node_modules').mkdir(); (root/'node_modules'/'hidden.py').write_text('x=1')
            r=build_report(root,out,max_bytes=500,enable_ts=False,ignore=['skip.py']); paths=[x['path'] for x in r['files']]
            self.assertEqual(set(paths),{'a.py','b.py','bad.py','other.js'}); self.assertEqual(len(r['call_edges']),1); self.assertTrue(any(f['category']=='Potential secret' for f in r['findings']))
            r['diagrams']=generate(r,out); render(r,out)
            self.assertEqual(len(r['diagrams']),8); self.assertNotIn('SECRET_EXAMPLE_9876',(out/'report.json').read_text()); self.assertIn('Proposed; not executed',(out/'test-cases.csv').read_text()); self.assertTrue((out/'report.html').is_file())
            self.assertEqual(len(list((out/'diagrams').glob('*.svg'))),8)
    def test_ai_mock_and_failure(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); (root/'a.py').write_text('def f(x): return x'); r=build_report(root,root/'report',enable_ts=False)
            with patch('repolens.ai.ask',return_value='Mock explanation') as a:
                enrich(r,root,'local-model',2,1); self.assertEqual(a.call_count,2); self.assertEqual(r['ai_files'][0]['text'],'Mock explanation'); self.assertNotIn('source_excerpt',a.call_args.args[1])
            with patch('repolens.ai.ask',side_effect=ConnectionError): enrich(r,root,'local-model',2,1); self.assertIn('overview failed',r['ai_status'])
    def test_cli_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); (p/'x').write_text('keep')
            with self.assertRaises(SystemExit): main([str(p),'-o',str(p)])
            self.assertEqual((p/'x').read_text(),'keep')
    def test_html_escape(self):
        from repolens.report import Document
        with tempfile.TemporaryDirectory() as t:
            d=Document(); d.para('<script>alert(1)</script>'); d.save(Path(t),'test'); self.assertIn('&lt;script&gt;',(Path(t)/'report.html').read_text())

if __name__=='__main__': unittest.main()
