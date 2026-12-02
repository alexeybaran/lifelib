"""The library on its own: the generic engine fed by the standard formulas equals the fused entry
point bit for bit, equals the oracle, does not depend on threads, and takes user rates."""
import numpy as np
import pytest

import market as M
import oracle as O
import params as P
import pool as PL
from loanlib import api

CP = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
CD = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
CS = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])


def rel(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


@pytest.fixture(scope='module')
def case():
    pool = PL.make_pool(14, seed=5)
    lnp = M.curves(2)
    mr, idx, _ = M.view(lnp, -1)
    return pool, lnp, mr[None, :].copy(), idx[None, :].copy()


@pytest.mark.parametrize('cdr_mult', [1.0, 30.0])
def test_fused_equals_tables_and_oracle(case, cdr_mult):
    pool, lnp, mr1, idx1 = case
    cd = CD.copy()
    cd[0] *= cdr_mult
    st = api.fresh_state(pool, P.LAG)
    f = api.project_fused(pool, 0, st, mr1, idx1, CP, cd, CS, P.LAG, save_v=P.VDATES, chunk=4)
    s = api.project_split(pool, 0, st, mr1, idx1, CP, cd, CS, P.LAG, save_v=P.VDATES, chunk=4)
    c = api.project_chunked(pool, 0, st, mr1, idx1, CP, cd, CS, P.LAG, save_v=P.VDATES, chunk=4)
    for a, b in zip(f, s):
        assert np.array_equal(a, b)
    for a, b in zip(f, c):
        assert np.array_equal(a, b)
    ref = O.run(pool, lnp, O.Standard(default={'cdr_base': cd[0]}), dates=(60,), shocks=range(-1, 5))
    assert max(rel(f[0][0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS)) < 1e-12
    # the six views of a date in one pass, from the states the path run saved
    q = P.VDATES.index(60)
    live = ref['cond'][(60, -1)]['live']
    views = M.date_views(lnp, 60)
    sub, stv = api.take(pool, live), api.state_at(f[1], f[2], q, live)
    mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
    a = api.project_fused(sub, 60, stv, mrv, idxv, CP, cd, CS, P.LAG, chunk=3)[0]
    b = api.project_split(sub, 60, stv, mrv, idxv, CP, cd, CS, P.LAG, chunk=3)[0]
    assert np.array_equal(a, b)
    for k in range(6):
        e = ref['cond'][(60, k - 1)]['rows']
        assert max(rel(a[k, 0, j], e[r]) for j, r in enumerate(O.ROWS)) < 1e-12


def test_threads_do_not_change_bits(case):
    pool, lnp, mr1, idx1 = case
    st = api.fresh_state(pool, P.LAG)
    one = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES, chunk=3)
    four = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES, chunk=3,
                             threads=4)
    for a, b in zip(one, four):
        assert np.array_equal(a, b)


def test_user_rates_by_age_and_per_loan(case):
    """A user's CPR/CDR by age (one table row, column = age) and a per-loan table."""
    pool, lnp, mr1, idx1 = case
    n = len(pool['bal0'])
    st = api.fresh_state(pool, P.LAG)
    cpr = [0.10 * min(1.0, a / 24.0) for a in range(P.NAGE)]
    cdr = [0.01 * min(1.0, a / 48.0) for a in range(P.NAGE)]
    smm = np.array([[[1 - (1 - c) ** (1 / 12) for c in cpr]]])
    mdr = np.array([[[1 - (1 - c) ** (1 / 12) for c in cdr]]])
    sev = api.severity(pool, CS)
    zero = np.zeros(n, np.int64)
    rows, _ = api.project_tables(pool, 0, st, idx1, smm, mdr, sev, P.LAG, zero, pool['age0'],
                                 zero, pool['age0'])
    ref = O.run(pool, lnp, O.ByAge(cpr=cpr, cdr=cdr), dates=())
    assert max(rel(rows[0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS)) < 1e-12
    # per-loan tables (here: random rates) through the oracle's Tables model
    rng = np.random.default_rng(1)
    t_smm = rng.uniform(0, 0.02, (n, 1, P.NW))
    t_mdr = rng.uniform(0, 0.002, (n, 1, P.NW))
    rows, _ = api.project_tables(pool, 0, st, idx1, t_smm, t_mdr, sev, P.LAG)
    ref = O.run(pool, lnp, O.Tables([t_smm[:, 0].tolist()], t_mdr[:, 0].tolist()), dates=())
    assert max(rel(rows[0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS)) < 1e-12


def test_buckets_are_exact_for_singletons(case):
    """With one loan per bucket the representative reproduces the loan's own rates."""
    pool, lnp, mr1, idx1 = case
    rep_p, gp, rep_d, gd = api.buckets(pool)
    if len(rep_p['bal0']) == len(pool['bal0']) and len(rep_d['bal0']) == len(pool['bal0']):
        st = api.fresh_state(pool, P.LAG)
        smm, mdr, _ = api.grouped_tables(rep_p, rep_d, 0, rep_p['cpn0'],
                                         np.zeros(len(rep_p['bal0'])), mr1, idx1, CP, CD, P.LAG)
        g, _ = api.project_tables(pool, 0, st, idx1, smm, mdr, api.severity(pool, CS), P.LAG, gp,
                                  None, gd, None)
        f = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG)[0]
        assert rel(g, f) < 1e-9
