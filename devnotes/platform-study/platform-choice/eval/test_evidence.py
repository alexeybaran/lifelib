import json
from pathlib import Path
import tempfile
import unittest

import economics
import score
import statistics_p6


class EvidenceTests(unittest.TestCase):
    def test_strict_crossover(self):
        self.assertEqual(economics.flip(1,3,7,1),4)
        self.assertIsNone(economics.flip(3,3,1,1))
        self.assertIsNone(economics.flip(3,1,1,1))

    def test_unbalanced_series(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            row=dict(order=['jl','cs','p'],block=0,workers=1)
            (folder/'blocks.jsonl').write_text((json.dumps(row)+'\n')*6)
            with self.assertRaises(ValueError):
                statistics_p6.blocks(folder)

    def test_incomplete_session(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            row=dict(route='J',kind='cold',session=0,seconds=[1.0],status='pass')
            (folder/'latency.jsonl').write_text(json.dumps(row))
            with self.assertRaises(ValueError):
                statistics_p6.sessions(folder)

    def test_checked_in_grid(self):
        freeze=json.loads((score.HERE/'freeze.json').read_text())
        rows=score.index(score.lines(score.HERE/'evidence/runs.jsonl'))
        self.assertEqual(set(rows),{(r,c,m) for r in freeze['routes'] for c in freeze['cases']
                                    for m in freeze['modes']})
        for row in rows.values():
            if row['status']=='pass':
                self.assertEqual(set(row['hashes']),{'values','ids','discrete','flags'})
                self.assertEqual(row['exit'],0)
                if row['route'] in 'CJ' and row['mode']=='cpu':
                    self.assertTrue(row['audit'])
