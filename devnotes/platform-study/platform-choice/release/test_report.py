import copy
import unittest

from report import summarize


class ReportTest(unittest.TestCase):
    def setUp(self):
        def cell(t):
            return dict(runs=[t+0.2,t,t+0.1],seconds=t,values=7920,strict_errors=0)
        self.rows = [dict(lang=lang,mode=mode,workers=w,pair=i,policies=11200,
                          control=cell(0.9),candidate=cell(1.0),order=order)
                     for lang in ('cs','jl') for mode in ('cpu','recursive') for w in (1,4)
                     for i,order in enumerate((['candidate','control'],['control','candidate']))]

    def test_floor(self):
        result = list(summarize(self.rows))
        self.assertEqual(len(result),8)
        self.assertTrue(all(r[5] == .9 for r in result))

    def test_missing_order(self):
        with self.assertRaises(ValueError):
            list(summarize(self.rows[:-1]))

    def test_wrong_report(self):
        self.rows[0]['candidate']['strict_errors'] = 1
        with self.assertRaises(ValueError):
            list(summarize(self.rows))

    def test_duplicate_pair(self):
        with self.assertRaises(ValueError):
            list(summarize(self.rows+copy.deepcopy(self.rows)))

    def test_bad_clock(self):
        self.rows[0]['control']['runs'][0] = float('nan')
        with self.assertRaises(ValueError):
            list(summarize(self.rows))


class EvidenceTest(unittest.TestCase):
    def test_native_reports(self):
        import json
        from pathlib import Path
        evidence = Path(__file__).parent/'evidence'
        rows = [r for r in json.loads((evidence/'checks.json').read_text())
                if r['case'] in ('myga-base','myga-transfer')]
        rows.extend(map(json.loads,(evidence/'edits.jsonl').read_text().splitlines()))
        expected = {(lang,mode,case) for lang in ('cs','jl') for mode in ('cpu','recursive')
                    for case in ('myga-base','myga-transfer','M-forward','M-reverse','U1','M-cycle')}
        self.assertEqual(len(rows),len(expected))
        self.assertEqual({(r['lang'],r['mode'],r['case']) for r in rows},expected)
        for r in rows:
            if r['case'] == 'M-cycle':
                self.assertIn('cycle',r['refused'])
            else:
                self.assertEqual(r['values'],14*16*495)
                self.assertEqual(r['strict_errors'],0)
                for key in ('discrete','flags','ids'):
                    self.assertEqual(r[key],rows[0][key])
        for lang in ('cs','jl'):
            for mode in ('cpu','recursive'):
                hashes = {r['output_sha256'] for r in rows if r['lang']==lang and
                          r['mode']==mode and r['case']!='M-cycle'}
                self.assertEqual(len(hashes),5)
