"""One full-size run, phased as the core's bench (market, liabilities, opening receipts, the
run, the read-back), with the attribution's instrumentation.  One JSON line on stdout.

usage: python full_run.py DIR PACKAGE RUNS MODE [--T T] [--label L]
  DIR      an export folder (W1: bench/w1_build.py; trial: bench/perf_trial.py build; sizes:
           sizes.py build)
  PACKAGE  core_model (exported, pure Python) or core_model_cy (the one compiled model with
           DIR's inputs bound)
  RUNS     run ids, comma-separated, run one after the other on path 0 in one process
           (e.g. 0; 2; 15,16 = the Bermuda trial proxy: run 16 after run 15)
  MODE     plain  -- no instrumentation (the measured time)
           gc     -- plain + seconds in the cyclic garbage collector per phase
           lib    -- library functions wrapped (calls, exclusive seconds, items)
           cells  -- lib + every Cell formula of the exported package (evaluations, own s)
           calls  -- cells + every Cell call counted (cache hits included)
"""
import json
import sys
import time

import _paths  # noqa: F401
import numpy as np

import gc

import instr
import runlib as RL

GC = dict(s=0.0, n=[0, 0, 0], t0=0.0)


def _gc_cb(phase, info):
    """mode 'gc': seconds spent in the cyclic garbage collector, collections by generation."""
    if phase == 'start':
        GC['t0'] = time.perf_counter()
    else:
        GC['s'] += time.perf_counter() - GC['t0']
        GC['n'][info['generation']] += 1
from model import export


def rss_mb():
    return RL.rss_mb()


def snap():
    d = {k: (r.n, r.excl, r.items, r.x, list(r.fam)) for k, r in instr.REC.items()}
    d['__bookkeeping__'] = (1, instr.OVER[0], 0, 0, [0] * len(instr.FAMILIES))
    return d


def diff(a, b):
    out = {}
    for k, v in b.items():
        u = a.get(k, (0, 0.0, 0, 0, [0] * len(instr.FAMILIES)))
        if k == '__bookkeeping__':
            out[k] = dict(calls=0, excl_s=v[1] - u[1], items=0, x=0)
            continue
        if v[0] - u[0]:
            d = dict(calls=v[0] - u[0], excl_s=v[1] - u[1], items=v[2] - u[2], x=v[3] - u[3])
            fam = [x - y for x, y in zip(v[4], u[4])]
            if any(fam):
                d['items_by_family'] = dict(zip(instr.FAMILIES, fam))
            out[k] = d
    return out


def phased(m, s, r, T, mode, first, later=False):
    P = m.Path[s]
    L = P.Liabilities
    R = P.Run[r]
    ph, recs = {}, {}

    gcs = ph.setdefault('gc', {}) if mode == 'gc' else None

    def step(name, fn):
        # several runs in one process: the phase names its run (raw records are binned by it)
        instr.PHASE[0] = name if first and not later else f'{r}:{name}'
        s0 = snap() if mode not in ('plain', 'gc') else None
        g0 = (GC['s'], list(GC['n']))
        t0 = time.perf_counter()
        fn()
        ph[name] = time.perf_counter() - t0
        if gcs is not None:
            gcs[name] = dict(s=GC['s'] - g0[0], collections=[a - b for a, b in zip(GC['n'], g0[1])])
        if mode not in ('plain', 'gc'):
            recs[name] = diff(s0, snap())

    def market():
        P.scen_path()
        P.fixings()
        for a in range(T + 1):
            P.Market[a, -1].context()

    lp = dict(actual=0.0, value=0.0, sensitivities=0.0, expected_flows=0.0)
    ph['liab_parts'] = lp

    def liab():
        pc = time.perf_counter
        t0 = pc()
        if hasattr(L, 'actual_sums'):
            L.actual_sums()
        lp['actual'] += pc() - t0
        for v in [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]:
            t0 = pc()
            L.value(v, -1)
            t1 = pc()
            L.sensitivities(v)
            t2 = pc()
            L.expected_flows(v)
            t3 = pc()
            lp['value'] += t1 - t0
            lp['sensitivities'] += t2 - t1
            lp['expected_flows'] += t3 - t2

    def opening():
        if 0 in R.opening()['q'] and R.shared(0):
            P.opening_R()

    def run():
        for t in range(R.v0(), R.last() + 1):
            R.cash(t)
            R.coll(t)

    rows = []

    def report():
        rows.extend(R.month_row(t) for t in range(R.v0(), R.last() + 1))

    step('market', market)
    step('liabilities', liab)
    step('opening_R', opening)
    step('run', run)
    step('report', report)
    return ph, recs, rows, R


def structure(m, s, R, rows, T):
    """What the model's structure says will execute (read after the counters are dumped)."""
    P = m.Path[s]
    v0, last = R.v0(), R.last()
    months = list(range(v0, last + 1))
    dec = [t for t in months if R.is_decision(t)]
    cohorts = [len(R.qty(t)) for t in months]
    held_before = [len(R.qty(t - 1)) for t in months]
    live = [x['live_packages'] for x in rows]
    pk_by_cohort = []
    for t in months:
        q = R.qty(t - 1)
        pk_by_cohort.append(int(sum(len(v) for v in q.values())))
    out = dict(months=len(months), v0=v0, last=last, decisions=dec,
               cohorts_after=cohorts, cohorts_before=held_before, live_packages=live,
               packages_held_before=pk_by_cohort,
               closes=len([t for t in range(-1, T - 1) if (t + 1) % 12 == 0]),
               opening_npkg=int(P.opening_book().npkg))
    try:
        out['offered'] = [int(R.decision(t)['n_offered']) for t in dec]
        out['bought_rows'] = [int(len(R.decision(t)['units'])) if R.decision(t)['book'] else 0
                              for t in dec]
    except Exception as e:
        out['decision_read_error'] = repr(e)
    # the cohorts held before (qty(t - 1)) and after (qty(t)) each month, by id; which are
    # shared (the opening book: its valuations are Path Cells, once per path); which have
    # derivative legs; the stresses revalued at a decision; the months valued in full
    try:
        out['ids_before'] = [sorted(int(d) for d in R.qty(t - 1)) for t in months]
        out['ids_after'] = [sorted(int(d) for d in R.qty(t)) for t in months]
        ids = sorted(set(d for x in out['ids_before'] + out['ids_after'] for d in x))
        out['shared_ids'] = [d for d in ids if R.shared(d)]
        out['deriv_ids'] = []
        out['flow_ids'] = []
        for d in ids:
            b = R.cohort(d)
            if getattr(b, 'kind', 'legs') == 'flows':
                out['flow_ids'].append(d)
                continue
            dv = b.deriv_view()
            if dv is not None and dv.nleg:
                out['deriv_ids'].append(d)
        out['valued'] = [t for t in months if R.valued(t)]
        out['stresses'] = len(R.param('stresses'))
        out['risk_columns'] = int(P.risk_plan().nj)
    except Exception as e:
        out['ids_error'] = repr(e)[:300]
    try:
        mp = m.Data.model_point_table() if hasattr(m, 'Data') else None
        out['policies'] = int(len(mp)) if mp is not None else None
    except Exception as e:
        out['policies_error'] = repr(e)
    return out


def main():
    a = sys.argv
    folder, pkg, runs, mode = a[1], a[2], [int(x) for x in a[3].split(',')], a[4]
    label = a[a.index('--label') + 1] if '--label' in a else ''
    if mode == 'gc':
        gc.callbacks.append(_gc_cb)
    elif mode != 'plain':
        RL.instrument  # runlib's wrappers are NOT used: instr wraps the same functions
        instr.library(raw=True)
    t0 = time.perf_counter()
    m = export.load(folder, pkg)
    load_s = time.perf_counter() - t0
    ncells = 0
    if mode in ('cells', 'calls'):
        if pkg.endswith('_cy'):
            raise SystemExit('Cell counters need the exported package')
        ncells = instr.cells(pkg, calls=(mode == 'calls'))
    T = int(m.Path.horizon)
    if '--T' in a:
        T = int(a[a.index('--T') + 1])
    res = dict(folder=folder, pkg=pkg, runs=runs, mode=mode, label=label, T=T, load_s=load_s,
               cells_wrapped=ncells, per_run={})
    t_all = time.perf_counter()
    last = None
    for r in runs:
        tr = time.perf_counter()
        ph, recs, rows, R = phased(m, 0, r, T, mode, r == runs[0], later=len(runs) > 1)
        ph['total'] = sum(v for k, v in ph.items() if isinstance(v, float))
        res['per_run'][r] = dict(phases=ph, phase_records=recs, wall_s=time.perf_counter() - tr)
        last = (r, rows, R)
    res['wall_s'] = time.perf_counter() - t_all
    if mode not in ('plain', 'gc'):
        res['instr'] = instr.dump()
    res['gc_threshold'] = list(gc.get_threshold())
    res['peak_rss_mb'] = RL.peak_rss_mb()
    for r in runs:
        R = m.Path[0].Run[r]
        rows = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
        res['per_run'][r]['structure'] = structure(m, 0, R, rows, T)
        res['per_run'][r]['value_end'] = float(rows[-1]['value'])
        res['per_run'][r]['cash_end'] = [float(x) for x in R.cash(R.last())]
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
