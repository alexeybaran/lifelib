"""Checks on archived diagnostic coverage only. No timing execution."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

import diagnostic_grid as grid


class DiagnosticGridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = grid.collect()

    def test_denominators(self):
        rows = self.rows
        self.assertEqual(len(rows),90)
        self.assertEqual(sum(r['workers']==8 for r in rows),18)
        self.assertEqual([sum(r['route']==route for r in rows) for route in 'PCJ'], [30]*3)
        self.assertTrue(all(r['confirmed'] is False for r in rows))
        _,pairs,failed,flagged,observed,clean,missing = grid.counts(rows)
        self.assertEqual(pairs+failed, sum(len(p.read_bytes().splitlines()) for p in
                                          (grid.HERE/'evidence').glob('cross-*/pairs.jsonl')))
        self.assertEqual(observed+missing,90)
        self.assertLessEqual(clean,observed)
        self.assertEqual(flagged,2)

    def test_failed_launcher_and_repeat(self):
        row, = [r for r in self.rows if (r['case'],r['mode'],r['route'],r['workers'])
                == ('base-2','cpu','J',4)]
        attempts = [a for a in row['attempts'] if a['variant']=='fast']
        self.assertGreaterEqual(len(attempts),2)
        self.assertIn('launcher',attempts[0])
        self.assertNotIn('launcher',attempts[1])
        self.assertEqual(grid.counts([row],'fast')[4:],(1,1,0))

    def test_jit_and_orders(self):
        attempts = [a for r in self.rows if r['route']=='C' and r['case']=='myga-transfer'
                    and r['mode']=='cpu' and r['workers']==1 for a in r['attempts'] if a['variant']=='compact']
        self.assertTrue({(jit,order) for jit in ('default','release') for order in ('HF','FH')}
                        <= {(a['jit'],a['order']) for a in attempts})

    def test_exports(self):
        text = grid.markdown(self.rows)
        s = io.StringIO()
        grid.write_csv(self.rows,s)
        rows = list(csv.DictReader(io.StringIO(s.getvalue())))
        self.assertEqual(len(rows),90)
        for actual, expected in zip(rows,self.rows):
            self.assertEqual(json.loads(actual['attempts']),expected['attempts'])
            for a in expected['attempts']:
                self.assertIn(grid.link(a),text)

    def test_invalid_receipts(self):
        first = (grid.HERE/'evidence/cross-compact/pairs.jsonl').read_text().splitlines()[0]
        row = json.loads(first)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'evidence/cross-compact/pairs.jsonl'
            path.parent.mkdir(parents=True)
            for reason, bad in [('duplicate process',first+'\n'+first),
                                ('misfiled',json.dumps(dict(row,qualified=True))),
                                ('misfiled',json.dumps(dict(row,variant='other'))),
                                ('missing original',first)]:
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError,reason):
                    path.write_text(bad+'\n')
                    grid.collect(Path(tmp))


if __name__ == '__main__':
    unittest.main()
