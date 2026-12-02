"""A small deterministic two-currency ScenarioSet on a whole-day tenor grid, for oracle tests:
QuantLib curves can be built on exactly the same nodes (dates), so parity is to rounding.

Roles: USD.OIS, USD.IDX3M, EUR.OIS, EUR.IDX3M, EUR.USDcsa (EUR under a USD CSA: carries the
basis), A.CORP.USD (continuous spread over USD.OIS).  FX is stored as the quote for the spot
date ('quote' convention); the spot date is two business days on the joint calendar."""
import math

import numpy as np

from almcore import marketlib as mkl, scenariolib as scl
from almcore.assetlib import Conventions, sched

GRID_DAYS = np.array([0, 7, 30, 91, 182, 273, 365, 547, 730, 1095, 1460, 1825, 2190, 2555,
                      2920, 3285, 3650, 4380, 5475, 7300, 9125, 10950, 14600, 18250, 21900])
BASE = 45657          # 2024-12-31
S_SPOT = 1.0850
JOINT = ("TARGET", "UnitedStates.Settlement")
INDICES = (mkl.IndexDef('USD3M', 'USD.IDX3M', 'USD', 'UnitedStates.Settlement'),
           mkl.IndexDef('EUR3M', 'EUR.IDX3M', 'EUR', 'TARGET'))


def ns(t, b0, b1, b2, tau):
    t = np.maximum(t, 1e-9)
    x = t / tau
    f = (1.0 - np.exp(-x)) / x
    return b0 + b1 * f + b2 * (f - np.exp(-x))


def node_zeros(shift_usd=0.0, shift_eur=0.0):
    t = GRID_DAYS / 365.0
    usd = ns(t, 0.042, -0.006, 0.012, 2.0) + shift_usd
    eur = ns(t, 0.027, -0.004, 0.009, 2.5) + shift_eur
    basis = -0.0018 * (1.0 - np.exp(-t / 4.0)) - 0.0004
    spread = 0.009 + 0.002 * (1 - np.exp(-t / 5.0))
    return np.vstack([usd, usd + 0.0022 + 0.0006 * (1 - np.exp(-t / 3.0)),
                      eur, eur + 0.0019 + 0.0004 * (1 - np.exp(-t / 3.0)), eur + basis, spread])


ROLES = (scl.CurveRole('USD.OIS', 'disc', 'USD'),
         scl.CurveRole('USD.IDX3M', 'proj', 'USD', index='USD3M', index_tenor_months=3),
         scl.CurveRole('EUR.OIS', 'disc', 'EUR'),
         scl.CurveRole('EUR.IDX3M', 'proj', 'EUR', index='EUR3M', index_tenor_months=3),
         scl.CurveRole('EUR.USDcsa', 'disc', 'EUR', csa='USD'),
         scl.CurveRole('A.CORP.USD', 'spread', 'USD', bucket='A.CORP', base='USD.OIS'))


def make_set(n_months=30, later_shift=(0.0030, -0.0020)):
    """Node m's curves move linearly to ``later_shift`` by the last node (a path)."""
    T = n_months + 1
    zero = np.empty((1, T, len(ROLES), len(GRID_DAYS)))
    for m in range(T):
        w = m / n_months
        zero[0, m] = node_zeros(later_shift[0] * w, later_shift[1] * w)
    fx = np.empty((1, T, 2))
    fx[..., 0] = 1.0
    fx[..., 1] = S_SPOT
    cash = np.full((1, T, 2), 0.03)
    return scl.from_arrays(base_date=BASE, months=np.arange(T), grid=GRID_DAYS / 365.0,
                           roles=ROLES, currencies=('USD', 'EUR'), reporting_ccy='USD',
                           zero=zero, fx=fx, cash=cash, meta={'fx': 'quote'})


def spot_date(d):
    return sched.joint_advance(JOINT, d, 2)


def setup(n_months=30):
    sset = make_set(n_months)
    info = mkl.SetInfo(sset, spot_days=spot_date, indices=INDICES)
    path = sset.path(0)
    end = scl.node_date(BASE, n_months) + 40000
    fix = mkl.fixings.build(info, path, None, BASE - 400, scl.node_date(BASE, n_months) + 100)
    labels = Conventions(INDICES, BASE)
    return sset, info, path, fix, labels


def fixing_value(fix, index, d):
    return fix.get(index, d)
