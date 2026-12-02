"""Modelling layers compared on the X-OPT mandate (grouped sells): own layer, PuLP (natural and
tuned idioms), linopy, highspy.  Fresh process per (library, N, M); one warm-up, then ``reps``
repeats of build and solve; objective equality against the own layer; peak RSS.
Usage: bench_layers.py LIB N M [reps]"""
import gc
import inspect
import sys
import time

from common import emit, stats, cur_rss_mb, rss_mb
import numpy as np

from almopt import xmandate as xm
from xo import gen
from compare.common import raw

lib, N, M = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
reps = int(sys.argv[4]) if len(sys.argv) > 4 else 7
inst = gen.Instance(N=N, M=M)
st, ca, lt, mk = inst.state(), inst.cands(), inst.target(), inst.mkt()
md = xm.default_mandate(sell_granularity='unit' if lib == 'layer-unit' else 'group')
p = md.params
D = xm.decision_data(p, st, ca, lt, mk)
R = raw(D, p)
const = -p.carry_weight * float(R.h.q @ R.h.carry)


def loc(*fns):
    """Non-blank code lines of the functions, without docstrings and comment-only lines."""
    import ast
    import textwrap
    n = 0
    for f in fns:
        src = textwrap.dedent(inspect.getsource(f))
        tree = ast.parse(src)
        doc = set()
        for node in ast.walk(tree):
            body = getattr(node, 'body', None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and \
                    isinstance(getattr(body[0], 'value', None), ast.Constant) and \
                    isinstance(body[0].value.value, str):
                doc.update(range(body[0].lineno, body[0].end_lineno + 1))
        for i, line in enumerate(src.splitlines(), 1):
            s = line.strip()
            if s and not s.startswith('#') and i not in doc:
                n += 1
    return n


if lib.startswith('layer'):
    def one():
        t0 = time.perf_counter()
        m, V = md.build(D)
        lp = m.compile()
        t1 = time.perf_counter()
        sol = m.solve()
        t2 = time.perf_counter()
        xb = sol[V.buy]
        obj = sol.objective
        duals = {r[0]: r[1] for r in sol.binding(1000)}
        return t1 - t0, t2 - t1, obj, xb, duals, sol.status
    lines = loc(xm.standard_variables, *[f for _, f in xm.STANDARD_RULES], xm.limit_rule,
                xm.standard_objective)
else:
    mod = __import__('compare.' + ('pulp' if lib.startswith('pulp') else lib) + '_m', fromlist=['build'])
    kw = {}

    def one():
        t0 = time.perf_counter()
        model, V = mod.build(R, **kw)
        t1 = time.perf_counter()
        status, obj, xb, duals = mod.solve(model, V)
        t2 = time.perf_counter()
        obj = obj - float(R.tb @ xb)
        if lib == 'linopy':
            obj += V['const']                # linopy drops the objective constant
        return t1 - t0, t2 - t1, obj, xb, duals, status
    lines = loc(mod.build)

base_rss = cur_rss_mb()
r0 = one()
runs = []
for _ in range(reps):
    gc.collect()
    runs.append(one())
b = [r[0] for r in runs]; s = [r[1] for r in runs]; t = [r[0] + r[1] for r in runs]
ref = None
if not lib.startswith('layer'):
    m, V = md.build(D)
    ref = m.solve().objective
obj = runs[-1][2]
duals = runs[-1][4]
emit('layers.jsonl', dict(lib=lib, N=N, M=M, reps=reps, build=stats(b), solve=stats(s),
                          total=stats(t), objective=obj, ref_objective=ref,
                          obj_diff=None if ref is None else abs(obj - ref),
                          status=str(runs[-1][5]), n_buy=int(np.sum(runs[-1][3] > 1e-9)),
                          n_duals=len(duals), dual_names=sorted(duals)[:6],
                          user_lines=lines, rss_before_mb=base_rss, peak_rss_mb_run=rss_mb(),
                          model_rss_mb=rss_mb() - base_rss))
