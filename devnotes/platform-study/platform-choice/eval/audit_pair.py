"""Recheck the raw 16-column MYGA CPU diagnostic independently of bench.py."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

STUDY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(STUDY / 'gpu-pilot/backends/runner'))
from run_platforms import Refs


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(folder, gold, label, index):
    valid = folder / label
    report = valid / ('build/cs/cpu/myga-transfer-benchmark' if label == 'cs' else 'report')
    timed = folder / index / label
    checked = json.loads((valid / 'checked.json').read_text())
    worker = json.loads((timed / 'stdout.log').read_text().splitlines()[-1])
    for key, value in checked['identity'].items():
        if worker[key].lower() != value:
            raise ValueError(f'{label} timing identity mismatch at {key}')
    with np.load(gold / 'myga-transfer.npz') as ref:
        for field in ('ids', 'flags', 'values'):
            path = report / (field + '.bin')
            expected = ref[field]
            data = np.fromfile(path, dtype=expected.dtype).reshape(expected.shape)
            if field == 'values':
                np.testing.assert_allclose(data, expected, rtol=1e-10, atol=1e-6, equal_nan=False)
                np.testing.assert_array_equal(data[expected == 0], 0.)
            else:
                np.testing.assert_array_equal(data, expected)
    count = worker.get('policies', worker.get('n'))
    if count != 11200 or worker['columns'] != 16 or worker['flags']:
        raise ValueError(worker)
    output = timed / 'totals.bin'
    if digest(output) != worker.get('output', worker.get('output_sha256')).lower():
        raise ValueError('timing digest mismatch')
    totals = np.fromfile(output, dtype='<f8').reshape(16, 495)
    # This trial is exactly 800 repetitions. Use extended precision and a
    # closed-form multiplier in addition to the launcher's cyclic accumulation.
    exact = expected.sum(axis=0, dtype=np.longdouble) * 800
    pilot = Refs.__new__(Refs)
    pilot.shipped = expected
    error = abs(exact - totals)
    if not np.isfinite(totals).all() or (error > pilot.totals_tol(count)).any():
        raise ValueError('aggregate mismatch')
    np.testing.assert_array_equal(totals[np.all(expected == 0, axis=0)], 0.)
    print(json.dumps(dict(route=label, pair=index, identity=checked['identity'],
                          shipped=digest(report / 'values.bin'), totals=digest(output),
                          max_error=float(error.max()), checked=totals.size,
                          status='verified arithmetic only')))


if __name__ == '__main__':
    for route in ('cs', 'jl'):
        audit(Path(sys.argv[1]), Path(sys.argv[2]), route, sys.argv[3] if len(sys.argv) > 3 else '0')
