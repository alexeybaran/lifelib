"""Loan tapes for ABS-2 (X-ABS's generator; the revolving pool buys a set that varies by month).

``make_pool(n, seed)``: n heterogeneous loans at the cut-off (month 0): fixed / floating (6- or
12-month resets, floors, caps), level-pay and interest-only, 180-360 months, seasoned 0-120
months, FICO / LTV, servicing fee. ``revolving_template(k)``: k purchase templates (age 0 at
purchase; cpn0 holds the add-on over the market mortgage rate for fixed loans).
``purchase_schedule(revolve, k)``: the templates bought in each month 1..revolve (2 to k of
them, varying by month: the collect domain of a month's purchases depends on the month).
"""
import numpy as np

import market as M

FIELDS = ('bal0', 'kind', 'cpn0', 'margin', 'rfreq', 'floor', 'cap', 'term', 'age0', 'io',
          'fico', 'ltv', 'sfee')


def make_pool(n, seed=7, banded=False, rounded=True):
    rng = np.random.default_rng(seed)
    kind = (rng.random(n) < 0.30).astype(np.int64)          # 30% floating
    term = np.where(kind == 1, 360, rng.choice([360, 240, 180], n, p=[0.7, 0.1, 0.2]))
    age0 = np.minimum(rng.integers(0, 121, n), term - 12)
    io = np.where(kind == 1, rng.choice([0, 60], n), rng.choice([0, 120], n, p=[0.85, 0.15]))
    eighth = 0.00125
    cpn_fix = np.round(np.clip(0.055 + 0.008 * rng.standard_normal(n), 0.03, 0.085) / eighth) * eighth
    if not rounded:                                          # coupons off the 1/8 grid
        cpn_fix = cpn_fix + rng.uniform(-eighth / 2, eighth / 2, n)
    margin = np.where(kind == 1, rng.choice([0.0225, 0.0250, 0.0275, 0.0300], n), 0.0)
    rfreq = np.where(kind == 1, rng.choice([6, 12], n), 1)
    idx0 = M.observed(M.curves(0))[1][0]
    cpn_flt = np.round((idx0 + margin) / eighth) * eighth
    cpn0 = np.where(kind == 1, cpn_flt, cpn_fix)
    floor = np.where(kind == 1, margin, 0.0)
    cap = np.where(kind == 1, cpn0 + 0.05, 1.0)
    fico = np.clip(np.round(735 + 50 * rng.standard_normal(n)), 560, 820)
    ltv = np.round(np.clip(0.35 + 0.6 * rng.beta(4, 2, n), 0.35, 0.97), 2)
    if banded:
        fico = np.round(fico / 40.0) * 40.0
        ltv = np.round(ltv / 0.05) * 0.05
        age0 = (age0 // 6) * 6
    sfee = rng.choice([0.0025, 0.00375, 0.005], n)
    bal0 = np.round(np.exp(np.log(250_000.0) + 0.5 * rng.standard_normal(n)), 2)
    return {'bal0': bal0, 'kind': kind, 'cpn0': cpn0, 'margin': margin,
            'rfreq': rfreq.astype(np.int64), 'floor': floor, 'cap': cap,
            'term': term.astype(np.int64), 'age0': age0.astype(np.int64),
            'io': io.astype(np.int64), 'fico': fico.astype(float), 'ltv': ltv.astype(float),
            'sfee': sfee}


def take(pool, rows):
    return {k: np.ascontiguousarray(v[rows]) for k, v in pool.items()}


def revolving_template(k, seed=11):
    """k purchase templates: age 0 at purchase; cpn0 is the add-on over the market mortgage rate
    (fixed loans); floating loans take index + margin, floor = margin, no cap."""
    t = make_pool(k, seed)
    t['age0'][:] = 0
    t['cpn0'] = np.where(t['kind'] == 1, 0.0, t['cpn0'] - 0.055)
    t['cap'] = np.where(t['kind'] == 1, 1.0, t['cap'])
    return t


def purchase_schedule(revolve, k):
    """{c: tuple of template indices bought in month c}: 2 + (c * 7) % (k - 1) templates
    starting at template c % k (wrapping)."""
    out = {}
    for c in range(1, revolve + 1):
        m = 2 + (c * 7) % max(k - 1, 1)
        m = min(m, k)
        out[c] = tuple(sorted({(c + j) % k for j in range(m)}))
    return out
