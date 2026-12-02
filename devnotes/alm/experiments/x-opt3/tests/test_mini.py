"""The minimal own layer (minlayer/mini.py) against hand-built matrices and almopt, and its
R2-R6 behaviour: named duals, label checks, soft rows, infeasibility explanation, plan check,
round-and-repair, determinism across processes."""
import hashlib
import os
import subprocess
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'harness'), ROOT]
from common import instance                       # noqa: E402  (adds ../x-opt2)
from cands import mini_m, highs_lowlevel_m, almopt_m   # noqa: E402
from minlayer.mini import Model                   # noqa: E402


@pytest.fixture(scope='module')
def inst():
    return instance(2000, 2000)


def run(mod, R):
    m = mod.build(R)
    st = mod.solve(m)
    return (st,) + tuple(mod.extract(m)) + (m,)


def test_equals_hand_built_and_almopt(inst):
    D, p, R, md = inst
    st, obj, xb, duals, m = run(mini_m, R)
    _, obj_h, xb_h, duals_h, _ = run(highs_lowlevel_m, R)
    _, obj_a, xb_a, duals_a, _ = run(almopt_m, R)
    assert st == 'Optimal'
    assert abs(obj - obj_h) <= 1e-9 * abs(obj_h) and abs(obj - obj_a) <= 1e-9 * abs(obj_a)
    assert np.allclose(xb, xb_a, atol=1e-7)         # same LP; matrix entries may differ in the last bit
    assert np.allclose(xb, xb_h, atol=1e-7)
    # the same binding rows by the same business names, same duals
    assert set(duals) == set(duals_a)
    for k in duals:
        assert duals[k] == pytest.approx(duals_a[k], rel=1e-9, abs=1e-12)
    assert 'kr[EUR,10y]' in duals


def test_labels_are_checked_not_aligned():
    m = Model()
    x = m.var('x', 4)
    a = x.sum(by=np.array([3, 1, 1, 9]))            # rows 1, 3, 9
    b = x.sum(by=np.array([1, 3, 3, 7]))            # rows 1, 3, 7 (same length)
    with pytest.raises(ValueError, match='labels differ'):
        a + b
    ok = x.sum(by=np.array([3, 1, 1, 9]), keys=[1, 3, 7, 9]) + \
        x.sum(by=np.array([1, 3, 3, 7]), keys=[1, 3, 7, 9])
    assert ok.labels == [1, 3, 7, 9]
    assert np.allclose(ok.terms[x.var].toarray(), [[1, 1, 1, 0], [1, 1, 1, 0],
                                                   [0, 0, 0, 1], [0, 0, 0, 1]])


def toy(infeasible=False):
    m = Model()
    buy = m.var('buy', 3, labels=['A', 'B', 'C'])
    issuer = np.array([0, 0, 1])
    m.subject_to('budget', buy.sum() <= 10.0)
    m.subject_to('issuer', buy.sum(by=issuer, names=lambda k: f'iss{k}') <= 6.0, relax=5.0)
    m.subject_to('target', np.array([1.0, 2.0, 3.0]) @ buy == 25.0, soft=0.1, band=3.0)
    if infeasible:
        m.subject_to('floor', buy.sum() >= 12.0, relax=1.0)
    m.minimize(cost=np.array([1.0, 1.5, 0.5]) @ buy)
    return m, buy


def test_soft_duals_and_check():
    m, buy = toy()
    s = m.solve()
    assert s.status == 'Optimal'
    names = [b[0] for b in s.binding()]
    assert 'issuer[iss1]' in names or 'issuer[iss0]' in names
    use = s.soft_use()
    assert all(u[0].startswith('target[') for u in use)
    chk = m.check({'buy': np.array([5.0, 3.0, 0.0])})   # issuer 0 at 8 > 6
    v = {n: a for n, side, a in chk.violations}
    assert v['issuer[iss0]'] == pytest.approx(2.0)


def test_infeasible_is_explained_by_name():
    m, buy = toy(infeasible=True)
    s = m.solve()
    assert s.status == 'Infeasible'
    _, viol = s.relaxation
    assert viol and viol[0][0] in ('floor', 'budget')   # the cheapest rows to relax


def test_round_and_repair_lots():
    m, buy = toy()
    m.declare(buy, lot=np.array([2.0, 2.0, 4.0]))
    s = m.solve(method='round')
    x = s[buy]
    assert np.allclose(x / np.array([2.0, 2.0, 4.0]), np.round(x / np.array([2.0, 2.0, 4.0])))


CHILD = '''
import sys, hashlib, numpy as np
sys.path[:0] = [{h!r}, {r!r}]
from common import instance
from cands import mini_m
D, p, R, md = instance(2000, 2000)
m = mini_m.build(R); mini_m.solve(m); obj, xb, d = mini_m.extract(m)
print(hashlib.sha256(np.ascontiguousarray(xb).tobytes()).hexdigest(), repr(obj))
'''


def test_bit_reproducible_across_processes():
    code = CHILD.format(h=os.path.join(ROOT, 'harness'), r=ROOT)
    outs = {tuple(subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                           env=dict(os.environ, PYTHONHASHSEED=str(s))).stdout.split()[-2:])
            for s in (1, 2)}
    assert len(outs) == 1 and len(next(iter(outs))) == 2 and len(next(iter(outs))[0]) == 64
