"""Kernel-level W6 variants (no modelx): one valuation date, base + 5 key-rate views of the loans.

usage: python kbench.py KERNDIR N DATE [--threads T] [--repeats 7]
  views   six `project` calls (views -> loans -> months, what Kern.run does per view)
  multi   one `project_views` call (loans -> views -> months: state, default rate and fixed
          amortisation shared by the six views)
  multiT  `project_views` on T loan ranges in T threads (parallel on free-threaded Python)
Checks multi == views (rows, relative 1e-12) and prints one JSON line.
"""
import argparse
import json
import statistics
import sys
import threading
import time

ap = argparse.ArgumentParser()
ap.add_argument('kerndir')
ap.add_argument('n', type=int)
ap.add_argument('date', type=int)
ap.add_argument('--threads', type=int, default=4)
ap.add_argument('--repeats', type=int, default=7)
args = ap.parse_args()
sys.path.insert(0, args.kerndir)
import env  # noqa: E402,F401
import loankernel as K  # noqa: E402
import numpy as np  # noqa: E402
import absparams as P  # noqa: E402
import kerndrv as KD  # noqa: E402
import market as M  # noqa: E402
import pool as L  # noqa: E402

assert K.__file__.endswith('.so'), K.__file__
pool = L.make_pool(args.n)
s, d = 1, args.date
v = P.VDATES[d]
tab = M.view_table(s)
_, states = KD.run(K, pool, 0, KD.initial_state(pool), tab[0, 0], tab[0, 1], save_v=P.VDATES)
st = KD.state_at(states, d)
views = [M.local_view(d, sh) for sh in range(-1, P.N_KR)]
mr = np.ascontiguousarray(tab[views, 0])
ix = np.ascontiguousarray(tab[views, 1])
prm = KD.params()
attrs = [np.ascontiguousarray(pool[a]) for a in KD.ATTRS]
n = args.n


def run_views():
    return np.stack([KD.run(K, pool, v, st, mr[k], ix[k], prm=prm)[0] for k in range(6)])


def run_multi(r0=0, r1=n, out=None):
    out = np.zeros((6, 6, P.NW)) if out is None else out
    K.project_views(*attrs, v, *st, mr, ix, r0, r1, out, prm)
    return out


def run_threads():
    T = args.threads
    bounds = np.linspace(0, n, T + 1).astype(int)
    outs = [np.zeros((6, 6, P.NW)) for _ in range(T)]
    th = [threading.Thread(target=run_multi, args=(bounds[t], bounds[t + 1], outs[t])) for t in range(T)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    return sum(outs)


def timeit(f):
    f()
    ws = []
    for _ in range(args.repeats):
        t0 = time.perf_counter()
        f()
        ws.append(time.perf_counter() - t0)
    return min(ws), statistics.median(ws)


a, b, c = run_views(), run_multi(), run_threads()
err = float(max(np.abs(a - b).max(), np.abs(a - c).max()) / np.abs(a).max())
mat = np.minimum(pool['term'] - pool['age0'], P.N_MONTHS)
lm = 6 * int(np.maximum(mat - v, 0).sum())
rec = {'n': n, 'date': d, 'v': v, 'loan_months': lm, 'max_rel_diff': err,
       'gil': getattr(sys, '_is_gil_enabled', lambda: True)(), 'threads': args.threads}
for name, f in (('views', run_views), ('multi', run_multi), ('multiT', run_threads)):
    mn, md = timeit(f)
    rec[name + '_min'], rec[name + '_med'] = mn, md
    rec[name + '_ns_lm'] = 1e9 * mn / lm
rec['load'] = env.load()[0]
print(json.dumps(rec))
