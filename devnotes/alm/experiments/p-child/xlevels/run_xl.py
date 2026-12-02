"""X-LEVELS driver.  One fresh process per invocation; JSON to --out (or stdout).

    run_xl.py solve --layout L2 --runtime live|export|compiled --case cert_kink --method 0|1|2|3
                    [--monitor] [--emulate-release] [--inspect] [--dates 0,1,2]

Layouts (see xlmodel.py): L1 sibling (driver loops k over the in-model Cell PathD[k].solve),
L2 child Space, L3 Cells argument, L4 nested collect (sibling), V3 three levels.
Method 3 is the forced sweep of 40 trials per path.  ``--monitor`` samples RSS and the tracked
kernel arrays after every trial, from inside the model (xlmon.wrap).  ``--emulate-release``
(an EMULATION of a platform feature through private attributes, not something a user can
write today): L1 -- after each path's answer is computed, drop the cached values of that
PathD[k] item's zero-argument Cells and the TrialD collect results of k without touching
dependents or the dependency graph; L2/V3 -- release each Trial[b] item of the temporary path
item as soon as its residual is read (xlmon.release_child).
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

import xlbuild        # noqa: E402
import sbadata        # noqa: E402
import sbakernels as kern   # noqa: E402
import xlmon          # noqa: E402
import xlmodel        # noqa: E402

PATH_CELLS = ('short_rate', 'cash_growth', 'borrow_growth', 'unit_economics', 'unit_receipts',
              'unit_values', 'unit_pvtau', 'liab', 'deflator', 'pv_liab', 'hi')


def rss_peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024


def emulate_release(m, k):
    """EMULATION of 'release without invalidation' on PathD[k] (and of per-key release of the
    TrialD collect results of k).  Private attributes; not a user-level operation."""
    item = m.PathD[k]
    if hasattr(item, '_impl'):                               # live
        for name in PATH_CELLS:
            item.cells[name]._impl.data.clear()              # value gone; graph node and edges kept
        runner = m.TrialD._impl.collect_runner
        for key in [key for key in runner.data if key[0] == k]:
            del runner.data[key]                             # graph node kept (emulation)
    else:                                                    # export / compiled
        for name in PATH_CELLS:
            setattr(item, '_v_' + name, None)
            setattr(item, '_has_' + name, False)
        cache = m.TrialD._mx_collect_cache
        for key in [key for key in cache if isinstance(key, tuple) and key and key[0] == k]:
            del cache[key]


def summarize_log(log):
    rows = [(t, round(rss / 2**20, 1), n, round(b / 2**20, 1)) for t, _, rss, n, b in log]
    return rows


def cmd_solve(a, m, strat):
    out = {}
    gc.collect()
    out['rss_after_load'] = xlmon.rss_now()
    if a.monitor:
        kern.TRACK = True
        kern.reset_tracking()
        xlmon.ON = True
        xlmon.LOG.clear()
        xlmon.T0[0] = time.perf_counter()
    if a.emulate_release and a.layout in ('L2', 'V3'):
        xlmon.RELEASE = True        # EMULATION: each trial item released after its residual
    t0 = time.perf_counter()
    paths = []
    if a.layout == 'L1':
        for k in range(len(sbadata.SHIFTS)):
            x, lo, nfev = m.PathD[k].solve(strat, a.method)
            xlmon.note('path_done')
            paths.append({'k': k, 'x': x, 'lo': lo, 'nfev': nfev})
            if a.emulate_release:
                emulate_release(m, k)
                xlmon.note('released')
    elif a.layout in ('V3', 'V5'):
        res = (m.Val if a.layout == 'V3' else m.ValK).collect(strat, a.method).individual
        for v, r in sorted(res.items()):
            paths.append({'v': v, 'worst': r.worst, 'reqs': list(r.reqs)})
    else:
        space = {'L2': 'Path', 'L3': 'PathC', 'L4': 'PathN', 'L5': 'PathK'}[a.layout]
        res = getattr(m, space).collect(strat, a.method).individual
        for k, r in sorted(res.items()):
            paths.append({'k': k, 'x': r.x, 'lo': r.lo, 'nfev': r.nfev})
    out['total_s'] = time.perf_counter() - t0
    out['paths'] = paths
    out['trials'] = sum(p.get('nfev', 0) for p in paths)
    xlmon.ON = False
    gc.collect()
    out['peak_rss'] = rss_peak()
    out['rss_end'] = xlmon.rss_now()
    out['alive_end'] = kern.alive()
    out['retained'] = xlmodel.retained(m)
    if a.monitor:
        out['monitor'] = summarize_log(xlmon.LOG)
    if a.inspect:
        out['inspect'] = inspect(a, m, strat, paths)
    return out


def inspect(a, m, strat, paths):
    """After the solve: open path 0 and its trial at the answer directly, see what it retains."""
    gc.collect()
    r0 = xlmon.rss_now()
    n0 = kern.alive()
    t = time.perf_counter()
    x = paths[0]['x'] if 'x' in paths[0] else paths[0]['reqs'][0]
    rec = {}
    if a.layout == 'L1':
        item = m.TrialD[0, x, strat, 0]
        rec['min_liq'] = item.min_liq()
        rec['cash_12'] = item.cash(12)
        rec['one_trial_seconds'] = time.perf_counter() - t
        gc.collect()
        rec['arrays_after_one_trial'] = kern.alive()
    elif a.layout in ('L2', 'V3'):
        if a.layout == 'L2':
            p = m.Path[0, strat, a.method]
        else:
            p = m.Val[0, strat, a.method].Path[0]
        tr = p.Trial[x]
        rec['min_liq'] = tr.min_liq()
        rec['cash_12'] = tr.cash(12)
        rec['one_trial_seconds'] = time.perf_counter() - t
        gc.collect()
        rec['arrays_after_one_trial'] = kern.alive()
        rec['rss_delta_one_trial_MB'] = (xlmon.rss_now() - r0) / 2**20
        rec['solve_again'] = list(p.solve())       # re-runs the whole solve in the durable item
    rec['seconds'] = time.perf_counter() - t
    gc.collect()
    rec['rss_delta_MB'] = (xlmon.rss_now() - r0) / 2**20
    n1 = kern.alive()
    rec['arrays_alive_before'] = n0
    rec['arrays_alive_after'] = n1
    rec['retained_after'] = xlmodel.retained(m)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('solve',))
    ap.add_argument('--layout', default='L2')
    ap.add_argument('--runtime', default='live')
    ap.add_argument('--case', default='cert_kink')
    ap.add_argument('--n-bonds', type=int, default=5000)
    ap.add_argument('--method', type=int, default=0)
    ap.add_argument('--sweep', type=int, default=40)
    ap.add_argument('--dates', default='0')
    ap.add_argument('--monitor', action='store_true')
    ap.add_argument('--emulate-release', action='store_true')
    ap.add_argument('--inspect', action='store_true')
    ap.add_argument('--workers', type=int, default=0)
    ap.add_argument('--locked', default='')
    ap.add_argument('--out')
    a = ap.parse_args()
    strat, params = xlbuild.case_params(a.case, a.n_bonds)
    layouts = {'L1': ('L1',), 'L2': ('L2',), 'L3': ('L3',), 'L4': ('L1', 'L4'),
               'V3': ('V3',), 'L5': ('L5',), 'V5': ('V5',)}[a.layout]
    kw = xlbuild.model_kw(params, layouts, sweep=a.sweep,
                          dates=tuple(int(x) for x in a.dates.split(',')))
    if a.monitor:
        kern.TRACK = True
    locked = tuple(x for x in a.locked.split(',') if x)
    t = time.perf_counter()
    m = xlbuild.load(a.runtime, kw, locked=locked)
    load_s = time.perf_counter() - t
    if a.workers:
        m._mx_collect_workers = a.workers
    meta = {'argv': sys.argv[1:], 'python': sys.version.split()[0],
            'gil': getattr(sys, '_is_gil_enabled', lambda: True)(), 'load_s': load_s,
            'loadavg_start': os.getloadavg(), 'affinity': sorted(os.sched_getaffinity(0)),
            'strategy': strat}
    res = cmd_solve(a, m, strat)
    meta['loadavg_end'] = os.getloadavg()
    s = json.dumps({'meta': meta, 'result': res}, indent=1, default=float)
    if a.out:
        with open(a.out, 'w') as f:
            f.write(s)
    print(s if not a.out else 'wrote ' + a.out)


if __name__ == '__main__':
    main()
