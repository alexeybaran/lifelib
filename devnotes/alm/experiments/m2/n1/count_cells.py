"""Cell evaluations of one run: the cached values of every Cell of the item after run_months
(live modelx: each value is one formula evaluation; the compiled model evaluates the same).

usage: python count_cells.py FORM N [KIND]   -> results/cells_{FORM}_{N}.json
KIND live (default) or ex: the exported model, whose caches are dicts ``_v_<cell>``.
"""
import json, sys, time
import run_model as rm

form, n = sys.argv[1], int(sys.argv[2])
kind = sys.argv[3] if len(sys.argv) > 3 else 'live'
m, tb, _, _ = rm.load(form, kind, n)
s = m.Run[0]
t0 = time.perf_counter()
rm.nalm.run_months(s)
wall = time.perf_counter() - t0
if kind == 'live':
    counts = {name: len(c) for name, c in s.cells.items()}
else:
    slots = [k for c in type(s).__mro__ for k in getattr(c, '__slots__', ()) if k.startswith('_v_')]
    counts = {k[3:]: (len(getattr(s, k)) if isinstance(getattr(s, k, None), dict) else 1)
              for k in slots if hasattr(s, k)}
tot = sum(counts.values())
out = dict(form=form, n=n, kind=kind, run_s=wall, evaluations=tot, per_month=tot / 600,
           by_cell=dict(sorted(counts.items(), key=lambda x: -x[1])))
(rm.HERE / 'results' / f'cells_{form}_{n}.json').write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != 'by_cell'}), list(out['by_cell'].items())[:8])
