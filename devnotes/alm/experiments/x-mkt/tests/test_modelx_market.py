"""The context Market in live modelx: same numbers as dv01_sec's scalar Market, and one
context object read by both the liability Cells and the asset kernel."""
import sys
from pathlib import Path

import numpy as np
import pytest

mx = pytest.importorskip('modelx')
sys.setrecursionlimit(20_000)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'model'))
import build_mkt  # noqa: E402


@pytest.fixture(scope='module')
def models():
    a = build_mkt.build_model('scalar', model_name='TScalar')
    b = build_mkt.build_model('context', 'monthly', model_name='TContext', assets=True)
    yield a, b
    a.close()
    b.close()


def test_market_cells_match_scalar_market(models):
    a, b = models
    for as_of, k in ((0, -1), (12, -1), (12, 3), (37, 11)):
        ma, mb = a.Market[as_of, 1, k], b.Market[as_of, 1, k]
        for m in (0, 1, 7, 60, 361, 900):
            assert mb.price(as_of + m) == pytest.approx(ma.price(as_of + m), rel=1e-14)
        for ten, fwd in ((12, as_of), (60, as_of + 30), (120, as_of + 200)):
            assert mb.rate(ten, fwd) == pytest.approx(ma.rate(ten, fwd), rel=1e-12)
        if as_of > 5:      # observed fixing before the cut
            assert mb.rate(60, 3) == pytest.approx(ma.rate(60, 3), rel=1e-13)


def test_liability_and_assets_share_the_context(models):
    a, b = models
    pv_a = a.Outer.base_liability_pv(11, 1)
    pv_b = b.Outer.base_liability_pv(11, 1)
    assert pv_b == pytest.approx(pv_a, rel=1e-13)
    ctx = b.Market[12, 1, -1].context()
    vals = b.Assets.values(12, 1, -1)
    assert b.Market[12, 1, -1].context() is ctx           # one cached context per item
    # the kernel's per-flow discount factors are the liability's price() quotes
    rp, fm, fa = b.Assets.row_ptr, b.Assets.flow_month, b.Assets.flow_amt
    by_hand = sum(fa[p] * b.Market[12, 1, -1].price(int(fm[p])) for p in range(rp[0], rp[1])
                  if fm[p] > 12)
    assert vals[0] == pytest.approx(by_hand, rel=1e-14)
    up = b.Assets.values(12, 1, 5)
    assert np.all(up <= vals + 1e-15)
