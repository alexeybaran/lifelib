"""Compiled bit-equality: ValuationK (restart on and off) against per-shock Valuation items,
for every shock of every group, on a book, path, closes and policies given.

    python exact_check.py --build DIR --book BOOKDIR --s 1 --closes -1,11,23 --limit 50 --json OUT
"""
import argparse, json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import load  # noqa: E402
from xliab import model as _xm  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('--build'); p.add_argument('--book'); p.add_argument('--s', type=int, default=1)
p.add_argument('--closes', default='-1,11,23'); p.add_argument('--limit', type=int, default=0)
p.add_argument('--step', type=int, default=1); p.add_argument('--json')
a = p.parse_args()
m = load(a.build, a.book)
V, VK = m.Valuation, m.ValuationK
GROUPS = tuple(tuple(g) for g in VK.shock_groups)
m.Actual.collect(a.s)
ids = list(V.point_indices())[::a.step]
if a.limit:
    ids = ids[:a.limit]
closes = [int(c) for c in a.closes.split(',')]
t0 = time.time()
ref = {}
for v in closes:
    for i in ids:
        for sid in (-1,) + tuple(sorted({x for g in GROUPS for x in g})):
            ref[v, i, sid] = V[v, i, a.s, sid].liability_pv()
            del V[v, i, a.s, sid]
res = {}
for restart in (True, False):
    VK.restart = restart
    n = bad = 0
    worst = 0.0
    for v in closes:
        for i in ids:
            for g, shocks in enumerate(GROUPS):
                it = VK[v, i, a.s, g]
                for jpos, sid in [(-1, -1)] + list(enumerate(shocks)):
                    x = it.liability_pv(jpos)
                    n += 1
                    if x != ref[v, i, sid]:
                        bad += 1
                        worst = max(worst, abs(x - ref[v, i, sid]) / max(1.0, abs(ref[v, i, sid])))
                del it, VK[v, i, a.s, g]
    res[f'restart={restart}'] = {'values': n, 'not_bit_equal': bad, 'worst_rel': worst}
    print(f'restart={restart}: {n} values, {bad} not bit-equal (worst rel {worst:.2e})')
out = {'build': a.build, 'book': a.book, 's': a.s, 'closes': closes, 'policies': len(ids),
       'shocks': 1 + len({x for g in GROUPS for x in g}), 'results': res, 'seconds': time.time() - t0}
if a.json:
    Path(a.json).write_text(json.dumps(out, indent=1))
