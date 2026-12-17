"""Check archived replay diagnostics against their exact verified builds."""
import copy
import json
from pathlib import Path
import unittest

import pilot_evidence

HERE = Path(__file__).resolve().parent


def rows(name):
    return [json.loads(s) for s in (HERE/'evidence'/name).read_text().splitlines()]


class PilotEvidence(unittest.TestCase):
    def setUp(self):
        self.reports = rows('pilot-reports.jsonl')
        self.pairs = rows('pilot-pairs.jsonl')

    def test_receipts(self):
        text = pilot_evidence.verified_pairs(self.reports,self.pairs)
        self.assertEqual(text,(HERE/'PILOT-MEASUREMENTS.md').read_text())
        for p in self.reports:
            self.assertEqual(len(p['generated']),64)
            self.assertEqual(len(p['trace_sha256']),64)
            if p['mode']=='cpu':
                self.assertGreater(p['phases'],0)
                if p['case'].startswith('myga'):
                    self.assertEqual(p['phases'],p['control_schedule']['phases'])
            elif p['route']=='J':
                self.assertGreater(p['cells'],0)
            else:
                self.assertIn('Pilot.Runtime.MemoF',p['storage'])

    def test_stale(self):
        bad = copy.deepcopy(self.pairs)
        bad[0]['proof']['artifact'] = '0'*64
        with self.assertRaisesRegex(ValueError,'unmatched'):
            pilot_evidence.verified_pairs(self.reports,bad)
        with self.assertRaisesRegex(ValueError,'incomplete'):
            pilot_evidence.verified_pairs(self.reports[:-1],self.pairs)

    def test_wrong_driver(self):
        self.pairs[0]['F']['worker']['driver']='other'
        with self.assertRaisesRegex(ValueError,'wrong profile'):
            pilot_evidence.verified_pairs(self.reports,self.pairs)

    def test_update_requires_identical_outputs(self):
        update = copy.deepcopy(self.reports[0])
        update['checked']['output_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'incompatible'):
            pilot_evidence.verified_pairs(self.reports,self.pairs,[update])

    def test_follow_up(self):
        updates = rows('pilot-updates.jsonl')
        pairs = rows('pilot-follow-up.jsonl')
        self.assertEqual(len(updates),15)
        self.assertEqual(pilot_evidence.verified_pairs(self.reports,pairs,updates),
                         (HERE/'PILOT-FOLLOW-UP.md').read_text())
