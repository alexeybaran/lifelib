"""Every candidate gives the same optimum as the hand-built reference (1e-9 relative) on a
small X-OPT instance and returns binding key-rate rows by name.  One process per candidate:
some libraries cannot share a process (PyOptInterface's HiGHS segfaults after ``import
pulp``; REPORT, hazards)."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS = ['highs_lowlevel_m', 'scipy_m', 'almopt_m', 'almopt_m:pricing', 'mini_m', 'highspy_m',
        'pulp_m', 'linopy_m', 'linopy_m:tuned', 'poi_m', 'poi_m:natural', 'cvxpy_m',
        'cvxpy_m:dpp', 'ortools_mb_m', 'ortools_mb_m:glop', 'mathopt_m', 'mathopt_m:highs',
        'pyomo_m', 'pyomo_m:kernel', 'mip_m', 'mip_m:highs']
CHILD = '''
import sys, json, warnings
warnings.filterwarnings('ignore')
sys.path[:0] = [{h!r}, {r!r}]
from common import instance, load_cand, reference_objective
D, p, R, md = instance(1000, 1000)
ref = reference_objective(R)
try:
    mod = load_cand({lib!r})
except ImportError as e:
    print(json.dumps(dict(skip=str(e)))); raise SystemExit
m = mod.build(R); mod.solve(m); obj, xb, duals = mod.extract(m)
print(json.dumps(dict(obj=float(obj), ref=float(ref), neg=float(min(xb)),
                      kr=any(k.startswith('kr') for k in duals))))
'''


@pytest.mark.parametrize('lib', LIBS)
def test_same_optimum(lib):
    code = CHILD.format(h=os.path.join(ROOT, 'harness'), r=ROOT, lib=lib)
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
    lines = [l for l in out.stdout.splitlines() if l.startswith('{')]
    assert lines, out.stderr[-2000:]
    r = json.loads(lines[-1])
    if 'skip' in r:
        pytest.skip(r['skip'])
    assert abs(r['obj'] - r['ref']) <= 1e-9 * abs(r['ref'])
    assert r['neg'] >= -1e-9 and r['kr']
