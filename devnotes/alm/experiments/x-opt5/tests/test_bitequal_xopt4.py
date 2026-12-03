"""The standard mandate written in the PuLP surface builds the same LP as X-OPT4's surface
(ref/almopt_xopt4, a copy of x-opt4/almopt): identical arrays (costs, bounds, row bounds,
CSC matrix), bit-equal plans -- one-shot, with column pricing, per-unit sells, a ladder in
the base currency, round-and-repair, and through Decider(reproducibility='exact' | 'fast')
on a sequence of decisions."""
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'ref')]

from almopt import decision as dc, xmandate as xn               # noqa: E402
from almopt_xopt4 import xmandate as xo                          # noqa: E402

LP_ARRAYS = ('cost', 'tb', 'col_lb', 'col_ub', 'row_lo', 'row_hi', 'A_indptr', 'A_indices',
             'A_data')


@pytest.fixture(scope='module')
def inst():
    i = dc.Instance(1500, 3000)
    return i, dc.evaluate_pool(i.prepare(), i.path, 0, i.edges), i.state(), i.target(), i.mkt()


VARIANTS = [(dict(), 0, 'lp'), (dict(), 200, 'lp'), (dict(sell_granularity='unit'), 0, 'lp'),
            (dict(sell_granularity='unit'), 200, 'lp'), (dict(ladder_by_ccy=False), 0, 'lp'),
            (dict(max_new_names=30, lots=True, min_ticket=True), 0, 'round'),
            (dict(fx_conversion=False), 0, 'lp')]


@pytest.mark.parametrize('kw,k0,method', VARIANTS)
def test_same_lp_and_bit_equal_plan(inst, kw, k0, method):
    i, ca, st, lt, mk = inst
    a = xn.decide(xn.default_mandate(**kw), st, ca, lt, mk, pricing=k0, method=method, keep=True)
    b = xo.decide(xo.default_mandate(**kw), st, ca, lt, mk, pricing=k0, method=method, keep=True)
    la, lb = a.diagnostics['_model'][3].lp, b.diagnostics['_model'][3].lp
    for k in LP_ARRAYS:
        assert np.array_equal(getattr(la, k), getattr(lb, k)), k
    assert xn.plan_digest(a) == xo.plan_digest(b)
    assert a.objective == b.objective and a.objective_parts == b.objective_parts
    assert a.diagnostics['binding'] == b.diagnostics['binding']
    assert a.diagnostics['soft'] == b.diagnostics['soft']


@pytest.mark.parametrize('repro,k0', [('exact', 0), ('fast', 0), ('fast', 200)])
def test_decider_sequences_bit_equal(inst, repro, k0):
    """A sequence of decisions (funding amounts change the cash) through both layers'
    Deciders gives bit-equal plans decision by decision."""
    i, ca, st, lt, mk = inst
    from dataclasses import replace
    dn = xn.Decider(xn.default_mandate(), reproducibility=repro, pricing=k0)
    do = xo.Decider(xo.default_mandate(), reproducibility=repro, pricing=k0)
    for f in (1.0, 0.95, 1.05, 1.1, 0.9):
        s = replace(st, cash=st.cash * f)
        a, b = dn.decide(s, ca, lt, mk), do.decide(s, ca, lt, mk)
        assert xn.plan_digest(a) == xo.plan_digest(b), f
    assert dn.session.stats == do.session.stats


def test_no_sales_works(inst):
    """allow_sales=False (an empty sell space) crashed X-OPT4's expand; fixed here."""
    i, ca, st, lt, mk = inst
    p = xn.decide(xn.default_mandate(allow_sales=False), st, ca, lt, mk)
    assert p.status in ('optimal', 'relaxed') and len(p.sell_units) == 0
