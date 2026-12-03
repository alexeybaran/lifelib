"""Compatibility with real PuLP: mandates written once (tests/compat/models.py) and run by
real PuLP and by almopt.pulp from the same source text (the module is the only switch).

* classic syntax (PuLP 2.x/3.x: ``LpVariable.dicts``, ``LpStatus``): real PuLP 3.3 runs in its
  own interpreter (``PULP3_PY``, default ~/alm_build/x-opt5/venvpulp3) with HiGHS and with CBC;
* PuLP 4's spelling (``prob.add_variable_dicts``, ``prob.constraints()``): real PuLP 4 in this
  interpreter.

Compared: status, objective; variable values where the optimum is unique; duals (``pi``)
where they are unique (CBC's and PuLP 4's convention: change of the objective per unit of
right-hand side, in the problem's sense); ``slack`` (PuLP 4's and PuLP 3 + HiGHS's
convention: distance to the bound, >= 0 when the row holds).  Also: the cookbook's fast form
reaches the optimum of the element-by-element PuLP text run by real PuLP."""
import json
import os
import subprocess
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import almopt.pulp as ap                                     # noqa: E402
from compat import models                                    # noqa: E402

PULP3 = os.environ.get('PULP3_PY', os.path.expanduser('~/alm_build/x-opt5/venvpulp3/bin/python'))
UNIQUE_X = {'whiskas', 'transport', 'keyrate', 'credit', 'knapsack', 'elastic'}
UNIQUE_PI = {'whiskas', 'transport', 'keyrate', 'cashflow', 'elastic'}


@pytest.fixture(scope='module')
def pulp3():
    if not os.path.exists(PULP3):
        pytest.skip(f'no PuLP 3 interpreter at {PULP3} (set PULP3_PY)')
    out = {}
    for s in ('HiGHS', 'CBC'):
        r = subprocess.run([PULP3, os.path.join(HERE, 'compat', 'runner.py'), s,
                            *models.CLASSIC], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[-2000:]
        out[s] = json.loads(r.stdout)
    assert out['HiGHS']['_version'].startswith(('2.', '3.')), out['HiGHS']['_version']
    return out


def close(a, b, tol=1e-7):
    return abs(a - b) <= tol * max(1.0, abs(b))


@pytest.mark.parametrize('name', models.CLASSIC)
def test_same_text_as_pulp3(pulp3, name):
    me = models.run(ap, name)
    for solver in ('HiGHS', 'CBC'):
        ref = pulp3[solver][name]
        assert 'error' not in ref, ref
        assert me['status'] == ref['status'], (solver, me['status'], ref['status'])
        if me['status'] != ap.LpStatusOptimal:
            continue
        tol = 1e-7 if solver == 'HiGHS' else 1e-6           # CBC's own tolerance
        assert close(me['objective'], ref['objective'], tol), (solver, me['objective'],
                                                                ref['objective'])
    if me['status'] != ap.LpStatusOptimal:
        assert ap.LpStatus[me['status']] in ('Infeasible', 'Unbounded')
        return
    h, c = pulp3['HiGHS'][name], pulp3['CBC'][name]
    if name in UNIQUE_X:
        for k, v in me['values'].items():
            assert abs(v - h['values'][k]) <= 1e-6 * max(1, abs(v)), (k, v, h['values'][k])
    assert set(me['duals']) == set(c['duals'])
    for k, (pi, slack) in me['duals'].items():
        if name in UNIQUE_PI:
            assert abs(pi - c['duals'][k][0]) <= 1e-6 * max(1, abs(pi)), (k, pi, c['duals'][k])
        if name in UNIQUE_X:
            assert abs(slack - h['duals'][k][1]) <= 1e-6 * max(1, abs(slack)), \
                (k, slack, h['duals'][k])


@pytest.mark.parametrize('name', models.PULP4)
def test_same_text_as_pulp4(name):
    pulp = pytest.importorskip('pulp')
    if not pulp.__version__.startswith('4.'):
        pytest.skip(f'PuLP {pulp.__version__} is not PuLP 4')
    ref = models.run(pulp, name, pulp.HiGHS(msg=False))
    me = models.run(ap, name)
    assert me['status'] == ref['status'] == 1
    assert close(me['objective'], ref['objective'])
    for k, v in me['values'].items():
        assert abs(v - ref['values'][k]) <= 1e-6 * max(1, abs(v)), k
    for k, (pi, slack) in me['duals'].items():
        assert abs(pi - ref['duals'][k][0]) <= 1e-7 * max(1, abs(pi)), k
        assert abs(slack - ref['duals'][k][1]) <= 1e-7 * max(1, abs(slack)), k


def test_pulp4_result_object():
    """PuLP 4: ``prob.solve()`` returns a result with ``.status``; PuLP 3: the status code."""
    prob, _ = models.whiskas4(ap)
    r = prob.solve()
    assert r == ap.LpStatusOptimal and r.status == ap.LpSolveStatus.Optimal
    assert ap.LpStatus[prob.status] == 'Optimal' and close(r.objective, 0.52)
    assert prob.get_constraint_by_name('PercentagesSum').pi == pytest.approx(0.001)
    assert [c.name for c in prob.constraints()] == list(prob.constraints)


def test_fast_form_equals_pulp4_literal_text():
    """MANDATE-API.md §1: the cookbook's key-rate mandate (right column) reaches the optimum
    that real PuLP 4 finds for the literal text (left column), with the same issuer duals."""
    pulp = pytest.importorskip('pulp')
    if not pulp.__version__.startswith('4.'):
        pytest.skip(f'PuLP {pulp.__version__} is not PuLP 4')
    from cookbook import data, keyrate
    b = data.bonds()
    q = data.book(b)
    lit, _ = models.keyrate4(pulp, b, q)
    stats = lit.solve(pulp.HiGHS(msg=False))
    fast = keyrate.mandate(b, q, data.liabilities(b, q))
    r = fast.solve()
    assert r.status == stats.status == pulp.LpSolveStatus.Optimal
    assert close(fast.objective.value(), lit.objective.value(), 1e-6)
    for k, pi in zip(np.unique(b.issuer), fast.get_constraint_by_name('issuer').pi):
        assert abs(lit.get_constraint_by_name(f'issuer_{k}').pi - pi) < 1e-6


def test_fast_form_reaches_the_literal_optimum(pulp3):
    """The cookbook's fast forms (dicts over an Table, lpDot, by=) reach the optimum that
    real PuLP finds for the element-by-element text of the same mandate."""
    from cookbook import data, keyrate, cashflow, credit
    b = data.bonds()
    q = data.book(b)
    fast = {'keyrate': keyrate.mandate(b, q, data.liabilities(b, q)),
            'cashflow': cashflow.mandate(b, data.liabilities()),
            'credit': credit.mandate(data.bonds(20))}
    for name, prob in fast.items():
        prob.solve()
        assert ap.LpStatus[prob.status] == 'Optimal'
        ref = pulp3['HiGHS'][name]['objective']
        assert close(ap.value(prob.objective), ref), (name, ap.value(prob.objective), ref)


def test_literal_and_fast_forms_build_the_same_rows():
    """The literal text on almopt.pulp and the fast form give the same optimum and duals."""
    from cookbook import data, keyrate
    b = data.bonds()
    q = data.book(b)
    lit, _ = models.keyrate(ap, b, q)
    lit.solve()
    fast = keyrate.mandate(b, q, data.liabilities(b, q))
    fast.solve()
    assert close(ap.value(lit.objective), ap.value(fast.objective), 1e-6)
    issuers = np.unique(b.issuer)
    pis = fast.constraints['issuer'].pi
    for k, p in zip(issuers, pis):
        assert abs(lit.constraints[f'issuer_{k}'].pi - p) < 1e-6
    assert abs(lit.constraints['turnover'].pi - fast.constraints['turnover'].pi) < 1e-6


def test_after_real_pulp_in_the_same_process():
    """Real PuLP 4 started HiGHS's thread scheduler with its own thread count; almopt's solves
    afterwards (threads=1) fall back to the existing scheduler instead of failing."""
    pulp = pytest.importorskip('pulp')
    if not pulp.__version__.startswith('4.'):
        pytest.skip('needs PuLP 4')
    q = pulp.LpProblem('q', pulp.LpMaximize)
    y = q.add_variable('y', 0, 1)
    q += y
    q.solve(pulp.HiGHS(msg=False))
    p = ap.LpProblem('m', ap.LpMaximize)
    g = p.add_variable_matrix('grid', (['A', 'B'], [1, 2]), lowBound=0, upBound=1)
    p += g[0][1] + 2 * g[1][0], 'obj'
    r = p.solve()
    assert r.status == ap.LpSolveStatus.Optimal and p.objective.value() == 3.0
    assert g[0][1].name == 'grid_A_2' and [[v.varValue for v in row] for row in g] == \
        [[0.0, 1.0], [1.0, 0.0]]
