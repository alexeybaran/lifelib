"""P-SCOPE demonstration on X-SBA's nine-path funding solve (live modelx).  One fresh process
per invocation; JSON to stdout or --out.

    run_demo.py memory --mode scoped|scoped-solve|e1|e1+del [--trials n] [--method 0|2]
    run_demo.py solve  --style scoped|e1+del [--method 0|2]      # time of the whole solve
    run_demo.py bench  [--repeats n]                             # seconds per trial, both styles

``scoped``: PathS.collect(strat) with n trials per path (the sweep of X-SBA's memory runs);
``scoped-solve``: PathS.collect(strat) running the solver in each path's item;
``e1`` / ``e1+del``: X-SBA's expression E1 (Trial.collect(k, b, strat) from the driver), without
and with ``del Path[k]`` after each path, on the same modelx build.
"""
import argparse
import gc
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np              # noqa: E402

import scoped_sba               # noqa: E402  (puts ../x-sba on sys.path)
import build as xbuild          # noqa: E402
import run_sba                  # noqa: E402
import sbadata                  # noqa: E402
import sbakernels as kern       # noqa: E402
import solverlib                # noqa: E402

K = len(sbadata.SHIFTS)


def meta(a):
    import modelx
    return {'argv': sys.argv[1:], 'python': sys.version.split()[0],
            'modelx': os.path.dirname(modelx.__file__), 'loadavg': os.getloadavg(),
            'affinity': sorted(os.sched_getaffinity(0))}


def cmd_memory(a, m, strat):
    kern.TRACK = True
    kern.reset_tracking()
    gc.collect()
    out = {'mode': a.mode, 'trials_per_path': a.trials, 'rss_after_load': run_sba.rss_now()}
    fracs = tuple(np.linspace(0.9, 1.1, a.trials))
    t0 = time.perf_counter()
    if a.mode.startswith('scoped'):
        if a.mode == 'scoped':
            m.PathS.sweep_fracs = fracs
        m.PathS.method = a.method
        r = m.PathS.collect(strat).individual
        out['answers'] = {k: dict(r[k]._fields) for k in r}
    else:
        for k in range(K):
            pv = m.Path[k].pv_liab()
            run_sba.prep_path(m, k)
            for f in fracs:
                m.Trial.collect(k, f * pv, strat).sum.min_liq
            if a.mode == 'e1+del':
                del m.Path[k]
    out['run_s'] = time.perf_counter() - t0
    gc.collect()
    out['rss_end'] = run_sba.rss_now()
    out['peak_rss'] = run_sba.rss_peak()
    out['alive_end'] = kern.alive()          # (count, bytes) of tracked kernel arrays
    out['retained'] = scoped_sba.retained(m)
    return out


def cmd_solve(a, m, strat):
    m.Data.book(), m.Data.v0(), m.Data.order(), m.Data.base_rate()
    t0 = time.perf_counter()
    if a.style == 'scoped':
        m.PathS.method = a.method
        r = m.PathS.collect(strat).individual
        paths = [{'k': k, 'x': r[k].x, 'lo': r[k].lo, 'nfev': r[k].nfev} for k in range(K)]
    else:
        paths = []
        for k in range(K):
            hi = run_sba.prep_path(m, k)
            if a.method == 0:
                r = solverlib.least_feasible(
                    lambda b: m.Trial.collect(k, b, strat).sum.min_liq >= 0.0, 0.0, hi,
                    rtol=a.rtol)
            else:
                r = solverlib.root(lambda b: m.Trial.collect(k, b, strat).sum.min_dliq, 0.0, hi,
                                   rtol=a.rtol)
            paths.append({'k': k, 'x': r.x, 'lo': r.lo, 'nfev': r.nfev})
            del m.Path[k]
    total = time.perf_counter() - t0
    return {'style': a.style, 'method': a.method, 'total_s': total, 'paths': paths,
            'trials': sum(p['nfev'] for p in paths), 'peak_rss': run_sba.rss_peak(),
            'retained': scoped_sba.retained(m)}


def cmd_bench(a, m, strat):
    """Seconds per trial on path 0: E1 (durable Path[0], Trial.collect(0, b)) and scoped
    (inside PathS's item, TrialS.collect(item, b)); the same fundings, interleaved runs."""
    k = 0
    m.Data.book(), m.Data.v0(), m.Data.order(), m.Data.base_rate()
    run_sba.prep_path(m, k)
    pv = m.Path[k].pv_liab()
    fracs = tuple(0.9 + 0.2 * j / a.repeats for j in range(a.repeats))
    m.PathS.n_paths = 1
    rounds = []
    for rnd in range(a.rounds):
        e1 = []
        for f in fracs:
            b = f * pv * (1 + 1e-9 * rnd)           # a new key every round
            t = time.perf_counter()
            m.Trial.collect(k, b, strat).sum.min_liq
            e1.append(time.perf_counter() - t)
        m.PathS.bench_fracs = tuple(f * (1 + 1e-9 * rnd) for f in fracs)   # clears PathS
        scoped = list(m.PathS.collect(strat).individual[k].bench)
        rounds.append({'e1': e1, 'scoped': scoped})
    e1 = [t for r in rounds for t in r['e1']]
    sc = [t for r in rounds for t in r['scoped']]
    return {'trials_per_style': len(e1), 'e1_min': min(e1), 'e1_median': float(np.median(e1)),
            'scoped_min': min(sc), 'scoped_median': float(np.median(sc)),
            'overhead_median_s': float(np.median(sc) - np.median(e1)), 'rounds': rounds}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('memory', 'solve', 'bench'))
    ap.add_argument('--mode', default='scoped')
    ap.add_argument('--style', default='scoped')
    ap.add_argument('--case', default='cert_kink')
    ap.add_argument('--n-bonds', type=int, default=5000)
    ap.add_argument('--trials', type=int, default=40)
    ap.add_argument('--method', type=int, default=0)
    ap.add_argument('--rtol', type=float, default=1e-6)
    ap.add_argument('--repeats', type=int, default=10)
    ap.add_argument('--rounds', type=int, default=3)
    ap.add_argument('--out')
    a = ap.parse_args()
    strat, params = xbuild.case_params(a.case, a.n_bonds)
    if a.cmd == 'memory':
        kern.TRACK = True
    m = scoped_sba.build_model(params, rtol=a.rtol)
    res = globals()['cmd_' + a.cmd](a, m, strat)
    out = {'meta': meta(a), 'result': res}
    out['meta']['loadavg_end'] = os.getloadavg()
    s = json.dumps(out, indent=1, default=float)
    if a.out:
        with open(a.out, 'w') as f:
            f.write(s)
    print(s if not a.out else s[:2000])


if __name__ == '__main__':
    main()
