"""N2: the simple-policy Bermuda solve end to end with trials as items of the compiled model.

usage:
  python solve.py run VARIANT N [--tag TAG] [--save]       one process, prints the breakdown
  python solve.py ref N                                     reference solve on f8's table host

The process first imports everything, loads the compiled model and the path's capture
(``PathData``; for N < 5000 the opening book is f6's stratified sample): "the path given".
Timed from there: path set-up (pools, contexts, receipts, the kernel's PathTab, References of the
model), the table fill, and the solve: ``frameworks/bermuda/solve.funding_solve`` with f10's
settings (xtol = max(1, 1e-9 b0), probe_min = 1e-9 b0, max_trials 8, verify (1e-3,)) or, with
variant flag ``fast``, the fewer-trials driver (``fewsolve``).  A trial is one new item of
``Run``; its summary (frameworks/bermuda/model.summarise as f3's ``trials.summarise``) is read
from Cells after its 600 months.

VARIANT: ``n1``  N1's form K build (``Run[r]``, amounts by index in the Reference ``amounts``);
         ``n2``  this worker's build (``Run[b]``, the amount is the item's parameter); options are
         read from the environment (see ``variants.py``).
"""
import hashlib, json, math, os, resource, sys, time
from pathlib import Path

import nenv  # noqa: F401
import numpy as np

HERE = Path(__file__).resolve().parent
_pc = time.perf_counter
F10_X = 545879.0668731803
F10_HIST = [json.loads(x) for x in (HERE.parent / 'p1' / 'f8' / 'results' / 'simple_seq.jsonl')
            .read_text().splitlines()][-1]['result']['history']


def summarise(path, b, cash_by_ccy, cash_rep, end_value, dot2):
    """frameworks/bermuda/model.summarise (f3 trials.summarise) from the Cells' month values.
    cash_by_ccy: [T][C] floats; cash_rep: [T] (= c @ fx of month t, NumPy's dot)."""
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


# ------------------------------------------------------------------ the path given, set-up

def load_given(n):
    """Untimed: the capture of run 0's path in memory (PathData, its pools pickle), the
    opening book (f6's sample for n < 5000).  Returns (path, spec, given_s)."""
    import pathdata
    import booksample
    t0 = _pc()
    path = pathdata.PathData(nenv.env.CAPTURE, 0)
    t1 = _pc()
    if n < 5000:
        booksample.apply(path, n)
    path._pools = path.cap.pools            # the struck pools: loaded from the capture
    path._pool_att = {}
    t2 = _pc()
    return path, path.cap.run_spec['spec'], dict(pathdata_s=t1 - t0, pools_load_s=t2 - t1)


def setup_n1(path, spec):
    """N1's path set-up (ref.setup after PathData + nalm.path_arrays), timed by part."""
    import universe
    import nalm
    from simple_run import st
    p = {}
    a = _pc(); S = st.strategy_object(path, spec); p['strategy'] = _pc() - a
    a = _pc(); [path.month_inputs(t, spec) for t in path.cap.months]; p['contexts'] = _pc() - a
    a = _pc()
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    universe.share_decisions(path)
    p['pools_attach'] = _pc() - a
    a = _pc(); refs, tb = nalm.path_arrays(path, spec, S); p['path_arrays'] = _pc() - a
    return refs, tb, p


# ------------------------------------------------------------------ trials

class N1Trials:
    """Trials on N1's build: item Run[r] with amounts[r] = b (r = 5, 6, ...)."""

    def __init__(self, m, refs, tb, path):
        import nalm
        self.amounts = np.zeros(256)
        nalm.attach(m, refs, tb, self.amounts)
        self.m, self.path, self.tb = m, path, tb
        from nkern import kbook
        self.dot2 = kbook.dot2
        self.r = 5
        self.recs = []

    def __call__(self, b):
        t0 = _pc()
        r = self.r
        self.r += 1
        self.m.Run.amounts[r] = b
        s = self.m.Run[r]
        t1 = _pc()
        T = 600
        v599 = s.value(599)          # the run (months in order through precedents)
        t2 = _pc()
        cbc = [(s.cash(0, t), s.cash(1, t)) for t in range(T)]
        crep = [s.cash_rep(t) for t in range(T)]
        sm = summarise(self.path, b, cbc, crep, v599, self.dot2)
        t3 = _pc()
        self.recs.append(dict(item_s=t1 - t0, run_s=t2 - t1, read_s=t3 - t2,
                              wall_s=t3 - t0, n_valued=self.tb.n_valued, **sm))
        return sm


class N2Trials:
    """Trials on N2's build: item Run[b]."""

    def __init__(self, m, path, tb):
        self.m, self.path, self.tb = m, path, tb
        from nkern import kbook
        self.dot2 = kbook.dot2
        self.recs = []

    def __call__(self, b):
        t0 = _pc()
        s = self.m.Run[float(b)]
        t1 = _pc()
        T = 600
        v599 = s.value(599)          # the run: one compiled call (months in order through
        t2 = _pc()                   # precedents)
        cbc = [(s.cash(0, t), s.cash(1, t)) for t in range(T)]
        crep = [s.cash_rep(t) for t in range(T)]
        sm = summarise(self.path, b, cbc, crep, v599, self.dot2)
        t3 = _pc()
        self.recs.append(dict(item_s=t1 - t0, run_s=t2 - t1, read_s=t3 - t2,
                              wall_s=t3 - t0, n_valued=self.tb.n_valued, **sm))
        return sm


def load_n2():
    import nhost
    nhost.load()
    build = Path(os.environ.get('N2_BUILD', '/root/alm_build/m2/n2/K2')) / 'cy'
    sys.path.insert(0, str(build))
    import NK2_nomx_cy
    return NK2_nomx_cy.mx_model


def run_n2(n, tag, save):
    """N2: K2 build, nalm2 set-up, the opening fill in NTHREADS threads (env N2_THREADS,
    default 4; 0: no fill, runs value lazily), f10's solver (env N2_SOLVER=f10) or the
    fewer-trials driver (N2_SOLVER=fast)."""
    import nalm2
    from simple_run import st
    sys.setrecursionlimit(100000)
    load = os.getloadavg()
    nth = int(os.environ.get('N2_THREADS', '4'))
    solver = os.environ.get('N2_SOLVER', 'f10')
    m = load_n2()
    F = fws()
    path, spec, given = load_given(n)
    S = st.strategy_object(path, spec)
    c0 = time.process_time()
    T0 = _pc()
    parts = {}
    refs, tb = nalm2.path_arrays(path, spec, S, parts=parts)
    a = _pc()
    nalm2.attach(m, refs, tb)
    parts['attach_refs'] = _pc() - a
    t_setup = _pc() - T0
    a = _pc()
    fill = nalm2.fill(tb, nth) if nth > 0 else (0, 0)
    t_fill = _pc() - a
    tr = N2Trials(m, path, tb)
    b0 = float(path.liab_value(-1))
    btol = 1e-9 * b0
    a = _pc()
    if solver == 'f10':
        res = F.funding_solve(lambda b: F.TrialSummary(**tr(b)), b0, xtol=max(1.0, btol),
                              probe_min=btol, max_trials=8, verify=(1e-3,))
    else:
        import fewsolve
        res = fewsolve.solve(lambda b: F.TrialSummary(**tr(b)), b0, F, solver)
    t_solve = _pc() - a
    total = _pc() - T0
    return finish(dict(variant='n2', n=n, tag=tag, nthreads=nth, solver=solver,
                       loadavg_start=load, affinity=sorted(os.sched_getaffinity(0)),
                       given=given, setup_parts=parts, setup_s=t_setup, fill_s=t_fill,
                       fill=list(fill), solve_s=t_solve, total_s=total,
                       cpu_s=time.process_time() - c0), res, tr.recs, save)


def switch(n, lo, hi, tol):
    """The predicate's switch inside (lo, hi) by bisection to tol (an offline check of where
    the least feasible amount lies; not part of any timed solve).  Saves results/switch_N.json."""
    import nalm2
    from simple_run import st
    sys.setrecursionlimit(100000)
    m = load_n2()
    F = fws()
    path, spec, _ = load_given(n)
    S = st.strategy_object(path, spec)
    refs, tb = nalm2.path_arrays(path, spec, S)
    nalm2.attach(m, refs, tb)
    nalm2.fill(tb, 4)
    tr = N2Trials(m, path, tb)
    r = F.funding_solve(lambda b: F.TrialSummary(**tr(b)), None, xtol=tol, lo=lo, hi=hi,
                        narrow=False, max_trials=200)
    d = r.as_dict()
    out = dict(n=n, lo_in=lo, hi_in=hi, tol=tol, x=d['x'], lo=d['lo'], status=d['status'],
               trials=d['trials'], history=d['history'],
               f10_x=F10_X, f10_x_minus_switch=F10_X - d['x'],
               rel=(F10_X - d['x']) / F10_X)
    (HERE / 'results' / f'switch_{n}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'history'}))


def fws():
    sys.path.insert(0, str(HERE.parent / 'p1' / 'f3'))
    import trials as T3
    return T3._fws()


def run_n1(n, tag, save):
    """Before: N1's form K build (c2), N1's set-up, f10's solver."""
    sys.setrecursionlimit(100000)
    load = os.getloadavg()
    build = Path(os.environ.get('N1_BUILD', '/root/alm_build/m2/n1/c2')) / 'K' / 'cy'
    import nhost
    nhost.load()
    sys.path.insert(0, str(build))
    import NK_nomx_cy
    m = NK_nomx_cy.mx_model
    F = fws()
    path, spec, given = load_given(n)
    c0 = time.process_time()
    T0 = _pc()
    refs, tb, parts = setup_n1(path, spec)
    tr = N1Trials(m, refs, tb, path)
    parts['attach'] = _pc() - T0 - sum(parts.values())
    t_setup = _pc() - T0
    b0 = float(path.liab_value(-1))
    btol = 1e-9 * b0
    a = _pc()
    res = F.funding_solve(lambda b: F.TrialSummary(**tr(b)), b0, xtol=max(1.0, btol),
                          probe_min=btol, max_trials=8, verify=(1e-3,))
    t_solve = _pc() - a
    total = _pc() - T0
    return finish(dict(variant='n1', n=n, tag=tag, loadavg_start=load, given=given,
                       setup_parts=parts, setup_s=t_setup, fill_s=0.0, solve_s=t_solve,
                       total_s=total, cpu_s=time.process_time() - c0), res, tr.recs, save)


def finish(out, res, recs, save):
    r = res.as_dict()
    out['x'] = r['x']
    out['x_minus_f10'] = r['x'] - F10_X
    out['status'] = r['status']
    out['n_trials'] = r['trials']
    out['history'] = r['history']
    out['trials'] = recs
    if out['n'] >= 5000:
        out['digests_equal_f10'] = [h[4] == g[4] and h[0] == g[0]
                                    for h, g in zip(r['history'], F10_HIST)]
    out['maxrss_mb'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    out['python'] = sys.version.split()[0] + ('t' if 'free-threading' in sys.version else '')
    out['gil_enabled'] = bool(getattr(sys, '_is_gil_enabled', lambda: True)())
    out['alm_native'] = os.environ.get('ALM_NATIVE')
    if save:
        with open(os.environ.get('SOLVE_OUT', HERE / 'results' / 'solve.jsonl'), 'a') as f:
            f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps(dict(variant=out['variant'], n=out['n'], tag=out['tag'], x=out['x'],
                          dx=out['x_minus_f10'], trials=out['n_trials'],
                          total=round(out['total_s'], 4), setup=round(out['setup_s'], 4),
                          fill=round(out['fill_s'], 4), solve=round(out['solve_s'], 4),
                          walls=[round(t['wall_s'], 4) for t in recs],
                          digests=out.get('digests_equal_f10'))))
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    save = '--save' in a
    tag = a[a.index('--tag') + 1] if '--tag' in a else ''
    if a[0] == 'run' and a[1] == 'n1':
        run_n1(int(a[2]), tag, save)
    elif a[0] == 'run' and a[1] == 'n2':
        run_n2(int(a[2]), tag, save)
    elif a[0] == 'switch':
        switch(int(a[1]), float(a[2]), float(a[3]), float(a[4]))
