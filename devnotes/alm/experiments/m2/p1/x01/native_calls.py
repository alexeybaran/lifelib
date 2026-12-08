"""X1 addition (owner question): how far are batched kernel calls needed if compiled code calls
kernels natively?  The same valuation (pv, pvc, pvd per unit of every package held, as
``assetlib.values``) on the cohorts W1 run 0 holds, at every STRIDE-th month, done:

  e1  ``assetlib.values`` per cohort-month, from Python (= an exported model's Cell)
  c1  the same Python-level entry per cohort-month, called from compiled code (caller.pyx)
  k1  the Milestone I kernel functions themselves (leg_value_risk + 3 x pkg_value_risk) per
      cohort-month from Python, arrays allocated before the clock (the entry's own cost = e1 - k1)
  p2  ``nlegkern.cohort_values`` per cohort-month, a Python call into the compiled kernel
  c2  the same, called natively (cimport, C call) from compiled code once per cohort-month
  p3  ``nlegkern.pkg_value`` per package-month, a Python call per instrument (scalar kernel)
  c3  the same, called natively from compiled code once per package-month

All variants are checked bit-equal to e1.  Contexts are warmed (per-day discount memo filled)
by one e1 pass before timing; each variant is the minimum of REPS passes in this process.
c2_cold / c3_cold: the same on fresh contexts (the memo filled during the pass): the shared
work a month's valuations do once, at any call granularity.

usage: /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python native_calls.py
       [--stride 10] [--reps 5] [--tag T]       (PYTHONPATH must include the nkern build dir)
Appends one JSON line to results/native_calls.jsonl.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402
env.setup()
sys.path.insert(0, '/root/alm_build/m2/a2/native')
import numpy as np  # noqa: E402
from almcore import assetlib  # noqa: E402
from almcore.assetlib.attach import _set_arrays  # noqa: E402
import pathdata  # noqa: E402
from nkern import nlegkern, caller  # noqa: E402

_pc = time.perf_counter


def pbook(att):
    sa = _set_arrays(att.book.a, att.codes)
    b = att.book
    return nlegkern.PBook(sa, b.pk_lo, b.pk_leg, b.pk_ratio, b.pk_cash_ratio, b.pk_deriv_ratio)


def workload(stride):
    path = pathdata.PathData(env.CAPTURE, 0)
    cap = path.cap
    months = list(cap.months)[::stride]
    att, pb = {}, {}
    items = []
    for t in months:
        held = cap.opening['q'] if t == cap.months[0] else cap.monthly[t - 1]['q']
        ctx = path.ctx(t)
        for d in held:
            if d not in att:
                att[d] = cap.attached(d)
                pb[d] = pbook(att[d])
            items.append((d, t, ctx))
    return path, att, pb, items


def best(f, reps):
    ts = []
    for _ in range(reps):
        t0 = _pc()
        r = f()
        ts.append(_pc() - t0)
    return min(ts), r


def main():
    a = sys.argv[1:]
    stride = int(a[a.index('--stride') + 1]) if '--stride' in a else 10
    reps = int(a[a.index('--reps') + 1]) if '--reps' in a else 5
    load = os.getloadavg()
    path, att, pb, items = workload(stride)
    A = [att[d] for d, t, c in items]
    B = [pb[d] for d, t, c in items]
    X = [c for d, t, c in items]
    n = np.array([b.npkg for b in B], np.int64)
    off = np.concatenate([[0], np.cumsum(n)[:-1]]).astype(np.int64)
    N = int(n.sum())
    K = len(items)
    legs = int(sum(b.nleg for b in B))
    ref = [assetlib.values(x_a, x) for x_a, x in zip(A, X)]          # warm the contexts
    rpv = np.concatenate([r.pv for r in ref])
    rpvc = np.concatenate([r.pvc for r in ref])
    rpvd = np.concatenate([r.pvd for r in ref])

    def e1():
        return [assetlib.values(x_a, x) for x_a, x in zip(A, X)]

    def c1():
        return caller.drive_entry(A, X, assetlib.values)

    outs = [(np.empty(k), np.empty(k), np.empty(k)) for k in n]
    from almcore.assetlib import legkern, risk
    sh = risk._empty_shocks()
    scr, iscr = risk._scratch(0)
    lvs = [(np.zeros(x_a.nleg), np.zeros((x_a.nleg, 1))) for x_a in A]
    kz = [np.zeros((k, 1)) for k in n]

    def k1():
        # the Milestone I kernel itself (legkern.leg_value_risk + 3 x pkg_value_risk), called
        # from Python per cohort-month with every array allocated before the clock
        lvr, pvr = legkern.leg_value_risk, legkern.pkg_value_risk
        for x_a, x, (lv, lk), o, kk in zip(A, X, lvs, outs, kz):
            lvr(x_a.kbook, x, sh, 0, x_a.nleg, False, lv, lk, scr, iscr)
            b = x_a.book
            for r, out in ((b.pk_ratio, o[0]), (b.pk_cash_ratio, o[1]), (b.pk_deriv_ratio, o[2])):
                pvr(b.pk_lo, b.pk_leg, r, x_a.kbook, x, sh, lv, lk, 0, b.npkg, False, out, kk,
                    scr, iscr)
        return outs

    def p2():
        cv = nlegkern.cohort_values
        for b, x, o in zip(B, X, outs):
            cv(b, x, o[0], o[1], o[2])
        return outs

    def c2():
        caller.drive_cohort(B, X, outs)
        return outs

    pv, pvc, pvd = np.empty(N), np.empty(N), np.empty(N)

    def p3():
        f = nlegkern.pkg_value
        i = 0
        for b, x in zip(B, X):
            for p in range(b.npkg):
                pv[i] = f(b, x, p)
                pvc[i] = b.o_pvc
                pvd[i] = b.o_pvd
                i += 1
        return pv, pvc, pvd

    def c3():
        caller.drive_pkg(B, X, pv, pvc, pvd, off)
        return pv, pvc, pvd

    def flat(o):
        if isinstance(o, tuple):
            return o
        if hasattr(o[0], 'pv'):
            return tuple(np.concatenate([getattr(r, k) for r in o]) for k in ('pv', 'pvc', 'pvd'))
        return tuple(np.concatenate([r[i] for r in o]) for i in range(3))

    res = dict(tag=a[a.index('--tag') + 1] if '--tag' in a else '', stride=stride, reps=reps,
               loadavg_start=load, cohort_months=K, package_months=N, leg_months=legs)
    for name, f in (('e1', e1), ('c1', c1), ('k1', k1), ('p2', p2), ('c2', c2), ('p3', p3), ('c3', c3)):
        s, o = best(f, reps)
        o = flat(o)
        eq = all(np.array_equal(u, v) for u, v in zip(o, (rpv, rpvc, rpvd)))
        res[name] = dict(s=s, ns_per_pkg_month=1e9 * s / N, bit_equal=bool(eq))
    # shared work inside a month: the context's per-day discount memo is filled by the first
    # valuation that reaches a day; with fresh contexts (built before the clock) every variant
    # pays it once per month whatever the call granularity
    months = sorted({t for d, t, c in items})
    for name in ('c2', 'c3'):
        ts = []
        for _ in range(reps):
            fresh = {}
            for t in months:
                path._ctx.pop(t, None)
                fresh[t] = path.ctx(t)
            Xf = [fresh[t] for d, t, c in items]
            t0 = _pc()
            if name == 'c2':
                caller.drive_cohort(B, Xf, outs)
            else:
                caller.drive_pkg(B, Xf, pv, pvc, pvd, off)
            ts.append(_pc() - t0)
        res[name + '_cold'] = dict(s=min(ts), ns_per_pkg_month=1e9 * min(ts) / N,
                                   memo_fill_ns_per_pkg_month=1e9 * (min(ts) - res[name]['s']) / N)
    work = res['c2']['s']
    for name, calls in (('e1', K), ('c1', K), ('k1', K), ('p2', K), ('p3', N), ('c3', N)):
        res[name]['overhead_ns_per_call_vs_c2'] = 1e9 * (res[name]['s'] - work) / calls
    with open(HERE / 'results' / 'native_calls.jsonl', 'a') as fh:
        fh.write(json.dumps(res) + '\n')
    print(json.dumps(res))


if __name__ == '__main__':
    main()
