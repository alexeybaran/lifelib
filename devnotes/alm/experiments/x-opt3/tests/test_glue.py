"""The glue for the two strongest libraries (cands/glue_poi.py, cands/glue_cvxpy.py) gives the
same infeasibility explanation, plan check and round-and-repair as the minimal own layer.
One process per library (PyOptInterface cannot share a process with PuLP; harmless here)."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHILD = r'''
import sys, json, warnings
warnings.filterwarnings('ignore')
sys.path[:0] = [{h!r}, {r!r}]
import numpy as np
from common import instance, load_cand
D, p, R, md = instance(2000, 1000)
lib = {lib!r}
mod = load_cand(lib + '_m')
out = {{}}
# R2: infeasible decision (liability ladder x 100) explained by named rows
import copy
Ri = copy.copy(R); Ri.liab_lad = R.liab_lad * 100
m = mod.build(Ri); mod.solve(m)
if lib == 'mini':
    out['explain'] = [v[0] for v in m.sol.relaxation[1][:3]]
else:
    g = __import__('cands.glue_' + lib, fromlist=['explain'])
    out['explain'] = [v[0] for v in g.explain(m)[:3]]
# R6: check a do-nothing plan against the same rows
plan = dict(buy=np.zeros(R.nc), sell=np.zeros(R.ng), fx=np.zeros(len(R.pf)))
m = mod.build(R)
if lib == 'mini':
    out['check'] = sorted(v[0] for v in m.m.check(plan).violations)
else:
    out['check'] = sorted(v[0] for v in g.check(m, plan))
# R4: lots, minimum tickets, at most 15 names
c = R.c
lot, mn, w = np.maximum(c.lot, 1.0), c.min.astype(float), c.absinv + c.notional
m = mod.build(R)
if lib == 'mini':
    m.m.declare(m.buy, lot=lot, min_ticket=mn, max_names=15, weight=w)
    s = m.m.solve(method='round'); x = s[m.buy]
else:
    st, x = g.round_and_repair(m, lot, mn, 15, w)
out['repair'] = [int(np.sum(x > 1e-9)), bool(np.allclose(x / lot, np.round(x / lot))),
                 float(np.round(x.sum(), 6))]
print('@@' + json.dumps(out))
'''


def run(lib):
    code = CHILD.format(h=os.path.join(ROOT, 'harness'), r=ROOT, lib=lib)
    r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith('@@')]
    assert line, r.stderr[-2000:]
    return json.loads(line[0][2:])


@pytest.fixture(scope='module')
def ref():
    return run('mini')


@pytest.mark.parametrize('lib', ['poi', 'cvxpy'])
def test_glue_matches_minimal_layer(ref, lib):
    try:
        __import__({'poi': 'pyoptinterface', 'cvxpy': 'cvxpy'}[lib])
    except ImportError:
        pytest.skip(lib)
    out = run(lib)
    norm = lambda names: sorted({n.split('[')[0].split('.lo')[0].split('.hi')[0] for n in names})
    assert norm(out['explain']) == norm(ref['explain'])
    assert norm(out['check']) == norm(ref['check'])
    assert out['repair'][1] and out['repair'][0] <= 15
    assert out['repair'] == pytest.approx(ref['repair'], rel=1e-6)
