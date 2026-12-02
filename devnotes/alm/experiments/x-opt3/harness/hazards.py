"""Hazards: (1) linopy's alignment, minimal reproduction under legacy and v1 semantics;
(2) every candidate on an infeasible decision (the liability ladder x 100) -- status, whether
it raises, what values come back; (3) the sign and naming of one dual (the binding
``kr[EUR,10y]`` row) across candidates; (4) default tolerances.
One process per candidate.  Usage: hazards.py [N M]  -> results/raw/hazards.json + text"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIBS = ['highs_lowlevel_m', 'scipy_m', 'almopt_m', 'mini_m', 'highspy_m', 'pulp_m',
        'linopy_m:tuned', 'poi_m', 'cvxpy_m', 'ortools_mb_m', 'ortools_mb_m:glop', 'mathopt_m',
        'pyomo_m', 'mip_m']

CHILD = r'''
import sys, json, warnings, traceback
warnings.filterwarnings('ignore')
sys.path[:0] = [{h!r}, {r!r}]
import numpy as np
from common import instance, load_cand
D, p, R, md = instance({N}, {M})
mod = load_cand({lib!r})
out = {{}}
# a feasible decision: the dual of the binding key-rate row, by whatever name comes back
m = mod.build(R); mod.solve(m); obj, xb, duals = mod.extract(m)
k = [k for k in duals if 'EUR' in k and '10y' in k]
out['dual_name'] = k[0] if k else sorted(duals)[:3]
out['dual'] = duals[k[0]] if k else None
# an infeasible decision: the liability ladder x 100
R.liab_lad = R.liab_lad * 100
try:
    m = mod.build(R)
    st = mod.solve(m)
    out['status'] = str(st)
    try:
        obj, xb, duals = mod.extract(m)
        out['extract'] = 'returned: obj=%s, %d non-zero buys, %d duals' % (
            obj if obj is None else '%.4g' % obj, int(np.sum(np.asarray(xb, float) > 1e-9))
            if xb is not None else -1, len(duals))
    except Exception as e:
        out['extract'] = 'raised ' + type(e).__name__ + ': ' + str(e)[:120]
    if {lib!r} == 'almopt_m':
        out['explanation'] = m.sol.diagnostics.get('relaxation', [])[:3]
    if {lib!r} == 'mini_m':
        out['explanation'] = m.sol.relaxation[1][:3] if hasattr(m.sol, 'relaxation') else None
except Exception as e:
    out['status'] = 'raised ' + type(e).__name__ + ': ' + str(e)[:160]
print('@@' + json.dumps(out, default=str))
'''


def linopy_alignment():
    """Two grouped sums over different issuer sets of equal size, added."""
    code = r'''
import warnings, json
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, xarray as xr, linopy
res = {}
for sem in ('legacy', 'v1'):
    linopy.options['semantics'] = sem
    m = linopy.Model()
    buy = m.add_variables(lower=0, coords=[pd.RangeIndex(3, name='cand')], name='buy')
    sold = m.add_variables(lower=0, coords=[pd.RangeIndex(3, name='held')], name='sold')
    ic = xr.DataArray([7, 7, 9], dims='cand', name='issuer')      # candidates: issuers 7, 9
    ih = xr.DataArray([9, 9, 11], dims='held', name='issuer')     # holdings: issuers 9, 11
    a = buy.groupby(ic).sum()
    b = sold.groupby(ih).sum()
    try:
        e = a + b
        rows = {}
        for i, iss in enumerate(e.coords['issuer'].values):
            v = e.vars.isel(issuer=i).values
            rows[int(iss)] = sorted(m.variables.get_label_position(int(x))[0] + str(m.variables.get_label_position(int(x))[1])
                                    for x in v.ravel() if x >= 0)
        res[sem] = rows
    except Exception as ex:
        res[sem] = 'raised ' + type(ex).__name__ + ': ' + str(ex)[:150]
print('@@' + json.dumps(res, default=str))
'''
    r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith('@@')]
    return json.loads(line[0][2:]) if line else r.stderr[-800:]


def tolerances():
    out = {}
    import highspy
    h = highspy.Highs()
    for k in ('primal_feasibility_tolerance', 'dual_feasibility_tolerance',
              'small_matrix_value', 'large_matrix_value', 'presolve', 'simplex_strategy'):
        v = h.getOptionValue(k)
        out[f'HiGHS {k}'] = v[1] if isinstance(v, tuple) else v
    try:
        from ortools.glop import parameters_pb2
        g = parameters_pb2.GlopParameters()
        out['GLOP primal_feasibility_tolerance'] = g.primal_feasibility_tolerance
        out['GLOP dual_feasibility_tolerance'] = g.dual_feasibility_tolerance
        out['GLOP use_preprocessing'] = g.use_preprocessing
    except Exception as e:
        out['GLOP'] = str(e)
    try:
        from ortools.pdlp import solvers_pb2
        q = solvers_pb2.PrimalDualHybridGradientParams()
        t = q.termination_criteria
        out['PDLP eps_optimal_relative (default)'] = t.simple_optimality_criteria.eps_optimal_relative \
            if t.HasField('simple_optimality_criteria') else 'see proto (1e-6 relative)'
    except Exception as e:
        out['PDLP'] = str(e)[:80]
    return out


def main():
    N, M = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (5000, 1000)
    res = dict(linopy_alignment=linopy_alignment(), tolerances=tolerances(), libs={})
    print('linopy alignment:', json.dumps(res['linopy_alignment']))
    print('tolerances:', json.dumps(res['tolerances']))
    for lib in LIBS:
        code = CHILD.format(h=HERE, r=ROOT, N=N, M=M, lib=lib)
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                           timeout=900)
        line = [l for l in r.stdout.splitlines() if l.startswith('@@')]
        res['libs'][lib] = json.loads(line[0][2:]) if line else dict(crash=r.stderr[-300:])
        print(lib, json.dumps(res['libs'][lib], default=str)[:400], flush=True)
    json.dump(res, open(os.path.join(ROOT, 'results', 'raw', 'hazards.json'), 'w'),
              indent=1, default=str)


if __name__ == '__main__':
    main()
