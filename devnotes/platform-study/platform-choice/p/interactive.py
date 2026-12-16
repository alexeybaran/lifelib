"""Untimed independent checks of a resident P session."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def reference(case):
    gold = Path(sys.argv[1])
    row = json.loads((gold / (case+'.json')).read_text())
    return np.load(gold / (case+'.npz'))['values'][:, row['columns'].index('net_cf')], row['ids']


def check(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-6, equal_nan=False)
    if not np.isfinite(actual).all() or np.any((np.asarray(expected) == 0) & (np.asarray(actual) != 0)):
        raise ValueError('nonfinite or exact zero mismatch')


def session():
    return subprocess.Popen(sys.argv[2:] or [sys.executable, Path(__file__).with_name('resident.py')],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


baseline, ids = reference('amount2-2')
override, _ = reference('override-2')
i = ids.index(6)
start = baseline[i, 2]


def request(worker, op, expected, value=None, count=1):
    for _ in range(count):
        print(json.dumps(dict(op=op, value=value)), file=worker.stdin, flush=True)
        row = json.loads(worker.stdout.readline())
        if expected is None:
            if not row['error'] or 'net' in row:
                raise ValueError(row)
        else:
            if row['error'] or row['id'] != 6:
                raise ValueError(row)
            check(row['net'], expected)
    if op == 'series':
        check(row.pop('series'), baseline[i])
    if op == 'portfolio':
        observed, data = zip(*row.pop('rows'))
        if list(observed) != ids:
            raise ValueError('wrong ids')
        check(data, override)
        row.update(checked=override.size, digest=hashlib.sha256(np.array(data).tobytes()).hexdigest())
    print(json.dumps(dict(op=op, count=count, value=value, **row)), flush=True)
    return row


with session() as a, session() as b:
    try:
        request(a, 'query', start)
        request(a, 'query', start, count=1000)
        request(a, 'trace', start)
        request(a, 'series', start)
        request(a, 'assumption', override[i, 2], .0135)
        request(b, 'query', start)
        request(a, 'portfolio', override[i, 2])
        request(a, 'assumption', start, .0125)
        for k in range(15):
            rate = .01 + k * .00017
            target = start + (.02 - rate)*100000
            request(a, 'rate', target, rate)
            request(a, 'lag', start + 2000, k+5)
            request(a, 'lag', target, 2)
        request(a, 'rate', None, 'incompatible')
        request(a, 'query', target)
        request(b, 'query', start)
        request(a, 'rate', start, .02)
    finally:
        a.stdin.close()
        b.stdin.close()
