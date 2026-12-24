"""The production build reads economic hints, without replaying a historical column map."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np

import benchmark
from current import PRODUCTS, settings


def test_current_build_uses_full_exports_and_fresh_discovery():
    for name, case in PRODUCTS.items():
        assert 'quantities' not in case['planner'] and 'copies' not in case
        unchanged = deepcopy(case)
        months, options, scan = settings(case)
        assert case == unchanged
        assert months == case['planner']['months']
        assert 'quantities' not in options
        if scan:
            assert scan['planner']['bound_override'] == options['bound_override']
            assert list(scan['planner']['quantities']) == [scan['planner']['first_at_or_below']]
        assert bool(scan) == (name in ('WP_UK_SEC', 'ULB_UK_SEC'))


def test_bind_only_the_required_policy_inputs():
    _, options, _ = settings(PRODUCTS['IP_UK_SEC'])
    assert options['binding_scope'] == 'policy'
    assert options['fuse_reductions'] is True
    assert options['bind_keyed_inputs'] and 'memoized_keys' not in options
    assert 'bind_monthly_inputs' not in settings(PRODUCTS['Term_US_SEC'])[1]


def test_ulb_supplies_only_fund_exhaustion_dates(monkeypatch):
    _, options, scan = settings(PRODUCTS['ULB_UK_SEC'])
    for planner in (options, scan['planner']):
        assert 'bind_horizon' not in planner
        assert planner['bound_override'] == 'fund_exhaust_mth'

    def prepared(space, provisional):
        np.testing.assert_array_equal(provisional, [25] * 4)

        def find(starts, threshold):
            np.testing.assert_array_equal(starts, [2, 0, 0, 0])
            assert threshold == 0.005
            return np.array([3, 10, 23, -1])

        return SimpleNamespace(first_at_or_below=find)

    monkeypatch.setattr(benchmark.importlib, 'import_module',
                        lambda name: SimpleNamespace(PreparedLoop=prepared))
    data = SimpleNamespace(duration_mth=lambda: np.array([-2, 5, 1, 0]),
                           age_at_entry=lambda: np.array([58] * 4))
    projection = SimpleNamespace(omega_age=60, depletion_threshold=0.005)
    model = SimpleNamespace(Data=data, Projection=projection)
    np.testing.assert_array_equal(benchmark.bound_fund_dates('ULB_UK_SEC', 'Demo', model),
                                  [1, 15, 25, 25])
