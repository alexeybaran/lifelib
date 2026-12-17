"""Offline checks for the six compiled-demand records."""
from copy import deepcopy
import json
import math
import re
import unittest

from compiled_demand import CASES, HERE, receipt, require


def check(rows):
    require([r['case'] for r in rows] == list(CASES), 'case inventory')
    for row in rows:
        case = row['case']
        _, t = CASES[case]
        require((row['route'], row['mode'], row['side'], row['policy_index']) ==
                ('P', 'recursive', 'F', 0), 'scope')
        worker = receipt('portfolio', route='P', mode='recursive', side='F', case=case)
        require(row['artifact'] == worker['report']['artifact'], 'worker drift')
        for mode in ('recursive', 'cpu'):
            source = receipt('runs', route='P', mode=mode, case=case)['artifacts']['effective.json']
            require(source == row['source'], 'source drift')
        require(row['gold'] == receipt('references', case=case)['digests']['values'], 'gold drift')
        require(all(re.fullmatch('[a-f0-9]{64}', row[k]) for k in ('generated_c', 'module')), 'hash')
        require(row['initial_slots'] == row['recreated_slots'] == 0 and 'net_cf' in row['untouched'],
                'unexpected eager computation')
        calls = row['calls']
        require([(v['cell'], v['args']) for v in calls] == [
            ('pols_if_at', [120,1]), ('pols_if_at', [3,1]), ('pols_if_at', [120,1]),
            ('expenses', [t]), ('expenses', [t])], 'query sequence')
        for call in calls:
            count = call['new_slots']
            require(type(count) is int and count >= 0 and call['hit'] is (count == 0), 'tag count')
            x, y = call['value'], call['expected']
            require(math.isfinite(x) and math.isfinite(y) and
                    (x == 0 if y == 0 else abs(x-y) <= 1e-6+1e-10*abs(y)), 'value')
        for first, again in [(0,2), (3,4)]:
            require(not calls[first]['hit'] and calls[again]['hit'] and
                    calls[first]['value'] == calls[again]['value'], 'repeat')
        require(0 < sum(v['new_slots'] for v in calls) == row['populated'] < row['available_slots'],
                'cache totals')
    for base, edit in zip(rows[::2], rows[1::2]):
        require(all(base[k] != edit[k] for k in ('artifact','module','source')) and
                base['calls'][-1]['value'] != edit['calls'][-1]['value'], 'edit not exercised')


class CompiledDemand(unittest.TestCase):
    def setUp(self):
        path = HERE/'evidence/compiled-demand.jsonl'
        self.rows = list(map(json.loads, path.read_text().splitlines()))

    def test_receipts(self):
        check(self.rows)

    def test_mutations(self):
        for field, value in [('artifact','stale'), ('untouched',[]), ('recreated_slots',1),
                             ('populated',0), ('hit',False), ('value',float('nan'))]:
            rows = deepcopy(self.rows)
            target = rows[0] if field in rows[0] else rows[0]['calls'][-1]
            target[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                check(rows)


if __name__ == '__main__':
    unittest.main()
