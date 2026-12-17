"""Mutation tests for the standalone PoC 7 development auditor."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import independent_audit as audit


class InventoryTests(unittest.TestCase):
    def test_primary_and_portfolio(self):
        rows, _ = audit.primary(audit.HERE)
        self.assertEqual(len(rows), 366)
        self.assertEqual(len(audit.development_tables(audit.HERE, rows)), 72)

    def test_w8_is_not_optional_in_full_grid(self):
        specs = list(audit.schedule('full'))
        self.assertEqual(len(specs), 540)
        self.assertEqual(sum(r['workers'] == 8 for r in specs), 108)
        self.assertEqual(len(list(audit.schedule('core'))), 432)
        rows = audit.index(specs, 'case route mode workers block')
        with self.assertRaises(ValueError):
            audit.index(specs + specs[:1], 'case route mode workers block')
        keys = set(rows)
        del rows['base-2', 'P', 'cpu', 8, 0]
        with self.assertRaises(ValueError):
            audit.inventory(rows, keys, 'missing W8')

    def test_refusal_must_identify_the_defect(self):
        for case in audit.NEGATIVE:
            with self.assertRaises(ValueError):
                audit.refusal(dict(case=case, exit=1, reason='unsupported width'))

    def test_ratios_and_passes(self):
        self.assertEqual(audit.ratios([8, 6, 2], [4, 10, 20]),
                         dict(best=0.5, first=2, middle=0.6))

    def test_environment_capacity(self):
        host = dict(commit='c'*40, quota='400000', period='100000', available=4, affinity=list(range(8)))
        with self.assertRaises(ValueError):
            audit.host_check(host, host['commit'], 8)


class MatchedDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.revision = 'a' * 40
        identity = dict(commit=self.revision, affinity=[0, 1, 2, 3], quota='max', period='100000', available=4)
        spec = next(audit.schedule('core'))
        self.pair = dict(spec, identity=identity)
        self.verified = {}
        self.attempts = []
        for i, side in enumerate('HF'):
            start = 10 + 25*i
            artifact = 'cd'[i] * 64
            out = 'e'*64
            gather = 'f'*64
            self.verified['P', 'ulsg-base', 'recursive', side] = dict(artifact=artifact, gather=gather)
            stamp = dict(command=[f'/tmp/mx2cy/ulsg-base/{side}/runs/123'], exit=0,
                         wall_s=20, start_unix=start + 1, affinity=identity['affinity'])
            row = dict(case='ulsg-base', side=side, artifact=artifact, verified_artifact=artifact,
                       verified_output=out, warmup=out, outputs=[out]*3, gather=gather, workers=1, pids=[i+1],
                       flags=0, stamp=stamp, runs_s=[4, i+1, 5],
                       checked=dict(values=11355, strict_errors=0, max_abs_error=0, output_sha256=out),
                       timing=dict(platform='incumbent', n_projection_items=9000, threads=1,
                                   warm_run_s=i+1, book='timing9000'))
            self.pair[side] = row
            self.attempts.append(dict(spec, side=side, result=row, identity=identity, start=start, end=start+23))

    def replay(self):
        (self.root / 'screen-pairs.jsonl').write_text(json.dumps(self.pair) + '\n')
        ledger = ''.join(json.dumps(a) + '\n' for a in self.attempts)
        (self.root / 'timing-attempts.jsonl').write_text(ledger)
        return audit.campaign(self.root, self.revision, 'core', self.verified, {})

    def test_incomplete_prefix_has_no_confirmed_score(self):
        report = self.replay()
        self.assertEqual(report['pairs'], 1)
        self.assertIsNotNone(report['next_pair'])
        self.assertFalse(report['six_block_medians'])
        self.assertEqual(report['ratios']['P/ulsg-base/recursive/1'][0]['best'], 0.5)

    def test_cross_linked_stale_artifact(self):
        self.pair['F'].update(artifact='0'*64, verified_artifact='0'*64)
        with self.assertRaisesRegex(ValueError, 'stale image'):
            self.replay()

    def test_interrupted_pair_is_never_counted(self):
        failed = self.attempts[1]
        failed.pop('result')
        failed['error'] = 'signal 15: Terminated'
        (self.root / 'screen-pairs.jsonl').write_text('')
        (self.root / 'timing-attempts.jsonl').write_text(''.join(json.dumps(a) + '\n' for a in self.attempts))
        result = audit.campaign(self.root, self.revision, 'core', self.verified, {})
        self.assertEqual(result['pairs'], 0)
        self.assertEqual(result['attempts'], 2)
        self.assertEqual(result['failures_awaiting_review'][0]['signal'], 15)
        self.assertEqual(result['next_pair']['case'], 'ulsg-base')

    def test_missing_attempt(self):
        self.attempts.pop()
        with self.assertRaisesRegex(ValueError, 'missing or mismatched'):
            self.replay()

    def test_overlapping_attempts(self):
        self.attempts[1]['start'] = self.attempts[0]['start']
        with self.assertRaisesRegex(ValueError, 'overlap'):
            self.replay()

    def test_wrong_dimensions(self):
        for name, value in (('product', 'va'), ('fields', 16), ('workers', 8), ('floor', 0.9)):
            original = self.pair[name]
            self.pair[name] = value
            with self.assertRaisesRegex(ValueError, 'dimension'):
                self.replay()
            self.pair[name] = original

    def test_not_the_fastest_pass(self):
        self.pair['F']['timing']['warm_run_s'] = 5
        with self.assertRaisesRegex(ValueError, 'wrong pass'):
            self.replay()

    def test_modified_pair_time(self):
        self.pair = deepcopy(self.pair)
        self.pair['F']['runs_s'][0] = 0.001
        with self.assertRaisesRegex(ValueError, 'mismatched attempt'):
            self.replay()


if __name__ == '__main__':
    unittest.main()
