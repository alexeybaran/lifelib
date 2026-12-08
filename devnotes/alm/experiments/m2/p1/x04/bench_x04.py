"""X4: the gap test.  The seven problems (and the mixed-integer quadratic variant p5i) stated
in PuLP syntax (m2opt/problems.py) and in CVXPY (cvx_problems.py), at W1 size.

  lines   user-code lines (non-blank, non-comment) between the markers, per problem and shared
  build   statement -> standard form (PuLP layer), min/median of 5; CVXPY: problem construction
          and, separately, CVXPY's canonicalisation (inside prob.solve, from solver_stats)
  solve   through the protocol: back end 'auto' and one alternative
  equal   objective of the PuLP statement vs the CVXPY statement solved by CVXPY's own solver
          call (relative difference), and the plans (max abs difference, informative only:
          alternative optima exist)
  threads 4 threads x 6 decisions of P2 (build + solve) against 24 in one thread

Usage: python bench_x04.py [problems...] | threads ; writes results/x04_<p>.json
"""
import io
import json
import os
import re
import sys
import threading
import time
import tokenize

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALM = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, ALM)
sys.path.insert(0, HERE)

from m2opt import data, problems                 # noqa: E402
from m2opt.protocol import BACKENDS               # noqa: E402
from m2opt import backends                         # noqa: E402,F401
import cvx_problems as cvp                         # noqa: E402
import cvxpy as cp                                 # noqa: E402

OUT = os.path.join(HERE, 'results')
os.makedirs(OUT, exist_ok=True)


def code_blocks(path):
    """{tag: [lines]} between '# --- user code: tag' and '# --- end'; comment-only and blank
    lines dropped."""
    src = open(path).read().splitlines()
    out, tag = {}, None
    for ln in src:
        m = re.match(r'\s*# --- user code: (\S+)', ln)
        if m:
            tag = m.group(1)
            out[tag] = []
            continue
        if re.match(r'\s*# --- end', ln):
            tag = None
            continue
        if tag is not None and ln.strip() and not ln.strip().startswith('#'):
            out[tag].append(ln)
    return out


def tokens(lines):
    n = 0
    try:
        for t in tokenize.generate_tokens(io.StringIO('\n'.join(l.strip() for l in lines)).readline):
            if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT, tokenize.INDENT,
                              tokenize.DEDENT, tokenize.ENDMARKER):
                n += 1
    except (tokenize.TokenError, IndentationError):
        n = sum(len(re.findall(r'\w+|[^\w\s]', l)) for l in lines)
    return n


SHARED_PULP = dict(p1=['tables'], p2=['tables', 'limits', 'limits'], p3=['tables', 'limits', 'limits'],
                   p4=['tables', 'limits', 'limits'], p5=['tables', 'limits'], p6=['tables', 'limits', 'limits'],
                   p7=['tables', 'limits', 'limits'], p5i=['tables'])
SHARED_CVX = dict(p1=['common'], p2=['common', 'limits'], p3=['common', 'limits'],
                  p4=['common', 'limits'], p5=['common'], p6=['common', 'limits'],
                  p7=['common', 'limits'], p5i=['common'])
ALT = dict(lp=[('highs', {}), ('scip', {})], qp=[('highs', {}), ('clarabel', {})],
           milp=[('highs', dict(mip_rel_gap=1e-4)), ('scip', dict(gap=1e-4))],
           miqp=[('scip', dict(gap=1e-4))])
CVX_SOLVER = dict(lp='HIGHS', qp='CLARABEL', milp='SCIP', miqp='SCIP')


def stats(v):
    v = np.asarray(v, float)
    return dict(min=float(v.min()), median=float(np.median(v)), n=len(v))


def run(pname, reps=5):
    U = data.universe()
    pb = code_blocks(os.path.join(ALM, 'm2opt', 'problems.py'))
    cb = code_blocks(os.path.join(HERE, 'cvx_problems.py'))
    rec = dict(problem=pname)
    rec['lines'] = dict(
        pulp=len(pb[pname]), pulp_tokens=tokens(pb[pname]),
        pulp_shared={k: len(pb[k]) for k in set(SHARED_PULP[pname])},
        cvxpy=len(cb[pname]), cvxpy_tokens=tokens(cb[pname]),
        cvxpy_shared={k: len(cb[k]) for k in set(SHARED_CVX[pname])})
    rec['code_pulp'] = pb[pname]
    rec['code_cvxpy'] = cb[pname]
    # build through the PuLP layer
    fn = problems.PROBLEMS[pname]
    st, co = [], []
    for _ in range(reps):
        t0 = time.perf_counter()
        prob, V = fn(U)
        t1 = time.perf_counter()
        sf = prob.to_standard_form()
        t2 = time.perf_counter()
        st.append(t1 - t0)
        co.append(t2 - t1)
    rec['build'] = dict(statement=stats(st), compile=stats(co),
                        total=stats(np.array(st) + np.array(co)))
    rec['shape'], rec['nnz'], rec['pclass'] = list(sf.shape), int(sf.A.nnz), sf.pclass
    rec['q_nnz'] = int(sf.Q.nnz) if sf.Q is not None else 0
    rec['n_integer'] = int(np.sum(sf.integrality)) if sf.integrality is not None else 0
    # solve through the protocol
    heavy = sf.pclass in ('milp', 'miqp')
    rec['solve'] = {}
    for bname, opts in ALT[sf.pclass]:
        walls, r = [], None
        for _ in range(1 if heavy else 3):
            prob, V = fn(U)
            T = {}
            prob.solve(backend=BACKENDS[bname](**opts), timings=T, time_limit=120.0, warm=None)
            walls.append(T['solve_call'])
            r = prob.result
        rec['solve'][bname] = dict(
            options=opts, status=r.status, wall=stats(walls), solver=r.seconds,
            objective_user=prob.objective.value(), mip_gap=r.mip_gap,
            kkt={k: v for k, v in (r.diagnosis.get('kkt') or {}).items()},
            objective_scale=r.diagnosis.get('objective_scale'))
        rec['solve'][bname]['_x'] = r.x
        print(pname, bname, r.status, prob.objective.value(), stats(walls)['min'], flush=True)
    # CVXPY statement and solve
    cfn = cvp.PROBLEMS[pname]
    bt = []
    for _ in range(3):
        t0 = time.perf_counter()
        cprob, val = cfn(U)
        bt.append(time.perf_counter() - t0)
    t0 = time.perf_counter()
    solver = CVX_SOLVER[sf.pclass]
    kw = dict(time_limit=120.0) if solver == 'HIGHS' else {}
    if solver == 'SCIP':
        kw = dict(scip_params={'limits/time': 120.0, 'limits/gap': 1e-4})
    try:
        cprob.solve(solver=solver, **kw)
        wall = time.perf_counter() - t0
        sst = cprob.solver_stats
        rec['cvxpy'] = dict(solver=solver, status=cprob.status, objective=cprob.value,
                            construct=stats(bt), solve_wall=wall,
                            solver_time=getattr(sst, 'solve_time', None),
                            canonicalise=wall - (getattr(sst, 'solve_time', None) or 0.0))
    except Exception as e:
        rec['cvxpy'] = dict(solver=solver, status='error', error=repr(e)[:300],
                            construct=stats(bt))
    print(pname, 'cvxpy', rec['cvxpy'].get('status'), rec['cvxpy'].get('objective'), flush=True)
    ref = rec['cvxpy'].get('objective')
    for bname, d in rec['solve'].items():
        x = d.pop('_x')
        d['obj_rel_diff_vs_cvxpy'] = (None if ref is None or d['objective_user'] is None
                                      else abs(d['objective_user'] - ref) / max(1.0, abs(ref)))
    # H6
    b = rec['build']['total']['min']
    lim = 0.010 if sf.pclass == 'lp' else 0.020
    best_solver = min(d['wall']['min'] for d in rec['solve'].values())
    rec['h6'] = dict(build_ms=b * 1e3, limit_ms=lim * 1e3, build_ok=b <= lim,
                     build_below_solve=b < best_solver, fastest_solve_ms=best_solver * 1e3)
    with open(os.path.join(OUT, f'x04_{pname}.json'), 'w') as f:
        json.dump(rec, f, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))


def threads(per_thread=6, nthreads=4):
    U = data.universe()

    def work(k, sink, warm_each):
        t0 = time.perf_counter()
        tb = 0.0
        for _ in range(k):
            t1 = time.perf_counter()
            prob, V = problems.p2_keyrate(U)
            sf = prob.to_standard_form()
            tb += time.perf_counter() - t1
            BACKENDS['highs']().solve(sf)
        sink.append((time.perf_counter() - t0, tb))

    work(1, [], False)
    sink = []
    work(per_thread * nthreads, sink, False)
    serial, serial_build = sink[0]
    sink = []
    ths = [threading.Thread(target=work, args=(per_thread, sink, False)) for _ in range(nthreads)]
    t0 = time.perf_counter()
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    par = time.perf_counter() - t0
    out = dict(serial_s=serial, serial_build_s=serial_build, threads_s=par,
               speedup=serial / par, decisions=per_thread * nthreads, threads=nthreads,
               build_share_serial=serial_build / serial,
               thread_build_s=[b for _, b in sink],
               gil_enabled=getattr(sys, '_is_gil_enabled', lambda: True)())
    print(out)
    with open(os.path.join(OUT, 'x04_threads.json'), 'w') as f:
        json.dump(out, f, indent=1)


if __name__ == '__main__':
    args = sys.argv[1:] or list(problems.PROBLEMS)
    for a in args:
        threads() if a == 'threads' else run(a)
