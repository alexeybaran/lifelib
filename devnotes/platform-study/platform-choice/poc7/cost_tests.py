"""Run with python -m unittest cost_tests after the standard audit preflight."""
from copy import deepcopy
import csv
import json
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch

import handover
from cost_handover import verify_staging,IMPORTS,canonical

import ledger
from cost_tables import summary,phase,digest
from cost_sources import toolkit_sources


class Scope(unittest.TestCase):
    def test_formatting(self):
        for lang,text,sloc in [
            ('cpp','// ignore\nstruct Bank\n{\n int epoch;\n};\n',{2,4}),
            ('cs','/// ignore\nclass Bank\n{\n string rule = "// live";\n}\n',{2,4}),
            ('jl','"ignore"\nfunction f()\n return "# live"\nend\n',{2,3}),
            ('py','"""ignore"""\nrule = (\n "# live"\n)\n',{2,3}),
        ]:
            with self.subTest(lang=lang):
                occupied,normalized,tokens=ledger.measures(text,lang)
                self.assertEqual(normalized,sloc)
                self.assertTrue(occupied>normalized)
                self.assertNotIn(1,tokens)
                self.assertGreater(sum(tokens.values()),len(normalized))

    def test_phase(self):
        self.assertEqual(phase('cs/RecursiveEmitter.cs','E4',125),'compiler')
        self.assertEqual(phase('cs/Runtime.cs','E4',54),'runtime')
        self.assertEqual(phase('jl/NativeCells.jl','E4',227),'runtime')
        self.assertEqual(phase('jl/NativeCells.jl','E4',339),'compiler')
        self.assertEqual(phase('cs/RecursiveHot.cs','E4',49),'compiler')
        self.assertEqual(phase('poc7/pilot_space.jl','E4',20),'runtime')
        self.assertEqual(phase('poc7/pilot_space.jl','E4',94),'compiler')
        self.assertEqual(phase('jl/loop.jl','E5',326),'runtime')
        self.assertEqual(phase('jl/loop.jl','E5',422),'runtime')
        self.assertEqual(phase('jl/loop.jl','E5',426),'compiler')
        self.assertEqual(phase('jl/loop.jl','E5',457),'compiler')
        self.assertEqual(phase('kit/pilot/julia/src/Cells.jl','E4',482),'compiler')
        self.assertEqual(phase('cs/HandoverSchedule.cs','E5',145),'compiler')
        self.assertEqual(phase('jl/NativeCells.jl','E4',112),'runtime')
        self.assertEqual(phase('kit/gather_gen.py','E4',17),'compiler')
        self.assertEqual(phase('gpu-pilot/backends/cpp/pyrt.h','E6',1),'runtime')

    def test_marker(self):
        spec=[(1,'E8'),('bool handover =','E3')]
        self.assertEqual(list(ledger.split_ranges('sample',['// setup','', '  bool handover = true'],spec)),
                         [(1,'E8'),(3,'E3')])
        for bad in ([],['bool handover = true','bool handover = false']):
            with self.assertRaises(ValueError):
                list(ledger.split_ranges('sample',bad,spec))

    def test_joint(self):
        def unit(route,n):
            return dict(route=route,lines=n,sloc=n,tokens=2*n,phase='compiler',component='E3')
        table=[unit('PCJ',120)]+[unit(r,30) for r in 'PCJ']
        tables=summary(table)
        self.assertEqual(tables['PCJ']['E'],210)
        self.assertEqual(tables['PC']['E'],180)
        for route in 'PCJ':
            self.assertEqual(tables[route]['E'],150)
        bad=deepcopy(table)
        bad[0]['phase']=''
        with self.assertRaises(ValueError):
            summary(bad)

    def test_pin(self):
        paths={s[1] for s in toolkit_sources()}
        self.assertEqual(len(paths),5)
        self.assertIn('kit/pilot/incumbent/src/gather_gen.py',paths)

    def test_staged_imports(self):
        def stage(compact=False):
            with tempfile.TemporaryDirectory() as work:
                return verify_staging(ledger.STUDY,Path(work),compact)
        copies=stage()
        self.assertEqual(copies,stage(compact=True))
        self.assertEqual(set(copies),{canonical(spec) for _,spec,_ in IMPORTS.values()})
        self.assertEqual(len(copies),4)
        actual=handover.stage
        def tamper(lang,path):
            actual(lang,path)
            if lang=='jl':
                with (path/'NativeCells.jl').open('a') as stream:
                    stream.write('injected = true')
        with patch.object(handover,'stage',tamper), self.assertRaisesRegex(ValueError,'different staged source'):
            stage()

        def drop_space(lang,path):
            actual(lang,path)
            if lang=='jl':
                main=path/'main.jl'
                main.write_text(main.read_text().replace('const POC7_PILOT_SPACE = true',''))
        with patch.object(handover,'stage',drop_space), self.assertRaisesRegex(ValueError,'space adapter'):
            stage(compact=True)

    def test_snapshot(self):
        root=Path(__file__).resolve().parent
        with (root/'spans.csv').open() as stream:
            rows=list(csv.DictReader(stream))
        for row in rows:
            for field in ('first','last','lines','tokens','sloc'):
                row[field]=int(row[field])
        data=json.loads((root/'cost_totals.json').read_text())
        self.assertEqual(digest(rows),data['sources'])
        imports=[r for r in rows if r['provenance']=='handover']
        self.assertEqual({r['origin'] for r in imports},{canonical(spec) for _,spec,_ in IMPORTS.values()})
        with (root/'cost_dependencies.csv').open() as stream:
            charged=[r for r in csv.DictReader(stream) if r['status']=='charged at origin']
        self.assertEqual(len(charged),4)
        self.assertEqual({r['sha256'] for r in charged},{r['sha256'] for r in imports})
        self.assertEqual({r['route'] for r in rows if r['origin'].endswith('/handover.py')},{'C','J','CJ'})
        for name,route in [('RecursiveHot.cs','C'),('RecursiveInline.cs','C'),('pilot_space.jl','J')]:
            self.assertEqual({r['route'] for r in rows if r['origin'].endswith('/'+name)},{route})
        for name,marker,role,route in [
            ('RecursiveInline.cs','bool Known(IOperation','E2','C'),
            ('RecursiveInline.cs','if (opaque.Contains(m)','E3','C'),
            ('Compiler.cs','? RecursiveInline.Prove(','E3','C'),
            ('RecursiveHot.cs','if (inlineSafe)','E4','C'),
            ('RecursiveEmitter.cs','reserveLookup = $$','E4','C'),
            ('Timing.cs','if (activeVector)','E7','C'),
            ('nativebench.py',"env['CS_REDUCTION']",'I','C'),
            ('nativebench.py','def julia(','E8','J'),
        ]:
            with self.subTest(name=name,marker=marker):
                spans=[r for r in rows if r['origin'].endswith('/'+name)]
                path,={r['origin'] for r in spans}
                lines=(ledger.STUDY/path).read_text().splitlines()
                number,=[i for i,line in enumerate(lines,1) if line.lstrip().startswith(marker)]
                span,=[r for r in spans if r['first']<=number<=r['last']]
                self.assertEqual((span['component'],span['route']),(role,route))
        self.assertEqual(summary(rows),data['groups'])
        self.assertFalse(data['qualified'])
        self.assertNotEqual(digest(rows[:-1]),data['sources'])
        self.assertNotEqual(digest(rows+rows[:1]),data['sources'])
