"""Offline pass accounting against archived PoC 7 records."""
import json
from pathlib import Path
from statistics import median
import tempfile
import unittest

import sensitivity
import wide_screen


class SensitivityTests(unittest.TestCase):
    def setUp(self):
        self.compact = wide_screen.HERE/'evidence/cross-compact/pairs.jsonl'
        self.rows = list(wide_screen.load(self.compact))

    def analyze(self, rows):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'pairs.jsonl'
            path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            return sensitivity.analyze(path)

    def test_journals(self):
        for variant in ('compact', 'wide'):
            path = self.compact.parents[1]/('cross-'+variant)/'pairs.jsonl'
            report = sensitivity.analyze(path)
            self.assertFalse(report['qualified'])
            self.assertEqual(len(report['failed_lines'])+sum(len(g['pairs']) for g in report['groups']),
                             len(path.read_bytes().splitlines()))
            self.assertIn('Outside', sensitivity.render(report))
            json.dumps(report, allow_nan=False)

    def test_passes_and_process_times(self):
        row = self.rows[0]
        record = sensitivity.rates(row)
        h, f = row['H']['runs_s'], row['F']['runs_s']
        self.assertEqual(record['best'], min(h)/min(f))
        self.assertEqual(record['middle'], median(h)/median(f))
        self.assertEqual(record['first'], h[0]/f[0])
        t = record['F']
        self.assertEqual(t['policies_per_s'], [row['policies']/s for s in f])
        self.assertEqual(t['relative_range'], (max(f)-min(f))/median(f))
        self.assertEqual(t['outside_passes_s'], row['F']['stamp']['wall_s']-sum(f))
        self.assertNotIn('compile_s', t['worker_times'])

    def test_order_and_settings_separate(self):
        groups = self.analyze([self.rows[i] for i in (0,1,7,8)])['groups']
        self.assertEqual({g['identity']['jit'] for g in groups}, {'default','release'})
        self.assertEqual(len(groups), 2)
        for group in groups:
            values = [p['best'] for p in group['pairs']]
            self.assertEqual(group['best'], median(values))
            self.assertEqual(group['orders'], dict(zip(['HF','FH'], values)))
            self.assertAlmostEqual(group['quartiles'][1]-group['quartiles'][0], abs(values[0]-values[1])/2)

    def test_reversal_and_singleton(self):
        stats = sensitivity.summary([dict(best=0.99, middle=1, first=1.02, order='HF')])
        self.assertTrue(stats['reversal'])
        self.assertEqual(stats['at_least_one'], 0)
        self.assertIsNone(stats['quartiles'])
        self.assertNotIn('FH', stats['orders'])

    def test_failed_rows_and_duplicate_invocations(self):
        row = self.rows[0]
        report = self.analyze([dict(row, error='worker stopped'), row])
        self.assertEqual(report['failed_lines'], [1])
        self.assertEqual(report['groups'][0]['pairs'][0]['line'], 2)
        with self.assertRaisesRegex(ValueError, 'repeated process'):
            self.analyze([row, row])

    def test_malformed(self):
        row = self.rows[0]
        for key, bad in [('ratio',1/row['ratio']), ('order','FH'), ('source','stale'), ('qualified', True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.analyze([dict(row, **{key:bad})])
        row['F']['stamp']['wall_s'] = 0.1
        with self.assertRaisesRegex(ValueError, 'longer'):
            self.analyze([row])


if __name__ == '__main__':
    unittest.main()
