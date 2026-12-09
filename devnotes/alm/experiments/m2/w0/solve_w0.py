import time
_T_ENTRY = time.time()
_P_ENTRY = time.perf_counter()
"""W0: the simple-policy Bermuda solve on the base model, trials as items Run[0, b].

usage:
  python solve_w0.py given N [--tag TAG] [--save]   the path given (N2's solve.py ``run n2``)
  python solve_w0.py fresh N [--tag TAG] [--save]   from a fresh process, path load included
Environment: W0_THREADS (opening fill threads, default 1; 0 = lazy), W0_PLAIN (1: plain order),
W0_BUILD (compiled model),
ALM_NATIVE, W0_T0 (fresh: the launcher's wall clock, ``date +%s.%N``, just before exec).

``given``: the process first imports everything, loads the compiled model, the capture's
PathData and its pools pickle (and, for N < 5000, applies f6's sample) -- untimed, recorded as
``given`` -- then times: the path item Path[0] (``w0path.make``: strategy, pools attach,
contexts, receipts, the source books, attributes, candidates, arrays, WTab, liability source),
the opening fill, and the solve -- f10's ``funding_solve`` (f3's ``trials._fws()``) with
xtol = max(1, 1e-9 b0), probe_min = 1e-9 b0, max_trials 8, verify (1e-3,), b0 the liability PV.
A trial is a new item Run[0, b], one compiled ``value(599)`` call, then a read of cash and
cash_rep for f3's ``summarise`` (n2/solve.py's copy).

``fresh``: every second from the launcher's clock to the solved amount, by named part:
interpreter start, imports (NumPy and the Milestone I core, modelx, the solver), the compiled
model, the kernel, the capture (PathData), the pools pickle, the sample, then as ``given``.
-> results/solve.jsonl (one line per process with --save)
"""
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import resource  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_pc = time.perf_counter
P = {}
a = _pc()
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import w0env  # noqa: E402
import numpy as np  # noqa: E402
P['import_core'] = _pc() - a           # NumPy, the Milestone I core (env.setup)
HERE = w0env.HERE
F10_X = 545879.0668731803
BUILD = Path(os.environ.get('W0_BUILD', '/root/alm_build/m2/w0/b_O3'))


def summarise(path, b, cash_by_ccy, cash_rep, end_value, dot2):
    """frameworks/bermuda/model.summarise (f3 trials.summarise) from the Cells' month values
    (n2/solve.py's copy)."""
    tol = 1e-9 * float(b)
    first_fail, peak, minliq, defl = -1, 0.0, math.inf, 1.0
    for t in range(len(cash_rep)):
        c = cash_by_ccy[t]
        f = path.fxv[t]
        rep = cash_rep[t]
        sf = dot2(max(0.0, -c[0]), max(0.0, -c[1]), float(f[0]), float(f[1]))
        peak = max(peak, sf)
        minliq = min(minliq, rep)
        if first_fail < 0 and sf > tol:
            first_fail = t
        defl = defl / float(path.acc[t][0])
    end_liab = 0.0
    feasible = first_fail < 0 and end_value >= end_liab - tol
    if first_fail < 0 and not feasible:
        first_fail = len(cash_rep)
    digest = hashlib.sha1(np.asarray(cash_rep, dtype=float).tobytes()).hexdigest()[:16]
    return dict(b=float(b), feasible=bool(feasible), first_fail=int(first_fail),
                peak_shortfall=float(peak), min_liquidity=float(minliq), end_value=end_value,
                end_liability=end_liab, residual=(end_value - end_liab) * defl,
                sale_months=0.0, digest=digest)


class Trials:
    def __init__(self, m, path, tb, dot2):
        self.m, self.path, self.tb, self.dot2 = m, path, tb, dot2
        self.recs = []

    def __call__(self, b):
        t0 = _pc()
        s = self.m.Run[0, float(b)]
        t1 = _pc()
        v599 = s.value(599)
        t2 = _pc()
        cbc = [(s.cash(0, t), s.cash(1, t)) for t in range(600)]
        crep = [s.cash_rep(t) for t in range(600)]
        sm = summarise(self.path, b, cbc, crep, v599, self.dot2)
        t3 = _pc()
        self.recs.append(dict(item_s=t1 - t0, run_s=t2 - t1, read_s=t3 - t2, wall_s=t3 - t0,
                              n_valued=self.tb.n_valued, **sm))
        return sm


def main(mode, n, tag, save):
    sys.setrecursionlimit(100000)
    load = os.getloadavg()
    a = _pc()
    import modelx  # noqa: F401
    P['import_modelx'] = _pc() - a
    a = _pc()
    sys.path.insert(0, str(HERE.parent / 'p1' / 'f3'))
    import trials as T3
    F = T3._fws()
    P['import_solver'] = _pc() - a
    a = _pc()
    import w0alm
    import w0path
    kr = w0path.kernel()
    kr.set_plain(int(os.environ.get('W0_PLAIN', '0')))
    from nkern import kbook
    P['kernel'] = _pc() - a
    a = _pc()
    sys.path.insert(0, str(BUILD / 'cy'))
    import W0_nomx_cy
    m = W0_nomx_cy.mx_model
    P['compiled_model'] = _pc() - a
    a = _pc()
    path = w0path.open_path(0, 5000)
    P['pathdata'] = _pc() - a
    a = _pc()
    path._pools = path.cap.pools
    path._pool_att = {}
    P['pools_load'] = _pc() - a
    a = _pc()
    if n < 5000:
        sys.path.insert(0, str(w0path.P1 / 'f6'))
        import booksample
        booksample.apply(path, n)
    P['sample'] = _pc() - a
    F10_HIST = [json.loads(x) for x in (HERE.parent / 'p1' / 'f8' / 'results' / 'simple_seq.jsonl')
                .read_text().splitlines()][-1]['result']['history']
    nth = int(os.environ.get('W0_THREADS', '1'))
    c0 = time.process_time()
    T0 = _pc()
    inputs = {0: dict(mode='simple', n=n, liab='cap', path=path)}
    w0alm.attach(m, inputs)
    Pi = m.Path[0]
    tb = Pi.tb
    b0 = float(Pi.liab_pv())
    t_setup = _pc() - T0
    a = _pc()
    nfill = w0path.fill(tb, nth) if nth > 0 else 0
    t_fill = _pc() - a
    tr = Trials(m, path, tb, kbook.dot2)
    btol = 1e-9 * b0
    a = _pc()
    res = F.funding_solve(lambda b: F.TrialSummary(**tr(b)), b0, xtol=max(1.0, btol),
                          probe_min=btol, max_trials=8, verify=(1e-3,))
    t_solve = _pc() - a
    total = _pc() - T0
    r = res.as_dict()
    out = dict(variant='w0', mode=mode, n=n, tag=tag, nthreads=nth, loadavg_start=load,
               affinity=sorted(os.sched_getaffinity(0)), plain=kr.plain(),
               setup_parts=dict(inputs[0]['parts']), setup_s=t_setup, fill_rows=nfill,
               fill_s=t_fill, fill_kernel_s=tb.fill_s, solve_s=t_solve, total_s=total,
               cpu_s=time.process_time() - c0, x=r['x'], x_minus_f10=r['x'] - F10_X,
               status=r['status'], n_trials=r['trials'], history=r['history'],
               trials=tr.recs)
    if mode == 'fresh':
        t0w = float(os.environ['W0_T0'])
        pre = dict(python_start=_T_ENTRY - t0w, **P)
        out['process_parts'] = pre
        out['process_total_s'] = (_T_ENTRY - t0w) + (_pc() - _P_ENTRY)
        out['before_setup_s'] = (_T_ENTRY - t0w) + (T0 - _P_ENTRY)
    else:
        out['given'] = dict(P)
    if n >= 5000:
        out['digests_equal_f10'] = [h[4] == g[4] and h[0] == g[0]
                                    for h, g in zip(r['history'], F10_HIST)]
    out['maxrss_mb'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    out['alm_native'] = os.environ.get('ALM_NATIVE')
    out['build'] = str(BUILD)
    if save:
        with open(os.environ.get('SOLVE_OUT', HERE / 'results' / 'solve.jsonl'), 'a') as f:
            f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps(dict(mode=mode, n=n, tag=tag, x=out['x'], dx=out['x_minus_f10'],
                          trials=out['n_trials'], total=round(total, 4),
                          process=round(out.get('process_total_s', 0.0), 4),
                          setup=round(t_setup, 4), fill=round(t_fill, 4),
                          solve=round(t_solve, 4), walls=[round(t['wall_s'], 4) for t in tr.recs],
                          digests=out.get('digests_equal_f10'))))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], int(a[1]), a[a.index('--tag') + 1] if '--tag' in a else '', '--save' in a)
