"""Drivers of the X-SBA measurements.  Each invocation is one fresh process; JSON to stdout or --out.

    run_sba.py solve     --runtime live|export|compiled --case C --n-bonds N --method 0|1|2 [--paths 0,1]
    run_sba.py trialtime --runtime R --case C --n-bonds N --repeats 9
    run_sba.py grid      --runtime R --case C --n-bonds N          # H5/H6 residual and predicate grids
    run_sba.py memory    --runtime R --case C --n-bonds N --mode M --trials n [--paths ...]

Methods: 0 bisection on the no-borrowing predicate (least_feasible), 1 Brent on min_liq,
2 Brent on the deflated residual min_dliq.  Memory modes: collect, collect+del, direct,
direct+del, lockstep, handle, handle+clear.
"""
import argparse
import gc
import json
import os
import resource
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np          # noqa: E402

import build                # noqa: E402
import sbadata              # noqa: E402
import sbakernels as kern   # noqa: E402
import solverlib            # noqa: E402

RSS_GUARD = 5.0e9           # abort a memory run above this RSS (shared machine)


def rss_now():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')


def rss_peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024


def load_avg():
    return os.getloadavg()


def prep_path(m, k):
    """Shared, funding-independent work of path k (unit economics, liabilities, bracket)."""
    p = m.Path[k]
    p.unit_receipts(), p.unit_values(), p.liab(), p.cash_growth(), p.borrow_growth()
    p.deflator()
    return p.hi()


def counting(fn):
    calls = []

    def wrapped(b):
        t = time.perf_counter()
        v = fn(b)
        calls.append(time.perf_counter() - t)
        return v
    return wrapped, calls


# --------------------------------------------------------------------------- solve

def solve_lockstep(a, m, strat):
    """Bisection on all paths at once: one Trial2.collect(bvec, strat) per iteration, over k."""
    K = len(sbadata.SHIFTS)
    t0 = time.perf_counter()
    his = [prep_path(m, k) for k in range(K)]
    t1 = time.perf_counter()
    lo, hi = [0.0] * K, list(his)
    calls = 0
    r = m.Trial2.collect(tuple(hi), strat).individual
    calls += 1
    assert all(r[k].min_liq >= 0 for k in range(K)), 'hi infeasible'
    r = m.Trial2.collect(tuple(lo), strat).individual
    calls += 1
    assert all(r[k].min_liq < 0 for k in range(K)), 'lo feasible'
    while any(h - l > a.rtol * h for l, h in zip(lo, hi)):
        mid = tuple(l + 0.5 * (h - l) if h - l > a.rtol * h else h for l, h in zip(lo, hi))
        r = m.Trial2.collect(mid, strat).individual
        calls += 1
        for k in range(K):
            if mid[k] == hi[k]:
                continue                       # converged path: re-evaluated, not used
            if r[k].min_liq >= 0.0:
                hi[k] = mid[k]
            else:
                lo[k] = mid[k]
    t2 = time.perf_counter()
    return {'lockstep': True, 'collect_calls': calls, 'items_evaluated': calls * K,
            'paths': [{'k': k, 'x': hi[k], 'lo': lo[k]} for k in range(K)],
            'prep_s': t1 - t0, 'solve_s': t2 - t1, 'total_s': t2 - t0}


def cmd_solve(a, m, strat, params):
    if a.lockstep:
        return solve_lockstep(a, m, strat)
    out = {'paths': []}
    t_all = time.perf_counter()
    t = time.perf_counter()
    m.Data.book(), m.Data.v0(), m.Data.order(), m.Data.base_rate()
    out['data_prep_s'] = time.perf_counter() - t
    for k in a.paths:
        t0 = time.perf_counter()
        hi = prep_path(m, k)
        t1 = time.perf_counter()
        if a.in_model:
            r = m.Path[k].solve(strat, a.method)
            trial_times = None
        else:
            trial = m.Trial
            if a.method == 0:
                f, trial_times = counting(lambda b: trial.collect(k, b, strat).sum.min_liq >= 0.0)
                r = solverlib.least_feasible(f, 0.0, hi, rtol=a.rtol)
            else:
                name = 'min_liq' if a.method == 1 else 'min_dliq'
                f, trial_times = counting(
                    lambda b: getattr(trial.collect(k, b, strat).sum, name))
                r = solverlib.root(f, 0.0, hi, rtol=a.rtol)
        t2 = time.perf_counter()
        at = m.Trial.collect(k, r.x, strat).sum          # cached: the solver evaluated r.x
        rec = {'k': k, 'x': r.x, 'lo': r.lo, 'hi': r.hi, 'nfev': r.nfev,
               'x_min_liq': float(at.min_liq), 'x_min_cash': float(at.min_cash),
               'converged': r.converged, 'prep_s': t1 - t0, 'solve_s': t2 - t1,
               'history': [(float(x), float(v)) for x, v in r.history]}
        if trial_times:
            rec['trial_s'] = trial_times
        if a.del_paths:
            del m.Path[k]
            gc.collect()
        out['paths'].append(rec)
    out['total_s'] = time.perf_counter() - t_all
    out['prep_s'] = sum(p['prep_s'] for p in out['paths']) + out['data_prep_s']
    out['solve_s'] = sum(p['solve_s'] for p in out['paths'])
    out['trials'] = sum(p['nfev'] for p in out['paths'])
    return out


# --------------------------------------------------------------------------- trial time

def cmd_trialtime(a, m, strat, params):
    k = a.paths[0]
    m.Data.book(), m.Data.v0(), m.Data.order(), m.Data.base_rate()
    t = time.perf_counter()
    prep_path(m, k)
    prep = time.perf_counter() - t
    pv = m.Path[k].pv_liab()
    t = time.perf_counter()
    m.Trial.collect(k, 0.95 * pv, strat).sum.min_liq           # warm-up
    warm = time.perf_counter() - t
    times = []
    for j in range(a.repeats):
        b = pv * (0.9 + 0.01 * j)                                 # a new key every time
        t = time.perf_counter()
        m.Trial.collect(k, b, strat).sum.min_liq
        times.append(time.perf_counter() - t)
    # direct access (no collect) for comparison
    dtimes = []
    for j in range(min(a.repeats, 5)):
        b = pv * (0.8 + 0.01 * j)
        t = time.perf_counter()
        m.Trial[k, b, strat, 0].min_liq()
        dtimes.append(time.perf_counter() - t)
        del m.Trial[k, b, strat, 0]
    return {'k': k, 'path_prep_s': prep, 'warmup_s': warm, 'trial_s': times,
            'trial_min_s': min(times), 'trial_median_s': float(np.median(times)),
            'direct_trial_s': dtimes}


# --------------------------------------------------------------------------- grids

def cmd_grid(a, m, strat, params):
    """Per path: solve by bisection and by Brent; a coarse residual grid on [0, hi]; a fine
    predicate grid around the bisection answer (spacing = rtol); local residual linearity."""
    out = {'paths': []}
    for k in a.paths:
        hi = prep_path(m, k)
        ev = lambda b: m.Trial.collect(k, b, strat).sum
        bis = solverlib.least_feasible(lambda b: ev(b).min_liq >= 0.0, 0.0, hi, rtol=a.rtol)
        rec = {'k': k, 'hi': hi, 'bisect': {'x': bis.x, 'lo': bis.lo, 'nfev': bis.nfev}}
        for meth, name in ((1, 'min_liq'), (2, 'min_dliq')):
            try:
                r = solverlib.root(lambda b: getattr(ev(b), name), 0.0, hi, rtol=a.rtol)
                rec['brent_' + name] = {'x': r.x, 'lo': r.lo, 'nfev': r.nfev,
                                        'history': [(float(x), float(v)) for x, v in r.history]}
            except Exception as e:
                rec['brent_' + name] = {'error': repr(e)}
        x = bis.x
        coarse = np.linspace(0.0, hi, a.coarse)
        rec['coarse'] = [(float(b), float(ev(b).min_liq), float(ev(b).min_dliq),
                          float(ev(b).min_cash)) for b in coarse]
        near = x * (1.0 + np.linspace(-0.05, 0.05, 41))
        rec['near'] = [(float(b), float(ev(b).min_liq), float(ev(b).min_dliq)) for b in near]
        half = a.fine // 2
        fine = x * (1.0 + a.rtol * np.arange(-half, half + 1) * a.fine_step)
        feas = [bool(ev(b).min_liq >= 0.0) for b in fine]
        rec['fine'] = {'step_rel': a.rtol * a.fine_step, 'n': len(fine),
                       'switches': int(sum(1 for u, v in zip(feas, feas[1:]) if u != v)),
                       'least_feasible_grid': float(fine[feas.index(True)]) if True in feas else None,
                       'feasible_below_bisect': int(sum(1 for b, f in zip(fine, feas) if f and b < bis.lo)),
                       'infeasible_above_bisect': int(sum(1 for b, f in zip(fine, feas) if not f and b >= bis.x))}
        # wide fine grid (+-1%) to catch non-monotone pockets away from the answer
        wide = x * (1.0 + np.linspace(-0.01, 0.01, a.wide))
        wf = [bool(ev(b).min_liq >= 0.0) for b in wide]
        rec['wide'] = {'n': len(wide), 'switches': int(sum(1 for u, v in zip(wf, wf[1:]) if u != v)),
                       'least_feasible_grid': float(wide[wf.index(True)]) if True in wf else None}
        # local linearity: secant from two feasible points 1% and 2% above x, extrapolated
        g = {}
        for name in ('min_liq', 'min_dliq'):
            b1, b2 = 1.02 * x, 1.01 * x
            f1, f2 = getattr(ev(b1), name), getattr(ev(b2), name)
            xs = b2 - f2 * (b2 - b1) / (f2 - f1)
            fl, fr = getattr(ev(0.99 * x), name), getattr(ev(x), name)
            g[name] = {'secant_root_from_feasible_side': xs, 'rel_err_vs_bisect': (xs - x) / x,
                       'slope_right': (f1 - f2) / (b1 - b2), 'slope_left': (fr - fl) / (0.01 * x)}
        rec['linearity'] = g
        out['paths'].append(rec)
    return out


# --------------------------------------------------------------------------- warm start

def cmd_warm(a, m, strat, params):
    """Trials to a certified 1e-6 bracket when a prior estimate within +-1% is known (e.g. a
    neighbouring valuation point): Brent on min_dliq over [0.98, 1.02] x estimate, and secant
    from two trials at 1.01 / 1.02 x estimate followed by Brent on the remaining bracket."""
    ref = {p['k']: p['x'] for p in json.load(open(a.ref))['result']['paths']}
    out = {'paths': []}
    for k in a.paths:
        prep_path(m, k)
        x_true = ref[k]
        f = lambda b: m.Trial.collect(k, b, strat).sum.min_dliq
        rec = {'k': k, 'x_ref': x_true}
        for off in (0.99, 1.01):
            est = off * x_true
            r = solverlib.root(f, 0.98 * est, 1.02 * est, rtol=a.rtol)
            rec['brent_est%.2f' % off] = {'nfev': r.nfev, 'x': r.x,
                                          'rel_vs_ref': (r.x - x_true) / x_true}
        # secant from the feasible side, then a bracketed finish
        est = 1.01 * x_true
        b1, b2 = 1.02 * est, 1.01 * est
        f1, f2 = f(b1), f(b2)
        xs = b2 - f2 * (b2 - b1) / (f2 - f1)
        n = 2
        lo = xs * (1.0 - 1e-4)
        flo = f(lo)
        n += 1
        if flo < 0:
            r = solverlib.root(f, lo, b2, rtol=a.rtol, f_lo=flo, f_hi=f2)
            n += r.nfev
            rec['secant_then_brent'] = {'nfev': n, 'x': r.x, 'rel_vs_ref': (r.x - x_true) / x_true,
                                        'secant_rel_err': (xs - x_true) / x_true}
        else:
            rec['secant_then_brent'] = {'nfev': n, 'note': 'lo feasible', 'secant_rel_err': (xs - x_true) / x_true}
        out['paths'].append(rec)
    return out


# --------------------------------------------------------------------------- memory

def cmd_memory(a, m, strat, params):
    kern.TRACK = True
    kern.reset_tracking()
    gc.collect()
    base_rss = rss_now()
    fracs = list(np.linspace(0.9, 1.1, a.trials))
    out = {'mode': a.mode, 'trials_per_path': a.trials, 'rss_after_load': base_rss,
           'per_path': [], 'aborted': None}
    t0 = time.perf_counter()
    if a.mode == 'lockstep':
        for k in a.paths:
            prep_path(m, k)
        pvs = {k: m.Path[k].pv_liab() for k in range(len(sbadata.SHIFTS))}
        for f in fracs:
            bvec = tuple(f * pvs[k] for k in range(len(sbadata.SHIFTS)))
            m.Trial2.collect(bvec, strat)
            if rss_now() > RSS_GUARD:
                out['aborted'] = 'rss guard'
                break
        out['per_path'].append({'rss': rss_now(), 'alive': kern.alive()})
    else:
        for k in a.paths:
            if a.mode.startswith('handle'):
                ph = m.PathH
                if tuple(ph.sweep_fracs) != tuple(fracs):   # assigning a Reference clears
                    ph.sweep_fracs = tuple(fracs)           # (live) every PathH result
                v = ph.collect(k, strat).sum.value
                if a.mode == 'handle+clear':
                    if hasattr(m.TrialH, '_impl'):
                        m.TrialH.clear_items()
                    else:
                        m.TrialH._mx_collect_cache.clear()     # exports: private dict only
            else:
                pv = m.Path[k].pv_liab()
                prep_path(m, k)
                for f in fracs:
                    b = f * pv
                    if a.mode.startswith('collect'):
                        m.Trial.collect(k, b, strat).sum.min_liq
                    else:
                        m.Trial[k, b, strat, 0].min_liq()
                        if a.mode == 'direct+del':
                            del m.Trial[k, b, strat, 0]
                    if rss_now() > RSS_GUARD:
                        out['aborted'] = 'rss guard at path %d' % k
                        break
                if a.mode in ('collect+del', 'direct+del'):
                    del m.Path[k]
            if out['aborted']:
                break
            gc.collect()
            out['per_path'].append({'k': k, 'rss': rss_now(), 'alive': kern.alive()})
    out['run_s'] = time.perf_counter() - t0
    import sbamodel
    gc.collect()
    out['rss_end'] = rss_now()
    out['peak_rss'] = rss_peak()
    out['alive_end'] = kern.alive()
    out['retained'] = sbamodel.tracked_space_counts(m)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('solve', 'trialtime', 'grid', 'memory', 'warm'))
    ap.add_argument('--ref')
    ap.add_argument('--runtime', default='live')
    ap.add_argument('--case', default='cert_kink')
    ap.add_argument('--n-bonds', type=int, default=5000)
    ap.add_argument('--method', type=int, default=0)
    ap.add_argument('--rtol', type=float, default=1e-6)
    ap.add_argument('--paths', default='all')
    ap.add_argument('--in-model', action='store_true', help='solve via the Path.solve Cell')
    ap.add_argument('--del-paths', action='store_true')
    ap.add_argument('--lockstep', action='store_true')
    ap.add_argument('--repeats', type=int, default=9)
    ap.add_argument('--coarse', type=int, default=31)
    ap.add_argument('--fine', type=int, default=201)
    ap.add_argument('--fine-step', type=float, default=1.0)
    ap.add_argument('--wide', type=int, default=201)
    ap.add_argument('--mode', default='collect')
    ap.add_argument('--trials', type=int, default=5)
    ap.add_argument('--out')
    a = ap.parse_args()
    a.paths = (list(range(len(sbadata.SHIFTS))) if a.paths == 'all'
               else [int(x) for x in a.paths.split(',')])
    strat, params = build.case_params(a.case, a.n_bonds)
    if a.cmd == 'memory':
        kern.TRACK = True
    t = time.perf_counter()
    m = build.load(a.runtime, params)
    load_s = time.perf_counter() - t
    meta = {'cmd': a.cmd, 'runtime': a.runtime, 'case': a.case, 'strategy': strat,
            'params': params, 'n_bonds': a.n_bonds,
            'n_instruments': a.n_bonds + params.get('T', sbadata.PARAMS['T']),
            'months': sbadata.PARAMS['T'], 'python': sys.version.split()[0],
            'load_s': load_s, 'loadavg_start': load_avg(), 'argv': sys.argv[1:],
            'affinity': sorted(os.sched_getaffinity(0))}
    res = globals()['cmd_' + a.cmd](a, m, strat, params)
    meta['loadavg_end'] = load_avg()
    meta['peak_rss'] = rss_peak()
    out = {'meta': meta, 'result': res}
    s = json.dumps(out, indent=1, default=float)
    if a.out:
        with open(a.out, 'w') as f:
            f.write(s)
    else:
        print(s)


if __name__ == '__main__':
    main()
