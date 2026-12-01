"""Unit tests of premsolve against closed forms (run: python -m pytest -q test_premsolve.py)."""
import math
import premsolve as ps


def test_brent_smooth():
    r = ps.root(lambda x: x ** 3 - 2.0, 0.0, 3.0, xtol=1e-13)
    assert r.status == 'converged' and abs(r.x - 2 ** (1 / 3)) < 1e-12


def test_jump_reported():
    r = ps.root(lambda x: (1.0 if x > 1.3 else -1.0) + 0.01 * x, 0.0, 3.0, xtol=1e-12)
    assert r.status == 'jump' and abs(r.x - 1.3) < 1e-11 and abs(r.fx) > 0.9


def test_no_sign_change():
    r = ps.root(lambda x: x * x + 1.0, -1.0, 2.0)
    assert r.status == 'no_sign_change' and r.evaluations == 2
    try:
        r.value()
    except ps.SolveError as e:
        assert e.result is r
    else:
        raise AssertionError


def test_affine_and_check():
    r = ps.root_affine(lambda x: 3.0 * x - 1.0, 0.0, 1.0)
    assert r.status == 'converged' and r.evaluations == 3 and abs(r.x - 1 / 3) < 1e-15
    r = ps.root_affine(lambda x: x * x - 0.5, 0.0, 1.0)
    assert r.status == 'affine_check_failed'


def test_lockstep_matches_scalar():
    targets = [0.1 * k + 0.05 for k in range(20)]
    F = lambda xs: [math.exp(x) - math.exp(t) for x, t in zip(xs, targets)]
    rs = ps.roots(F, [0.0] * 20, [3.0] * 20, xtol=1e-12)
    for r, t in zip(rs, targets):
        assert r.status == 'converged' and abs(r.x - t) < 1e-11


def test_lockstep_jump_and_no_sign():
    F = lambda xs: [(1.0 if xs[0] > 0.7 else -1.0), xs[1] ** 2 + 1]
    a, b = ps.roots(F, [0.0, 0.0], [1.0, 1.0], xtol=1e-12)
    assert a.status == 'jump' and abs(a.x - 0.7) < 1e-11
    assert b.status == 'no_sign_change'


def test_irr():
    cf = [-100.0] + [0.0] * 11 + [110.0]
    r = ps.irr(cf)
    assert abs(r.x - 0.10) < 1e-10
def test_irr_bracketed():
    import premsolve as ps
    assert ps.irr_bracketed(lambda r: -1.0 - r, -0.5, 1.0)[2] == 'below_range'
    t = ps.irr_bracketed(lambda r: 0.1 - r, -0.5, 1.0)
    assert t[2] == 'converged' and abs(t[0] - 0.1) < 1e-12
