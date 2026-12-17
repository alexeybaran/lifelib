"""Mutation tests for the development gate audit. No native builds or timings."""
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gate_audit as gates

BASE = gates.audit.HERE


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, _ = gates.audit.primary(BASE)

    def test_snapshot(self):
        report = gates.audit_gates(BASE)
        self.assertEqual(len(report['comparisons']), 90)
        self.assertEqual(report['status'], 'development')
        for route in report['routes'].values():
            self.assertEqual(len(route['coverage']), 6)
            for field, expected in [('positive', 118), ('refused', 4)]:
                self.assertEqual(sum(row[field] for row in route['coverage'].values()), expected)
            for scope, shortfall in [('core', 480), ('W8', 120)]:
                self.assertEqual(route['performance'][scope]['pairs_missing'], shortfall)

    def test_cross_book_identity_and_activation(self):
        for case, field in [('S-restore', 'hashes'), ('S-alt', 'input'), ('S-fee-alt', 'artifacts')]:
            records = self.records.copy()
            key = 'P', case, 'cpu'
            records[key] = dict(records[key])
            if field == 'input':
                records[key][field] = records['P', 'ulsg-base', 'cpu'][field]
            elif field == 'hashes':
                records[key][field] = {}
            else:
                records[key][field] = {'effective.json': 'wrong'}
            with self.subTest(case=case), self.assertRaises(ValueError):
                gates.changed_books(records)

    def test_all_products_and_orders(self):
        for scope, expected in (('core', 1440), ('full', 1800)):
            plans = list(gates.schedule(scope))
            self.assertEqual(len(plans), expected)
            counts = Counter(tuple(p[k] for k in gates.FIELDS) + (p['order'],) for p in plans)
            self.assertEqual(counts, {key+(order,): 10 for key in gates.GRID
                                      if scope == 'full' or key[-1] != 8 for order in ('HF', 'FH')})
            self.assertEqual(Counter(p['product'] for p in plans),
                             {p: expected // 3 for p in gates.PRODUCTS})

    def test_no_safety_credit_for_wrong_diagnostic_or_stale_image(self):
        evidence = BASE/'evidence'
        for file, field in [('boundary7', 'diagnostic'), ('adjacent', 'artifact'),
                            ('safety7', 'stale_blocked')]:
            path = evidence/(file+'.jsonl')
            values = gates.rows(path)
            values[0][field] = [] if field == 'stale_blocked' else '0'*64
            original = gates.rows
            with self.subTest(field=field), patch.object(gates, 'rows',
                    side_effect=lambda p: values if p == path else original(p)), self.assertRaises(ValueError):
                gates.safety(evidence, self.records)

    def test_unrounded_floor_and_pending_bias_review(self):
        points = [dict(best=0.999999999, clear=True, order=s) for s in ['HF', 'FH']*10]
        self.assertEqual(gates.interval(points)['status'], 'below')
        for row in points:
            row['best'] = 1.0
        self.assertEqual(gates.interval(points)['status'], 'confirmed')
        points[0]['clear'] = False
        self.assertEqual(gates.interval(points)['status'], 'unresolved')
        points[0]['order'] = 'FH'
        with self.assertRaises(ValueError):
            gates.interval(points)

    def test_stale_shortlist(self):
        screen = dict(commit='abc', pairs_sha256='xyz')
        checked = {('P','ulsg-base','cpu','H'): dict(artifact='new')}
        freeze = dict(commit='abc', screen='xyz', artifacts={'P/ulsg-base/cpu': {'H':'old'}})
        with self.assertRaisesRegex(ValueError, 'image'):
            gates.check_freeze(freeze, screen, checked)
        freeze['screen'] = 'wrong'
        with self.assertRaisesRegex(ValueError, 'stale'):
            gates.check_freeze(freeze, screen, checked)

    def test_confirmation_replay(self):
        spec = next(gates.schedule('core'))
        host = dict(commit='a'*40, quota='max', available=1, affinity=[0])
        screen = dict(commit=host['commit'], pairs=432, required=432, scope='core', pairs_sha256='xyz')
        pair = dict(spec, identity=host, bias_review='clear')
        history = [dict(phase='screen', end=1)]
        for t, side in enumerate(spec['order'], 1):
            pair[side] = dict(stamp=dict(start_unix=t, affinity=[0]),
                              runs_s=[4, 6, 8] if side == 'F' else [9, 3.96, 7])
            history.append(dict(spec, side=side, identity=host, start=t, end=t+1, result=pair[side]))
        with tempfile.TemporaryDirectory() as tmp, patch.object(gates.audit, 'elapsed'), \
                patch.object(gates.audit, 'output_file', side_effect=lambda d, a, s, r: s):
            d = Path(tmp)
            (d/'finalists.json').write_text(json.dumps(dict(commit=host['commit'], screen='xyz')))
            (d/'timing-attempts.jsonl').write_text('\n'.join(map(json.dumps, history)))
            path = d/'confirmation.jsonl'
            path.write_text(json.dumps(pair))
            results, failed = gates.confirmation(d, screen, {})
            self.assertFalse(failed)
            self.assertEqual(next(iter(results.values()))[0]['best'], 0.99)
            for bad in ['', json.dumps(pair)+'\n'+json.dumps(pair),
                        json.dumps(dict(pair, product='wrong')), json.dumps(dict(pair, phase='screen'))]:
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    gates.confirmation(d, screen, {})


if __name__ == '__main__':
    unittest.main()
