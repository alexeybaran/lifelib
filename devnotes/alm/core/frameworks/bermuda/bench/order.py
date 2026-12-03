"""Order independence and bit-identical trials at W1 size.

  python bench/order.py A.json B.json            # two solves of the nine paths (other order,
                                                 # other workers): x and histories compared
  python bench/order.py cold A.json DIR PKG PATH I   # trial I of PATH's history in A, run cold
                                                     # in a fresh process: summary compared
  python bench/order.py repeats F.jsonl ...      # repeated solves: position in the worker's
                                                 # queue vs identical history, per path
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _last(f):
    return [json.loads(ln) for ln in open(f) if ln.startswith('{')][-1]


def compare(fa, fb):
    a, b = _last(fa), _last(fb)
    out = []
    for s in a['per_path']:
        ra, rb = a['per_path'][s], b['per_path'][s]
        out.append(dict(path=s, x_bit_equal=ra['x'] == rb['x'], dx=abs(ra['x'] - rb['x']),
                        same_history=ra['history'] == rb['history'], trials=(ra['trials'], rb['trials'])))
    res = dict(a=fa, b=fb, bel_a=a['bel'], bel_b=b['bel'], bel_bit_equal=a['bel'] == b['bel'],
               all_x_bit_equal=all(r['x_bit_equal'] for r in out),
               all_same_history=all(r['same_history'] for r in out), rows=out)
    print(json.dumps(res))
    return res


def cold(fa, folder, pkg, path, i):
    a = _last(fa)
    h = a['per_path'][str(path)]['history'][int(i)]
    b, feas, resid, phase, digest = h
    p = subprocess.run([sys.executable, str(HERE / 'props.py'), 'trial', folder, pkg,
                        str(a['key']), str(path), repr(b)], capture_output=True, text=True)
    d = [json.loads(ln) for ln in p.stdout.splitlines() if ln.startswith('{')][-1]
    s = d['summary']
    res = dict(path=path, b=b, feasible_equal=s[1] == feas, residual_bit_equal=s[7] == resid,
               digest_equal=s[9] == digest, digest=digest, seconds=d['seconds'])
    print(json.dumps(res))
    return res


def repeats(files):
    """Across repeated solves (dynamic pool: a path is solved first in its worker in one run,
    after other paths in another): per path, its position in its worker's queue in each run
    and whether its trial history (b, feasible, residual, phase, digest) equals the first
    run's."""
    runs = [json.loads(ln) for f in files for ln in open(f) if ln.startswith('{')]
    first = runs[0]
    rows = {}
    for r in runs:
        info = r.get('workers_info') or []
        pos = {}
        for w in {i['worker'] for i in info}:
            q = sorted((i for i in info if i['worker'] == w and 'start' in i), key=lambda i: i['start'])
            for j, i in enumerate(q):
                pos[str(i['path'])] = j
        for s, v in r['per_path'].items():
            rows.setdefault(s, []).append(dict(position=pos.get(s), same_history=v['history'] ==
                                               first['per_path'][s]['history'], x=v['x']))
    out = dict(runs=len(runs), bel=[r['bel'] for r in runs],
               all_same=all(x['same_history'] for v in rows.values() for x in v),
               paths={s: v for s, v in sorted(rows.items())})
    print(json.dumps(out))
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'cold':
        cold(*sys.argv[2:7])
    elif sys.argv[1] == 'repeats':
        repeats(sys.argv[2:])
    else:
        compare(sys.argv[1], sys.argv[2])
