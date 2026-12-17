"""Run with python -m unittest lifecycle_test from this directory."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

import lifecycle as batch
import lifecycle_resident as client


class Receipts(unittest.TestCase):
    def setUp(self):
        self.rows = list(batch.verified(batch.HERE/'evidence/portfolio.jsonl',
                                        batch.HERE/'portfolio.csv'))

    def test_grid(self):
        rows = list(batch.collect(self.rows))
        self.assertEqual(len(rows),72)
        self.assertEqual(len(set(map(batch.key, rows))),72)
        self.assertTrue(all(r['phase']=='shipped' and r['workers_requested']==1 for r in rows))
        self.assertTrue(any(r['child_peak_kib'] for r in rows))
        self.assertTrue(any(r['compile_s'] for r in rows))
        self.assertTrue(any(r['warm_first_s'] is None for r in rows))
        self.assertTrue(all(r['warm_median_s'] is None or r['warm_median_s'] >= r['warm_best_s']
                            for r in rows))

    def test_stale_worker_and_invalid_usage(self):
        spec, report, line, digest = next(row for row in self.rows if 'stamp' in row[1])
        for change in ({'workers':4}, {'case':'bad'}, {'stamp':dict(exit=1)},
                       {'stamp':dict(exit=0,usage=dict(peak_kib=-1))}):
            with self.assertRaises(ValueError):
                batch.measurements(spec,dict(report,**change),line,digest,'shipped')
        with self.assertRaises(ValueError):
            batch.measurements(spec,report,line,digest,'shipped',build={'artifact':'stale'})

    def test_absent_or_changed_record(self):
        path = batch.HERE/'evidence/portfolio.jsonl'
        with tempfile.TemporaryDirectory() as work:
            damaged = Path(work)/'records.jsonl'
            lines = path.read_text().splitlines()
            for records in (lines[:-1], lines+[lines[-1]], [lines[0]+' ']+lines[1:]):
                damaged.write_text('\n'.join(records)+'\n')
                with self.assertRaises(ValueError):
                    list(batch.verified(damaged,batch.HERE/'portfolio.csv'))

    def test_pair_identity(self):
        spec, report, *_ = self.rows[0]
        record = dict(spec, block=0, phase='screen', H=report, F=report)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'pairs.jsonl'
            path.write_text(json.dumps(record)+'\n')
            with self.assertRaisesRegex(ValueError,'unmatched pair'):
                list(batch.collect(self.rows,timings=path))


class Resident(unittest.TestCase):
    def test_active_history_and_adjacent_months(self):
        premiums = np.array([[10.,0.,0.,0.],[8.,0.,0.,0.]])
        net = np.ones_like(premiums)
        active = np.ones_like(premiums)
        active[1,2] = 0
        actual = client.ledger(net,premiums,active,.1,2)
        client.checked(actual,[[1.,1.,0.,1.],[1.,1.,1.,1.]])
        self.assertTrue(np.all(net==1.))
        for value in (0,-1,True,2.1,4):
            with self.assertRaises(ValueError):
                client.ledger(net,premiums,active,.1,value)

    def test_strict_check(self):
        client.checked(1.+1e-8,1.)
        for actual, expected in ((1e-12,0.),(1.,np.inf),(np.nan,1.),([1.],1.),(3.,1.)):
            with self.assertRaises(ValueError):
                client.checked(actual,expected)

    def test_edit_count(self):
        changes = [e for i in range(5) for e in client.plan(i)]
        for dimension in zip(*changes):
            self.assertEqual(len(set(dimension)),20)
        self.assertEqual(len(set(client.scenarios())),100)

    def test_session_interval(self):
        times = [[t,t+.1] for t in range(1,6)]
        s = client.statistics(times)
        self.assertEqual(s,client.statistics(times))
        self.assertEqual(s['observations'],10)
        self.assertAlmostEqual(s['median_s'],3.05)
        self.assertGreater(s['p95_s'],s['median_s'])
        self.assertLessEqual(s['session_lower_s'],s['median_of_session_medians_s'])
        self.assertGreaterEqual(s['session_upper_s'],s['median_of_session_medians_s'])
        for bad in ([[0]], [[float('nan')]], [[1],[1,2]]):
            with self.assertRaises(ValueError):
                client.statistics(bad)

    def test_incomplete_sessions(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'session.jsonl'
            path.write_text('')
            with self.assertRaisesRegex(ValueError,'incomplete trace'):
                client.summarize(path,5,'PCJ',False)
