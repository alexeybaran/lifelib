"""The opening deals' z-spreads are deal data: calibrated once on the base path's market at
node 0 (``absmodel.build.calibrate_opening``) and carried to every path.  A path stressed from
node 0 (the core's stress path with ``stress_month=0``) therefore values the opening tranches
off their price -- it does not re-calibrate them to it (tenth-check review, M2)."""
import numpy as np
import pytest

import fixture
from absmodel import build as B


@pytest.fixture(scope='module')
def m0():
    """The fixture's deals, one hold run, the stress from node 0."""
    sp = {0: fixture.specs()[6]}
    return B.build_model(horizon=fixture.T, specs=sp, flow_candidates=True,
                         liabilities='annuity', scen_params=dict(stress_month=0),
                         deals=B.make_deals(fixture.T, opening=fixture.OPENING,
                                            offers=fixture.OFFERS, n_new=100))


def test_opening_spread_is_deal_data_valued_off_price_under_a_stress_from_node_0(m0):
    deals = m0.Path.Supplier.deals
    opening = [i for i in sorted(deals) if deals[i]['N0'] == 0]
    assert opening and all(deals[i]['zs'] is not None for i in opening)
    base = m0.Path[0].Supplier.tables()
    stress = m0.Path[fixture.STRESS].Supplier.tables()
    for i in opening:
        zs = np.asarray(deals[i]['zs'])
        price = np.asarray(deals[i]['price'])
        assert np.array_equal(base[i].zs, zs) and np.array_equal(stress[i].zs, zs)
        # the base path values the tranches at their price at node 0 (the calibration) ...
        assert np.allclose(base[i].V[:, 0], price, rtol=1e-10, atol=0)
        # ... the path stressed from node 0 does not (USD -150 bp, spreads +50 bp)
        assert np.all(np.abs(stress[i].V[:, 0] / price - 1.0) > 1e-4)
    # a new issue is priced on its own path at its issue: calibrated there, at par
    new = [i for i in sorted(deals) if deals[i]['N0'] > 0]
    for i in new:
        n0 = deals[i]['N0']
        assert deals[i].get('zs') is None
        assert np.allclose(stress[i].V[:, n0], 1.0, rtol=1e-10, atol=0)
