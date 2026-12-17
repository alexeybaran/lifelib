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

    def test_recovery(self):
        updates = rows('pilot-recovery-reports.jsonl')
        pairs = rows('pilot-recovery.jsonl')
        self.assertEqual(pilot_evidence.verified_pairs(self.reports,pairs,updates),
                         (HERE/'PILOT-RECOVERY.md').read_text())
        for row in pairs:
            if row['route']=='J':
                self.assertEqual(row['F']['worker']['recoveries'],0)
        failed, = rows('pilot-failures.jsonl')
        worker, = rows('pilot-ulsg-rejected.json')
        self.assertEqual(worker['artifact_sha256'],failed['proof']['artifact'])
        self.assertEqual(worker['recoveries'],8000)

    def test_va_schedules(self):
        plan = json.loads((HERE/'evidence/pilot-va-schedules.json').read_text())
        p,c,j = (plan[k] for k in 'PCJ')
        self.assertEqual(len(plan['columns']),20)
        self.assertEqual(p['outputs'],c['outputs'])
        self.assertEqual([x['count'] for x in (p,c,j)],[175,191,200])
        self.assertEqual([max(x['outputs']) for x in (p,c,j)],[11,11,22])
        self.assertEqual(j['skipped'],56)
        self.assertEqual(c['instances']['UnitGrowth']+c['instances']['InvReturnMth'],18)
        self.assertEqual(j['instances']['sa_pp_at']+j['instances']['sa_pp'],64)
        self.assertEqual(sum(v for k,v in p['instances'].items() if k.startswith('sa_pos')),36)
        for route in 'CJ':
            report, = [r for r in rows('pilot-recovery-reports.jsonl')
                       if r['case']=='base-2' and r['mode']=='cpu' and r['route']==route]
            self.assertEqual(report['phases'],plan[route]['count'])
            if route=='J':
                self.assertEqual(report['generated'],j['sha256'])
