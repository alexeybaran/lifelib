"""Mutation testing of x-opt5's layer: apply one mutant to a fresh copy of the experiment, run
the test suite, record the outcome.  Copies live under revopt5-scratch/mut (never the repo)."""
import json
import os
import shutil
import subprocess
import sys

S = '/home/user/alm_build/revopt5-scratch'
SRC = f'{S}/exp/x-opt5'
MUTANTS = [
    ('M1 scalar row: <= and >= swapped (pulp._add_row)', 'almopt/pulp.py',
     "lo = -INF if scal.sense == LpConstraintLE else rhs",
     "lo = -INF if scal.sense == LpConstraintGE else rhs"),
    ('M2 scalar row: sign of rhs flipped (pulp._add_row)', 'almopt/pulp.py',
     "rhs = -float(scal.constant)", "rhs = float(scal.constant)"),
    ('M3 pi without the sense factor (pulp._group_pi)', 'almopt/pulp.py',
     "d = sol.m.sense * sol.res.row_dual[s:e]", "d = sol.res.row_dual[s:e]"),
    ('M4 dj without the sense factor (pulp._take)', 'almopt/pulp.py',
     "b.dj = self.sense * cd[b.start:b.start + b.n]", "b.dj = cd[b.start:b.start + b.n]"),
    ('M5 scalar a - b computed as a + b (LpAffineExpression.__sub__)', 'almopt/pulp.py',
     "return self.copy().addInPlace(o, -1)", "return self.copy().addInPlace(o, 1)"),
    ('M6 scalar comparison constant sign (LpAffineExpression._cmp)', 'almopt/pulp.py',
     "c.constant = self.constant - o", "c.constant = self.constant + o"),
    ('M7 upBound of variable dicts dropped (pulp._var_dict)', 'almopt/pulp.py',
     "blk = _new_block(name, ix, lowBound, upBound, cat)\n    blk.keys, blk.dims",
     "blk = _new_block(name, ix, lowBound, None, cat)\n    blk.keys, blk.dims"),
    ('M8 all column upper bounds dropped (lp._columns)', 'almopt/lp.py',
     "ub[b.start:b.start + b.n] = resolve_bound(b.ub, b.ix, b.n, m)",
     "ub[b.start:b.start + b.n] = np.inf"),
    ('M9 engine: >= rows become <= (model._normalise)', 'almopt/model.py',
     "            if con.sense == '>=':\n                return p, c, np.full(p.R, INF)",
     "            if con.sense == '>=':\n                return p, np.full(p.R, -INF), c"),
    ('M10 engine: Expr a - b == a + b (expr.__sub__)', 'almopt/expr.py',
     "return self + (-1.0) * self._coerce(other)", "return self + self._coerce(other)"),
    ('M11 soft-row slack sign flipped (lp._rows)', 'almopt/lp.py',
     "V_.append(np.full(R, sgn))", "V_.append(np.full(R, -sgn))"),
    ('M12 slack of >= rows reported as hi - act (pulp._group_slack)', 'almopt/pulp.py',
     "    elif g.sense in ('>=', '=='):\n        v = act - lo",
     "    elif g.sense in ('>=', '=='):\n        v = hi - act"),
    ('M13 lowBound setter writes upper bound (LpVariable)', 'almopt/pulp.py',
     "lowBound = property(lambda s: s._bound('lb'), lambda s, v: s._set_bound('lb', v))",
     "lowBound = property(lambda s: s._bound('lb'), lambda s, v: s._set_bound('ub', v))"),
    ('M14 thread retry removed (lp.run)', 'almopt/lp.py',
     "        h.setOptionValue('threads', 0)\n        h.run()",
     "        pass"),
    ('M15 objective constant dropped (lp._objective)', 'almopt/lp.py',
     "lp.obj_const[k] = float(p.const.sum())", "lp.obj_const[k] = 0.0"),
    ('M16 integrality not passed to HiGHS (lp._columns)', 'almopt/lp.py',
     "                it[b.start:b.start + b.n] = 1", "                it[b.start:b.start + b.n] = 0"),
]

env = dict(os.environ, ALMOPT_KERNEL='/root/alm_build/x-opt5/kernel', ALMOPT_SKIP_SPEED='1',
           PULP3_PY='/root/alm_build/x-opt5/venvpulp3/bin/python', PYTHONDONTWRITEBYTECODE='1')
PY = '/root/alm_build/x-opt5/venv313/bin/python'
res = []
sel = sys.argv[1:] or None
for i, (name, f, old, new) in enumerate(MUTANTS):
    if sel and name.split()[0] not in sel:
        continue
    dst = f'{S}/mut/x-opt5'
    shutil.rmtree(f'{S}/mut', ignore_errors=True)
    os.makedirs(f'{S}/mut')
    for d in ('x-mkt', 'x-opt'):
        os.symlink(f'{S}/exp/{d}', f'{S}/mut/{d}')
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns('__pycache__', 'results'))
    p = f'{dst}/{f}'
    txt = open(p).read()
    assert txt.count(old) == 1, (name, txt.count(old))
    open(p, 'w').write(txt.replace(old, new))
    r = subprocess.run([PY, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests'],
                       cwd=dst, env=env, capture_output=True, text=True, timeout=900)
    tail = r.stdout.strip().splitlines()
    summ = tail[-1] if tail else r.stderr[-300:]
    failed = sorted({l.split('::')[0].replace('FAILED ', '') for l in tail
                     if l.startswith('FAILED') or l.startswith('ERROR')})
    res.append(dict(mutant=name, summary=summ, files=failed))
    print(name, '->', summ, failed, flush=True)
json.dump(res, open(f'{S}/mutation_results.json', 'w'), indent=1)
shutil.rmtree(f'{S}/mut', ignore_errors=True)
