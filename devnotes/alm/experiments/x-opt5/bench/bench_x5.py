"""X-OPT5 measurements, back to back in one process (the protocol of D-M0-wave1: separate
processes cannot rank variants of 10-80 ms on these VMs).

    python bench_x5.py one N M reps        # one decision: (a) X-OPT4 surface, (b) PuLP surface,
                                           # (c) real PuLP, literal text, (d) the same text on (b)
    python bench_x5.py seq N M k0 reps     # warm sequences: Decider fast/exact, (a) vs (b)

(a), (b) alternate decision by decision (``reps`` each); (c), (d) alternate afterwards
(fewer repetitions: they take 0.3-3 s).  Times in ms: data (decision data), build (the
model in Python), solve (from the solve call to the solution: assembly or PuLP's hand-off,
plus HiGHS), extract (the plan), total (wall).  JSON lines to results/raw/x5_<mode>.jsonl;
a table on stdout.  Real PuLP is whatever ``import pulp`` finds (4.3.1 in the 3.13 venv;
run with the PuLP 3.3 venv for 3.3)."""
import json
import os
import sys
import time
from dataclasses import replace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'ref'), HERE]

from almopt import decision as dc, xmandate as xn          # noqa: E402
from almopt_xopt4 import xmandate as xo                     # noqa: E402
import almopt.pulp as ap                                     # noqa: E402
import pulp_standard as ps                                   # noqa: E402

RAW = os.environ.get('XOPT5_RAW') or os.path.join(ROOT, 'results', 'raw')
OPTS = dict(solver='simplex', presolve='off', threads=1, random_seed=0)   # almopt's defaults


def instance(N, M):
    i = dc.Instance(N, M)
    return i, dc.evaluate_pool(i.prepare(), i.path, 0, i.edges), i.state(), i.target(), i.mkt()


def split(T, wall):
    data, build = T['data'], T['model']
    solve = sum(T.get(k, 0.0) for k in ('compile', 'solve', 'pricing'))
    return dict(data=data, build=build, solve=solve, extract=T['extract'], total=wall)


def one_layer(mod, md, st, ca, lt, mk, k0=0):
    t = time.perf_counter()
    plan = mod.decide(md, st, ca, lt, mk, pricing=k0)
    wall = time.perf_counter() - t
    return split(plan.diagnostics['timings'], wall), plan


def one_literal(pl, md, st, ca, lt, mk):
    t0 = time.perf_counter()
    D = xn.decision_data(md.params, st, ca, lt, mk)
    t1 = time.perf_counter()
    prob, buy, sell, fx = ps.build(pl, D, md.params)
    t2 = time.perf_counter()
    prob.solve(pl.HiGHS(msg=False, **OPTS))
    t3 = time.perf_counter()
    xb, xs, xf = ps.values(buy, D.cand.n), ps.values(sell, D.sells.n), ps.values(fx, D.fxp.n)
    t4 = time.perf_counter()
    return dict(data=t1 - t0, build=t2 - t1, solve=t3 - t2, extract=t4 - t3, total=t4 - t0), \
        (float(pl.value(prob.objective)), xb, xs, xf, D)


def stats(rows):
    keys = rows[0].keys()
    return {k: (1e3 * float(np.median([r[k] for r in rows])),
                1e3 * float(np.min([r[k] for r in rows]))) for k in keys}


def emit(mode, rec):
    os.makedirs(RAW, exist_ok=True)
    with open(os.path.join(RAW, f'x5_{mode}.jsonl'), 'a') as f:
        f.write(json.dumps(rec) + '\n')


def run_one(N, M, reps, k0=0):
    try:
        import pulp
    except ImportError:                                       # e.g. free-threaded 3.14t
        pulp = None
    i, ca, st, lt, mk = instance(N, M)
    mn, mo = xn.default_mandate(), xo.default_mandate()
    for _ in range(2):                                       # warm-up
        one_layer(xo, mo, st, ca, lt, mk, k0), one_layer(xn, mn, st, ca, lt, mk, k0)
    R = {'a': [], 'b': []}
    digests = set()
    for r in range(reps):
        for lab in (('a', 'b') if r % 2 == 0 else ('b', 'a')):
            res, plan = one_layer(xo if lab == 'a' else xn, mo if lab == 'a' else mn,
                                  st, ca, lt, mk, k0)
            R[lab].append(res)
            digests.add((lab, xn.plan_digest(plan)))
    bit_equal = len({d for _, d in digests}) == 1
    out = dict(N=N, M=M, k0=k0, reps=reps, bit_equal=bit_equal, python=sys.version.split()[0],
               gil=getattr(sys, '_is_gil_enabled', lambda: True)(),
               a=stats(R['a']), b=stats(R['b']),
               ratio_median=float(np.median([x['total'] for x in R['b']]) /
                                  np.median([x['total'] for x in R['a']])),
               ratio_min=float(min(x['total'] for x in R['b']) /
                               min(x['total'] for x in R['a'])))
    if k0 == 0 and pulp is not None and not os.environ.get('XOPT5_NOLIT'):
        lreps = max(3, reps // 5)
        plan = xn.decide(mn, st, ca, lt, mk, keep=True)
        m, V, D, sol = plan.diagnostics['_model']
        ref = ps.objective_check(sol.objective, D, mn.params, sol[V.buy], sol[V.sell], sol[V.fx])
        L = {'c': [], 'd': []}
        objs = {}
        one_literal(pulp, mn, st, ca, lt, mk)
        for r in range(lreps):
            for lab in (('c', 'd') if r % 2 == 0 else ('d', 'c')):
                res, (obj, *_rest) = one_literal(pulp if lab == 'c' else ap, mn, st, ca, lt, mk)
                L[lab].append(res)
                objs[lab] = obj
        out.update(pulp_version=pulp.__version__, lreps=lreps, c=stats(L['c']),
                   d=stats(L['d']),
                   literal_objective_rel_diff={k: abs(v - ref) / abs(ref)
                                               for k, v in objs.items()})
    emit('one', out)
    return out


def sequence(Dec, mandate, st, ca, lt, mk, repro, k0, factors):
    d = Dec(mandate, reproducibility=repro, pricing=k0)
    ts, digs = [], []
    for f in factors:
        s = replace(st, cash=st.cash * f)
        t = time.perf_counter()
        plan = d.decide(s, ca, lt, mk)
        ts.append(time.perf_counter() - t)
        digs.append(xn.plan_digest(plan))
    return ts, digs


def run_seq(N, M, k0, reps, n=20):
    """A warm sequence: one date, ``n`` funding amounts (cash x 0.90 .. 1.10), as the
    'trials' sequence of X-OPT4.  Per decision ms over decisions 2..n; (a), (b) alternate
    whole sequences."""
    i, ca, st, lt, mk = instance(N, M)
    factors = np.linspace(0.9, 1.1, n)
    out = dict(N=N, M=M, k0=k0, reps=reps, n=n)
    for repro in ('fast', 'exact'):
        if repro == 'exact' and k0:
            continue
        R = {'a': [], 'b': []}
        D = {}
        sequence(xo.Decider, xo.default_mandate(), st, ca, lt, mk, repro, k0, factors[:3])
        for r in range(reps):
            for lab in (('a', 'b') if r % 2 == 0 else ('b', 'a')):
                Dec, md = (xo.Decider, xo.default_mandate()) if lab == 'a' else \
                    (xn.Decider, xn.default_mandate())
                ts, digs = sequence(Dec, md, st, ca, lt, mk, repro, k0, factors)
                R[lab].append(ts)
                D[lab] = digs
        per = {k: 1e3 * np.array([t[1:] for t in v]) for k, v in R.items()}
        out[repro] = dict(
            a=dict(median=float(np.median(per['a'])), min_run=float(np.min(per['a'].mean(1))),
                   first=float(1e3 * np.median([t[0] for t in R['a']]))),
            b=dict(median=float(np.median(per['b'])), min_run=float(np.min(per['b'].mean(1))),
                   first=float(1e3 * np.median([t[0] for t in R['b']]))),
            ratio_median=float(np.median(per['b']) / np.median(per['a'])),
            ratio_min_run=float(np.min(per['b'].mean(1)) / np.min(per['a'].mean(1))),
            bit_equal=D['a'] == D['b'])
    emit('seq', out)
    return out


def fmt(o):
    lines = [f"{o['N']}/{o['M']} k0={o['k0']} Python {o['python']}  (ms, median [min] of "
             f"{o['reps']} / {o.get('lreps', '-')})  plans (a)=(b) bit-equal: {o['bit_equal']}"]
    for lab, name in (('a', 'X-OPT4 surface'), ('b', 'PuLP surface'), ('c', 'real PuLP ' +
                                                                         o.get('pulp_version', '')),
                      ('d', 'literal text on (b)')):
        if lab in o:
            s = o[lab]
            lines.append(f"  ({lab}) {name:22s} " + '  '.join(
                f"{k} {s[k][0]:.1f} [{s[k][1]:.1f}]" for k in ('data', 'build', 'solve',
                                                               'extract', 'total')))
    lines.append(f"  (b)/(a) total: median {o['ratio_median']:.3f}, min {o['ratio_min']:.3f}")
    if 'literal_objective_rel_diff' in o:
        lines.append(f"  literal objective vs (b): {o['literal_objective_rel_diff']}")
    return '\n'.join(lines)


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'one':
        N, M, reps = map(int, sys.argv[2:5])
        k0 = int(sys.argv[5]) if len(sys.argv) > 5 else 0
        print(fmt(run_one(N, M, reps, k0)))
    elif mode == 'seq':
        N, M, k0, reps = map(int, sys.argv[2:6])
        o = run_seq(N, M, k0, reps)
        for repro in ('fast', 'exact'):
            if repro in o:
                x = o[repro]
                print(f"{N}/{M} k0={k0} {repro:5s} ({reps} runs of {o['n']}): ms per decision "
                      f"(a) {x['a']['median']:.2f}  (b) {x['b']['median']:.2f}  (b)/(a) median "
                      f"{x['ratio_median']:.3f}, best run {x['ratio_min_run']:.3f}  "
                      f"plans bit-equal: {x['bit_equal']}")
