"""F2's tables from ``bench/f2_w1.sh``: trials per path before (close=0) and after (the
default), answers, seconds per trial, peak memory; the order / worker-count check.
usage: python bench/f2_table.py OUT"""
import json
import sys
from pathlib import Path


def _load(f):
    return [json.loads(ln) for ln in open(f) if ln.startswith('{')][-1]


def _busy(d):
    """Seconds per trial: the workers' summed path solve time over the trials."""
    ws = d.get('workers_info') or []
    return (sum(w['solve_s'] for w in ws) if ws else d['solve_s']) / max(1, d['trials_total'])


def main(out):
    out = Path(out)
    print('| inner | solver | path | required assets | status | trials | phases |')
    print('|---|---|---|---|---|---|---|')
    summ = []
    for name in ('exact', 'rule'):
        for tag, fn in (('before F2', f'w1_{name}_2_before.json'), ('after F2', f'w1_{name}_2.json')):
            f = out / fn
            if not f.exists():
                continue
            d = _load(f)
            for s, pname, x, st, n, xt in d['rows']:
                ph = d['per_path'][str(s)].get('phases')
                print(f'| {name} | {tag} | {s} {pname} | {x:,.4f} | {st} | {n} | {ph} |')
            rss = max((w['peak_rss_mb'] for w in d.get('workers_info') or []), default=0)
            summ.append((name, tag, d['trials_total'], _busy(d), d['solve_s'], rss))
    print('\n| inner | solver | trials | s / trial | wall, 2 workers (s) | max worker RSS (MB) |')
    print('|---|---|---|---|---|---|')
    for name, tag, n, spt, wall, rss in summ:
        print(f'| {name} | {tag} | {n} | {spt:.2f} | {wall:.1f} | {rss:,.0f} |')
    for name in ('exact', 'rule'):
        fa, fb = out / f'w1_{name}_2_before.json', out / f'w1_{name}_2.json'
        if fa.exists() and fb.exists():
            a, b = _load(fa), _load(fb)
            dx = max(abs(ra[2] - rb[2]) for ra, rb in zip(a['rows'], b['rows']))
            print(f'\n{name}: max |x after - x before| = {dx:.4f} (xtol {a["rows"][0][5]:.4f})')
    fa, fb = out / 'w1_exact_2.json', out / 'w1_exact_1_reversed.json'
    if fa.exists() and fb.exists():
        a, b = _load(fa), _load(fb)
        same_x = all(ra[2] == rb[2] for ra, rb in zip(a['rows'], b['rows']))
        same_h = all(a['per_path'][s]['history'] == b['per_path'][s]['history']
                     for s in a['per_path'])
        print(f'\nexact, 1 worker in the reversed order vs 2 workers: every x equal {same_x}, '
              f'every trial history equal {same_h}')


if __name__ == '__main__':
    main(sys.argv[1])
