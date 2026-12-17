import json
from pathlib import Path
import unittest

import source_diagnostics as diagnostics


class SourceDiagnostics(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (Path(__file__).parent/'evidence/csv-pairs.jsonl').read_text().splitlines()]

    def test_report_and_coverage(self):
        report = diagnostics.render(self.rows)
        self.assertEqual(report, (Path(__file__).parent/'CSV-PERFORMANCE.md').read_text())
        self.assertEqual(report.count(' | – | – | – | – | – | – |'),
                         90-len(set(map(diagnostics.key,self.rows))))

    def test_reject_bad_inputs(self):
        for field in ('artifact','control','csv'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                row = self.rows[0]
                diagnostics.render([dict(row,proof=dict(row['proof'], **{field:''}))])

    def test_reject_bad_dimension(self):
        self.rows[0]['F']['checked']['values'] -= 1
        with self.assertRaises(ValueError):
            diagnostics.render(self.rows)

    def test_bad_ratio(self):
        self.rows[0]['ratio_h_over_f']['best'] *= 1.01
        with self.assertRaises(ValueError):
            diagnostics.render(self.rows)
