import json
from unittest import TestCase
from copy import deepcopy
from semantic_audit import HERE, read, validate, csv_audit
from pilot_evidence import render


class Scheduling(TestCase):
    def test_reports(self):
        data = read(HERE/'scheduling.json')
        self.assertEqual(set(data),set(csv_audit.CASES))
        for case,width in zip(csv_audit.CASES,[16,16,20,22,15,15]):
            row = data[case]
            self.assertEqual(len(set(row['columns'])),width)
            validate(row,row['columns'])
            for route in 'PCJ':
                self.assertEqual(row[route]['drain'],11 if width>=20 else 0)
                for key in ('outputs','drain','count'):
                    bad = deepcopy(row)
                    if key=='outputs':
                        bad[route][key][0] += 1
                    else:
                        bad[route][key] += 1
                    with self.assertRaises(ValueError):
                        validate(bad,row['columns'])

    def test_timing_builds(self):
        data = read(HERE/'scheduling.json')['base-2']
        lines = (HERE/'evidence/scheduling-pairs.jsonl').read_text().splitlines()
        pairs = [json.loads(line) for line in lines]
        self.assertEqual([row['route'] for row in pairs],['C','J'])
        for row in pairs:
            self.assertEqual((row['case'],row['mode'],row['workers']),('base-2','cpu',4))
            plan = data[row['route']]
            for field in ('artifact','checked','trace_sha256'):
                self.assertEqual(row['proof'][field],plan[field])
            self.assertEqual(row['proof']['csv'],{file:data['inputs'][file] for file in plan['csv']})
        self.assertEqual(render(pairs),(HERE/'SCHEDULING-PAIRS.md').read_text())
