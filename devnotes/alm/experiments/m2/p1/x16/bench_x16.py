"""X16: the solver back-end protocol.  Measures, at W1 size (5,000 held, 1,000 candidates):

  A  per adapter and problem class: build (statement -> standard form), adapter wall,
     solver time, protocol overhead (wall - solver), agreement of objectives, determinism
     (3 repeated solves bit-equal), and S1 (almopt's hard-wired HiGHS call) on the same LP
  B  warm start across 20 consecutive decisions: HiGHS LP basis (as arrays), OSQP (x, y),
     HiGHS MIP start; plan difference to a cold solve
  C  checkpoint: the basis saved as arrays after decision 5, a fresh process continues
     decisions 6..10; plans compared bit for bit with the uninterrupted run
  D  threads: 4 threads x 6 decisions against 1 thread x 24, per adapter (GIL release)
  E  infeasibility and errors: what each adapter reports, and the names the layer gives
  F  S3 (CVXPY) and S4 (subprocess, persistent and spawn) on the same LP and QP

Usage: python bench_x16.py <part> [...] ; writes results/x16_<part>.json
Timing protocol: variants alternate in one process; minimum and median of repeats (D-M0's
lesson for 10-30 ms timings).
"""
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALM = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, ALM)

from m2opt import data, problems                      # noqa: E402
from m2opt.protocol import BACKENDS, route, WarmStart  # noqa: E402
from m2opt import backends                              # noqa: E402,F401
from m2opt.pulp import explain                          # noqa: E402

OUT = os.path.join(HERE, 'results')
os.makedirs(OUT, exist_ok=True)


def save(part, obj):
    with open(os.path.join(OUT, f'x16_{part}.json'), 'w') as f:
        json.dump(obj, f, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))


def stats(v):
    v = np.asarray(v, float)
    return dict(min=float(v.min()), median=float(np.median(v)), n=len(v))


def build(name, U):
    t0 = time.perf_counter()
    prob, V = problems.PROBLEMS[name](U)
    t1 = time.perf_counter()
    sf = prob.to_standard_form()
    t2 = time.perf_counter()
    return prob, sf, dict(statement=t1 - t0, compile=t2 - t1, build=t2 - t0)


CLASS_BACKENDS = dict(
    p2=[('highs', {}), ('clarabel', {}), ('osqp', dict(max_iter=20000)), ('scip', {})],
    p5=[('highs', {}), ('clarabel', {}), ('osqp', dict(max_iter=20000)), ('scip', {})],
    p6=[('highs', dict(mip_rel_gap=1e-4)), ('scip', dict(gap=1e-4))],
    p5i=[('scip', dict(gap=1e-4))],
)


def part_a(reps=5):
    U = data.universe()
    out = {}
    for pname, bes in CLASS_BACKENDS.items():
        rec = dict(build=[], backends={})
        for _ in range(reps):
            _, sf, tb = build(pname, U)
            rec['build'].append(tb)
        rec['build_stats'] = {k: stats([d[k] for d in rec['build']]) for k in rec['build'][0]}
        rec['shape'], rec['nnz'], rec['pclass'] = sf.shape, int(sf.A.nnz), sf.pclass
        heavy = pname in ('p6', 'p5i')
        nrep = 1 if heavy else reps
        tl = 120.0 if heavy else 60.0
        for bname, opts in bes:
            walls, secs, xs, objs = [], [], [], []
            r = None
            for _ in range(nrep if bname != 'osqp' else min(nrep, 2)):
                r = BACKENDS[bname](**opts).solve(sf, time_limit=tl)
                walls.append(r.wall)
                secs.append(r.seconds)
                xs.append(r.x)
                objs.append(r.obj)
            same = all(x is not None and xs[0] is not None and np.array_equal(x, xs[0])
                       for x in xs)
            viol = sf.check(r.x) if r.x is not None else None
            rec['backends'][bname] = dict(
                options=opts, status=r.status, obj=r.obj, objs=objs, wall=stats(walls),
                solver=stats(secs), overhead=stats(np.array(walls) - np.array(secs)),
                repeat_bit_equal=bool(same), repeats=len(xs), iterations=r.iterations,
                mip_gap=r.mip_gap, violation=viol,
                diagnosis={k: v for k, v in r.diagnosis.items() if k not in ('farkas',)})
            print(pname, bname, r.status, r.obj, stats(walls)['min'], flush=True)
        ref = rec['backends'][bes[0][0]]['obj']
        for bname, d in rec['backends'].items():
            d['obj_rel_diff_to_first'] = (None if d['obj'] is None or ref is None
                                          else abs(d['obj'] - ref) / max(1.0, abs(ref)))
        out[pname] = rec
    # S1: almopt's own HiGHS path on the same compiled LP, alternating with the S2 adapter
    from almopt.lp import lp_run
    prob, sf, _ = build('p2', U)
    lp = prob.compile()
    s1, s2 = [], []
    for _ in range(reps * 2):
        t0 = time.perf_counter()
        res = lp_run(lp)
        s1.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        r = BACKENDS['highs']().solve(sf)
        s2.append(time.perf_counter() - t0)
    out['s1_vs_s2'] = dict(s1_hardwired=stats(s1), s2_protocol=stats(s2),
                           same_x=bool(np.array_equal(res.x, r.x)),
                           max_abs_x_diff=float(np.max(np.abs(res.x - r.x))),
                           note='S1 = almopt.lp.lp_run (HiGHS called directly with almopt\'s '
                                'options); S2 = HighsBackend through the protocol, protocol '
                                'tolerances 1e-9/1e-10')
    save('a', out)


def part_b(n=20):
    U = data.universe()
    out = {}
    # LP: HiGHS cold vs warm (basis as arrays)
    for pname, bname, opts, n_ in (('p2', 'highs', {}, n),
                                   ('p5', 'osqp', dict(max_iter=20000), 3),
                                   ('p6', 'scip', dict(gap=1e-4), 5),
                                   ('p6', 'highs', dict(mip_rel_gap=1e-4), 2)):
        rows = []
        warm = None
        for t in range(n_):
            Ut = data.decision(U, t)
            prob, sf, tb = build(pname, Ut)
            be = BACKENDS[bname](**opts)
            rc = be.solve(sf, None, time_limit=120)
            rw = be.solve(sf, warm, time_limit=120)
            warm = rw.warm
            rows.append(dict(
                t=t, build=tb['build'], cold_wall=rc.wall, cold_solver=rc.seconds,
                cold_iter=rc.iterations, warm_wall=rw.wall, warm_solver=rw.seconds,
                warm_iter=rw.iterations, warm_used=rw.diagnosis.get('warm'),
                status=(rc.status, rw.status),
                max_abs_x_diff=(float(np.max(np.abs(rc.x - rw.x)))
                                if rc.x is not None and rw.x is not None else None),
                obj_rel_diff=(abs(rc.obj - rw.obj) / max(1, abs(rc.obj))
                              if rc.obj is not None and rw.obj is not None else None),
                warm_bytes=(rw.warm.nbytes() if rw.warm is not None else 0)))
            print(pname, bname, t, rows[-1]['cold_wall'], rows[-1]['warm_wall'],
                  rows[-1]['max_abs_x_diff'], flush=True)
        later = rows[1:]
        out[f'{pname}_{bname}'] = dict(
            rows=rows,
            cold_wall=stats([r['cold_wall'] for r in later]),
            warm_wall=stats([r['warm_wall'] for r in later]),
            cold_iter=stats([r['cold_iter'] for r in later]),
            warm_iter=stats([r['warm_iter'] for r in later]),
            max_abs_x_diff=max((r['max_abs_x_diff'] or 0) for r in later),
            build=stats([r['build'] for r in later]))
    save('b', out)


def _run_sequence(t_from, t_to, warm, path_out=None):
    U = data.universe()
    xs = []
    for t in range(t_from, t_to):
        prob, sf, _ = build('p2', data.decision(U, t))
        r = BACKENDS['highs']().solve(sf, warm)
        warm = r.warm
        xs.append(r.x)
        if path_out is not None and t == t_from + 4:
            warm.to_npz(path_out)
    return np.array(xs), warm


def part_c():
    ck = os.path.join(OUT, 'x16_checkpoint_after_t4.npz')
    full, _ = _run_sequence(0, 10, None, path_out=ck)
    # a fresh process continues from the checkpoint
    code = (f'import sys; sys.path.insert(0, {HERE!r}); import bench_x16 as b, numpy as np;'
            f'from m2opt.protocol import WarmStart;'
            f'w = WarmStart.from_npz({ck!r}); xs, _ = b._run_sequence(5, 10, w);'
            f'np.save({os.path.join(OUT, "x16_resumed.npy")!r}, xs)')
    subprocess.run([sys.executable, '-c', code], check=True)
    resumed = np.load(os.path.join(OUT, 'x16_resumed.npy'))
    cold, _ = _run_sequence(5, 10, None)
    w = WarmStart.from_npz(ck)
    out = dict(
        checkpoint_bytes_npz=os.path.getsize(ck), basis_arrays_bytes=w.nbytes(),
        n_cols=len(w.col_status), n_rows=len(w.row_status),
        resumed_bit_equal_to_uninterrupted=bool(np.array_equal(resumed, full[5:])),
        resumed_max_abs_diff=float(np.max(np.abs(resumed - full[5:]))),
        cold_restart_max_abs_diff=float(np.max(np.abs(cold - full[5:]))),
        cold_restart_bit_equal=bool(np.array_equal(cold, full[5:])))
    os.remove(os.path.join(OUT, 'x16_resumed.npy'))
    print(out)
    save('c', out)


def part_d(per_thread=6, nthreads=4):
    U = data.universe()
    out = {}
    for pname, bname, opts in (('p2', 'highs', {}), ('p2', 'clarabel', {}), ('p5', 'highs', {}),
                               ('p5', 'clarabel', {}), ('p2', 'scip', {})):
        _, sf, _ = build(pname, U)
        be = BACKENDS[bname](**opts)
        be.solve(sf)                                  # warm-up

        def work(k, sink):
            t0 = time.perf_counter()
            for _ in range(k):
                be.solve(sf, None)
            sink.append(time.perf_counter() - t0)

        sink = []
        work(per_thread * nthreads, sink)
        serial = sink[0]
        sink = []
        ths = [threading.Thread(target=work, args=(per_thread, sink)) for _ in range(nthreads)]
        t0 = time.perf_counter()
        for th in ths:
            th.start()
        for th in ths:
            th.join()
        par = time.perf_counter() - t0
        out[f'{pname}_{bname}'] = dict(serial_s=serial, threads_s=par, speedup=serial / par,
                                       solves=per_thread * nthreads, threads=nthreads,
                                       gil_enabled=getattr(sys, '_is_gil_enabled', lambda: True)())
        print(pname, bname, serial / par, flush=True)
    save('d', out)


def part_e():
    """Infeasible and failing decisions: what comes back from each adapter, and the names."""
    U = data.universe()
    out = {}
    # E1: P2 with conflicting requirements, stated as a user would: total DV01 at least 1.3x
    # the liabilities' (the mandate allows 0.98-1.02x) within 10 % turnover
    from m2opt.pulp import lpDot
    held, cand, ccys, keys, years, total, horizon = problems.tables(U)
    prob, V = problems.p2_keyrate(U)
    prob += (lpDot(held.dv01 * held.fx, held.q - V['sell'])
             + lpDot(cand.dv01 * cand.fx, V['buy']) >= 1.3 * U.ldv01), 'duration stress'
    sf = prob.to_standard_form()
    for bname in ('highs', 'clarabel', 'osqp', 'scip', 'cvxpy'):
        t0 = time.perf_counter()
        r = BACKENDS[bname](**(dict(max_iter=20000) if bname == 'osqp' else {})).solve(
            sf, time_limit=60)
        names = explain(r, sf)
        out[f'E1_{bname}'] = dict(status=r.status, seconds=r.wall, names=names[:12],
                                  n_names=len(names), explain_s=time.perf_counter() - t0 - r.wall,
                                  how=('iis' if 'iis' in r.diagnosis else 'farkas'
                                       if 'farkas' in r.diagnosis else 'fallback LP IIS'))
        print('E1', bname, r.status, names[:6], flush=True)
    # E2: QP infeasible (P5 with a purchase of half the portfolio inside 15 % turnover): HiGHS's
    # QP solver gives no certificate -> the protocol's fall-back (IIS of the feasibility LP)
    prob, V = problems.p5_tracking(U)
    prob += lpDot(cand.price * cand.fx, V['buy']) >= 0.5 * total, 'big purchase'
    sf = prob.to_standard_form()
    for bname in ('highs', 'clarabel'):
        r = BACKENDS[bname]().solve(sf)
        names = explain(r, sf)
        out[f'E2_{bname}'] = dict(status=r.status, names=names[:12], n_names=len(names))
        print('E2', bname, r.status, names[:6], flush=True)
    # E3: unbounded (P3 without the turnover and self-financing rows)
    prob, V = problems.p3_max_yield(U)
    for g in ('self-financing', 'turnover', 'class', 'rating', 'currency', 'issuer', 'sector',
              'high grade floor'):
        prob.cons.pop(g, None)
    prob._lp = None
    sf = prob.to_standard_form()
    for bname in ('highs', 'clarabel', 'osqp'):
        r = BACKENDS[bname](**(dict(max_iter=20000) if bname == 'osqp' else {})).solve(sf)
        out[f'E3_{bname}'] = dict(status=r.status)
        print('E3', bname, r.status, flush=True)
    # E4: time limit on a MILP: status and the incumbent
    prob, sf, _ = build('p6', U)
    for bname, o in (('highs', dict(mip_rel_gap=1e-9)), ('scip', dict(gap=1e-9))):
        r = BACKENDS[bname](**o).solve(sf, time_limit=2.0)
        out[f'E4_{bname}'] = dict(status=r.status, has_x=r.x is not None, obj=r.obj,
                                  mip_gap=r.mip_gap, wall=r.wall)
        print('E4', bname, r.status, r.obj, r.mip_gap, flush=True)
    # E5: NaN in the data
    prob, V = problems.p2_keyrate(U)
    sf = prob.to_standard_form()
    sf.c[5] = np.nan
    for bname in ('highs', 'clarabel', 'osqp'):
        r = BACKENDS[bname](**(dict(max_iter=20000) if bname == 'osqp' else {})).solve(sf)
        out[f'E5_{bname}'] = dict(status=r.status, diagnosis={k: str(v)[:200] for k, v in
                                                              r.diagnosis.items()})
        print('E5', bname, r.status, flush=True)
    # E6: MIQP on HiGHS: refused before any solver call
    prob, sf, _ = build('p5i', U)
    from m2opt.protocol import CapabilityError
    try:
        BACKENDS['highs']().solve(sf)
        out['E6'] = 'not refused'
    except CapabilityError as e:
        out['E6'] = dict(refused=True, message=str(e))
    save('e', out)


def part_f(reps=3):
    U = data.universe()
    out = {}
    for pname in ('p2', 'p5'):
        _, sf, _ = build(pname, U)
        res = {}
        ref = BACKENDS['highs']().solve(sf)
        for bname, opts in (('cvxpy', {}), ('subprocess', dict(mode='persistent')),
                            ('subprocess', dict(mode='spawn'))):
            be = BACKENDS[bname](**opts)
            walls, secs, extra = [], [], []
            for _ in range(reps + 1):
                r = be.solve(sf)
                walls.append(r.wall)
                secs.append(r.seconds)
                extra.append({k: v for k, v in r.diagnosis.items()
                              if isinstance(v, (int, float, str))})
            if hasattr(be, 'close'):
                be.close()
            key = bname + ('_' + opts['mode'] if 'mode' in opts else '')
            res[key] = dict(status=r.status, wall=stats(walls[1:]), solver=stats(secs[1:]),
                            first_call_wall=walls[0], diagnosis=extra[-1],
                            obj_rel_diff_to_highs=abs(r.obj - ref.obj) / max(1, abs(ref.obj)))
            print(pname, key, stats(walls[1:])['min'], flush=True)
        res['highs_in_process_wall'] = ref.wall
        out[pname] = res
    save('f', out)


def part_a2(reps=10):
    """After the fixes (basis kept as the solver's object, arrays on demand; SCIP polish by
    Clarabel; HiGHS thread retry): protocol overhead on P2, back to back with S1, both with and
    without returning the warm state; and P5i on SCIP again."""
    from almopt.lp import lp_run
    U = data.universe()
    prob, sf, _ = build('p2', U)
    lp = prob.compile()
    be = BACKENDS['highs']()
    t = dict(s1_cold=[], s1_keep_basis=[], s2_full=[], s2_no_verify=[], s2_no_warm_no_verify=[],
             solver=[])
    for _ in range(reps):
        t0 = time.perf_counter(); lp_run(lp); t['s1_cold'].append(time.perf_counter() - t0)
        t0 = time.perf_counter(); lp_run(lp, keep=True); t['s1_keep_basis'].append(time.perf_counter() - t0)
        t0 = time.perf_counter(); r = be.solve(sf); t['s2_full'].append(time.perf_counter() - t0)
        t['solver'].append(r.seconds)
        t0 = time.perf_counter(); be.solve(sf, verify=False); t['s2_no_verify'].append(time.perf_counter() - t0)
        t0 = time.perf_counter(); be.solve(sf, verify=False, want_warm=False)
        t['s2_no_warm_no_verify'].append(time.perf_counter() - t0)
    out = {k: stats(v) for k, v in t.items()}
    sol = out['solver']['min']
    out['overhead_full_vs_solver'] = (out['s2_full']['min'] - sol) / sol
    out['overhead_full_vs_s1_keep'] = (out['s2_full']['min'] - out['s1_keep_basis']['min']) / out['s1_keep_basis']['min']
    out['overhead_noverify_vs_s1_keep'] = (out['s2_no_verify']['min'] - out['s1_keep_basis']['min']) / out['s1_keep_basis']['min']
    out['overhead_bare_vs_s1_cold'] = (out['s2_no_warm_no_verify']['min'] - out['s1_cold']['min']) / out['s1_cold']['min']
    print({k: (round(v['min'] * 1e3, 2) if isinstance(v, dict) else round(v, 4)) for k, v in out.items()}, flush=True)
    _, sf5, _ = build('p5i', U)
    r = BACKENDS['scip'](gap=1e-4).solve(sf5, time_limit=120.0)
    out['p5i_scip'] = dict(status=r.status, obj=r.obj, wall=r.wall, solver=r.seconds,
                           mip_gap=r.mip_gap, diagnosis={k: v for k, v in r.diagnosis.items()
                                                         if k != 'farkas'})
    print('p5i', r.status, r.obj, r.wall, r.mip_gap, flush=True)
    save('a2', out)


if __name__ == '__main__':
    for p in sys.argv[1:]:
        globals()[f'part_{p}']()
