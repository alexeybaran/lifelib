"""W14 correctness: each valuation of a batch is bit-equal to the same valuation alone in a fresh
process (x, status, solve history, every trial's digest of its cash flows).

usage: python compare_alone.py WL N [ID ...]     (default: every valuation of the batch)
-> results/alone_<WL>_<N>.json ; the raw batch and alone lines in results/alone_raw_<WL>_<N>.jsonl
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable


def run(wl, n, raw, only=None):
    cmd = [PY, str(HERE / 'batch_w14.py'), wl, str(n), '--save', '--tag', 'alone' if only else 'batch']
    if only:
        cmd += ['--only', only]
    env = dict(os.environ, OUT=str(raw))
    subprocess.run(cmd, check=True, env=env, stdout=subprocess.DEVNULL)
    with open(raw) as f:
        return json.loads(f.readlines()[-1])


def key(v):
    return dict(x_hex=v['x_hex'], status=v['status'], n_trials=v['n_trials'],
                history=v['history'], digests=[t['digest'] for t in v['trials']],
                v_start=v.get('v_start'))


def main(wl, n, ids):
    raw = HERE / 'results' / f'alone_raw_{wl}_{n}.jsonl'
    if raw.exists():
        raw.unlink()
    batch = run(wl, n, raw)
    bv = {v['id']: v for v in batch['valuations']}
    ids = ids or list(bv)
    rows = []
    for i in ids:
        al = run(wl, n, raw, i)
        av = {v['id']: v for v in al['valuations']}[i]
        same = key(av) == key(bv[i])
        rows.append(dict(id=i, equal=same, x_batch=bv[i]['x_hex'], x_alone=av['x_hex'],
                         status=av['status'], n_trials=av['n_trials']))
        print(i, 'EQUAL' if same else 'DIFFER', bv[i]['x'], av['x'], flush=True)
    out = dict(wl=wl, n=n, all_equal=all(r['equal'] for r in rows), rows=rows,
               env={k: os.environ.get(k) for k in ('W14_BUILD', 'W14_MAXTR', 'W14_GEN',
                                                     'MALLOC_MMAP_THRESHOLD_', 'W14_TRIM')})
    with open(HERE / 'results' / f'alone_{wl}_{n}.json', 'w') as f:
        json.dump(out, f, indent=1)
    print('all_equal', out['all_equal'])


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
