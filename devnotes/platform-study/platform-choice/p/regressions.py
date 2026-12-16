"""Reproduce the original and repaired P CPU boundaries in private scratch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

CASES = ('guard-2', 'guard-elif-2', 'threshold-2', 'threshold-2-alternate',
         'threshold-elif-2', 'threshold-elif-2-alternate', 'annual-2', 'annual-2-alternate')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(work, gold, case):
    files = work / 'artifacts'
    stats = json.loads((files / 'status.json').read_text())
    row = dict(status=stats['errors'], exit=int((work / 'status').read_text()),
               artifacts={f.name: sha(f) for f in files.iterdir()})
    if row['exit']:
        if not stats['errors']['flags'] or any((work / 'report').iterdir()):
            raise ValueError(row)
        return row
    if not stats['ok'] or stats['errors']['flags']:
        raise ValueError(stats)
    meta = json.loads((gold / (case+'.json')).read_text())
    row['output'] = {}
    with np.load(gold / (case+'.npz')) as ref:
        for field in ('ids', 'flags', 'discrete', 'values'):
            file = work / 'report' / (field+'.bin')
            row['output'][field] = sha(file)
            expected = ref[field]
            if file.stat().st_size != expected.nbytes:
                raise ValueError(field)
            actual = np.fromfile(file, expected.dtype).reshape(expected.shape)
            if field == 'values':
                bad = (~np.isfinite(actual) | ~np.isclose(actual, expected, atol=1e-6, rtol=1e-10)
                       | ((expected == 0) & (actual != 0)))
                row.update(errors=int(bad.sum()), ids=ref['ids'][bad.any(axis=(1, 2))].tolist(),
                           columns={k: int(v) for k, v in zip(meta['columns'], bad.sum(axis=(0, 2))) if v})
                if bad.any():
                    i, j, t = np.argwhere(bad)[0]
                    row.update(first=dict(id=int(ref['ids'][i]), field=meta['columns'][j], month=int(t),
                                          expected=expected[i,j,t], actual=actual[i,j,t]))
            else:
                np.testing.assert_array_equal(actual, expected)
    return row


def verify(home, root, collect):
    for phase in ('baseline', 'screen'):
        env = dict(os.environ, POC5_BOOKS=str(home / 'books'), P6_BASELINE='1' if phase == 'baseline' else '')
        for suffix in CASES:
            case = 'regression-' + suffix
            if phase == 'baseline' and suffix == 'threshold-2-alternate':
                continue  # First book failed with a nonzero worker flag.
            work = root / phase / 'P' / case / 'cpu'
            if not collect:
                work.mkdir(parents=True)
                with (work / 'stderr.log').open('w') as err:
                    code = subprocess.call([sys.executable, Path(__file__).with_name('run.py'),
                                            case, 'cpu', work/'report'], env=env, stderr=err)
                (work / 'status').write_text(str(code))
            row = inspect(work, home / 'gold', case.replace('-elif', ''))
            if case.endswith('-alternate') and row['artifacts']['pilot'] != prior['artifacts']['pilot']:
                raise ValueError('artifact changed')
            print(json.dumps(dict(phase=phase, case=case, **row)), flush=True)
            if phase == 'screen' and (row['exit'] or row['errors']):
                raise ValueError('repair unsuccessful')
            prior = row


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('home', type=Path)
    parser.add_argument('--collect', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(args.home, args.home if args.collect else Path(tmp), args.collect)
