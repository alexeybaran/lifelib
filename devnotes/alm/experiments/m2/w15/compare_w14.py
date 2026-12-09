"""W15 against W14: every valuation of a W15 batch record equal to W14's batch record of the same
workload (``experiments/m2/w14/results/alone_raw_<WL>_<N>.jsonl``, tag ``batch``): x (hex),
status, trial count, solve history, every trial's digest of its cash flows, v_start.

usage: python compare_w14.py RECORDS.jsonl [TAG] [--out NAME]
  every line of RECORDS (or those with tag TAG) is compared; -> results/<NAME>.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
W14 = HERE.parent / 'w14' / 'results'


def key(v):
    return dict(x_hex=v['x_hex'], status=v['status'], n_trials=v['n_trials'],
                history=v['history'], digests=[t['digest'] for t in v['trials']],
                v_start=v.get('v_start'))


def reference(wl, n):
    with open(W14 / f'alone_raw_{wl}_{n}.jsonl') as f:
        rows = [json.loads(x) for x in f]
    bat = [r for r in rows if r['tag'] == 'batch'][-1]
    return {v['id']: v for v in bat['valuations']}


def compare(rec):
    ref = reference(rec['wl'], rec['n'])
    rows = []
    for v in rec['valuations']:
        r = ref.get(v['id'])
        if r is None:
            rows.append(dict(id=v['id'], equal=None))
            continue
        a, b = key(v), key(r)
        rows.append(dict(id=v['id'], equal=a == b,
                         differs=[k for k in a if a[k] != b[k]], x=v['x_hex'], x_w14=r['x_hex']))
    return rows


def main(path, tag=None, name=None):
    out = []
    with open(path) as f:
        for line in f:
            rec = json.loads(line)
            if tag and rec.get('tag') != tag:
                continue
            rows = compare(rec)
            ok = all(r['equal'] for r in rows if r['equal'] is not None)
            n_cmp = sum(r['equal'] is not None for r in rows)
            out.append(dict(wl=rec['wl'], n=rec['n'], tag=rec.get('tag'), warm=rec.get('warm'),
                            compared=n_cmp, all_equal=ok, rows=rows))
            print(rec['wl'], rec['n'], rec.get('tag'), 'compared', n_cmp,
                  'ALL EQUAL' if ok else 'DIFFER ' + str([r for r in rows if r['equal'] is False]))
    if name:
        (HERE / 'results' / f'{name}.json').write_text(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    nm = a[a.index('--out') + 1] if '--out' in a else None
    a = [x for i, x in enumerate(a) if x != '--out' and (i == 0 or a[i - 1] != '--out')]
    main(a[0], a[1] if len(a) > 1 else None, nm)
