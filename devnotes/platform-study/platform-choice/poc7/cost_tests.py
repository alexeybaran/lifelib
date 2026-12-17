"""Run with python -m unittest cost_tests after the standard audit preflight."""
from copy import deepcopy
import csv
import json
from pathlib import Path
import unittest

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
        self.assertEqual(phase('jl/NativeCells.jl','E4',227),'compiler')
        self.assertEqual(phase('jl/NativeCells.jl','E4',112),'runtime')
        self.assertEqual(phase('kit/gather_gen.py','E4',17),'compiler')
        self.assertEqual(phase('gpu-pilot/backends/cpp/pyrt.h','E6',1),'runtime')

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

    def test_snapshot(self):
        root=Path(__file__).resolve().parent
        with (root/'spans.csv').open() as stream:
            rows=list(csv.DictReader(stream))
        for row in rows:
            for field in ('first','last','lines','tokens','sloc'):
                row[field]=int(row[field])
        data=json.loads((root/'cost_totals.json').read_text())
        self.assertEqual(digest(rows),data['sources'])
        self.assertEqual(summary(rows),data['groups'])
        self.assertFalse(data['qualified'])
        self.assertNotEqual(digest(rows[:-1]),data['sources'])
        self.assertNotEqual(digest(rows+rows[:1]),data['sources'])
