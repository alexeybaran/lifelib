"""Compiled decision kernel against the reference (xo.ue.evaluate): flow books, term books
(no flow table) and their materialised cohorts; pool composition and determinism."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import fastev, pool                        # noqa: E402
from xo import gen, ue, market                         # noqa: E402

FIELDS = ('v', 'vcash', 'vccy', 'kr', 'krd', 'lad', 'carry', 'vd', 'notional', 'cost', 'live')


def same(e1, e2, rtol=1e-12):
    for k in FIELDS:
        a, b = np.asarray(getattr(e1, k), float), np.asarray(getattr(e2, k), float)
        assert a.shape == b.shape, k
        scale = max(1.0, float(np.nanmax(np.abs(b))) if b.size else 1.0)
        assert np.allclose(a, b, rtol=0, atol=rtol * scale, equal_nan=True), (k, np.nanmax(np.abs(a - b)))


@pytest.fixture(scope='module')
def inst():
    return gen.Instance(N=800, M=1000, n_swaps=40)


def test_compiled():
    assert fastev.COMPILED, 'build the kernel: python build_kernel.py'


@pytest.mark.parametrize('a', [0, 12, 60])
def test_flow_books(inst, a):
    b = inst.open_book
    same(fastev.eval_book(b, inst.path, a, inst.edges),
         ue.evaluate(b, inst.path, a, inst.edges, float_off='nan'))
    lb = inst.liab.book
    same(fastev.eval_book(lb, inst.path, a, inst.edges), ue.evaluate(lb, inst.path, a, inst.edges))


@pytest.mark.parametrize('M', [100, 1000, 5000])
def test_term_pool_equals_materialised(inst, M):
    uni = pool.universe_for(2, M)
    a = 24
    tb = pool.make_pool(uni, inst.path, a, M, seed=3)
    assert tb.nu == M
    book = pool.to_book(tb, np.arange(tb.nu))
    same(fastev.eval_terms(tb, inst.path, a, inst.edges), ue.evaluate(book, inst.path, a, inst.edges))
    # selected rows: a cohort valued later (flows) agrees with the terms at the same date
    rows = np.arange(0, tb.nu, 7)
    coh = pool.to_book(tb, rows)
    e = ue.evaluate(coh, inst.path, a + 12, inst.edges)
    ef = fastev.eval_terms(tb, inst.path, a + 12, inst.edges)
    assert np.allclose(e.v, ef.v[rows], atol=1e-12, equal_nan=True)


def test_pool_deterministic_and_distinct(inst):
    uni = pool.universe_for(2, 10000)
    t1 = pool.make_pool(uni, inst.path, 12, 10000, seed=1)
    t2 = pool.make_pool(uni, inst.path, 12, 10000, seed=1)
    assert np.array_equal(t1.l_cpn, t2.l_cpn) and np.array_equal(t1.u_issuer, t2.u_issuer)
    h = pool.terms_hash(t1)
    assert len(np.unique(h)) == t1.nu
