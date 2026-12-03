"""Loan tapes (ABS-2's generator, ``experiments/abs2/pool.py``, copied with one change: the
coupons are set from the core's market at the deal's cut-off, passed in, instead of ABS-2's own
rate model).

``make_pool(n, seed, idx0, mr0=None, new_issue=False)``: n heterogeneous loans: fixed /
floating (6- or 12-month resets, floors, caps), level-pay and interest-only, 180-360 months,
FICO / LTV, servicing fee.  Seasoned 0-120 months (an existing pool) or ``new_issue`` (age 0,
fixed coupons the market mortgage rate ``mr0`` at issue plus the drawn add-on, so a new pool
starts near zero refinancing incentive).  Coupons on the 1/8 % grid.
"""
import numpy as np

FIELDS = ('bal0', 'kind', 'cpn0', 'margin', 'rfreq', 'floor', 'cap', 'term', 'age0', 'io',
          'fico', 'ltv', 'sfee')
EIGHTH = 0.00125


def make_pool(n, seed, idx0, mr0=None, new_issue=False):
    rng = np.random.default_rng(seed)
    kind = (rng.random(n) < 0.30).astype(np.int64)          # 30% floating
    term = np.where(kind == 1, 360, rng.choice([360, 240, 180], n, p=[0.7, 0.1, 0.2]))
    age0 = np.minimum(rng.integers(0, 121, n), term - 12)
    io = np.where(kind == 1, rng.choice([0, 60], n), rng.choice([0, 120], n, p=[0.85, 0.15]))
    draw = np.clip(0.055 + 0.008 * rng.standard_normal(n), 0.03, 0.085)
    if new_issue:
        age0[:] = 0
        draw = float(mr0) + (draw - 0.055)
    cpn_fix = np.round(draw / EIGHTH) * EIGHTH
    margin = np.where(kind == 1, rng.choice([0.0225, 0.0250, 0.0275, 0.0300], n), 0.0)
    rfreq = np.where(kind == 1, rng.choice([6, 12], n), 1)
    cpn_flt = np.round((float(idx0) + margin) / EIGHTH) * EIGHTH
    cpn0 = np.where(kind == 1, cpn_flt, cpn_fix)
    floor = np.where(kind == 1, margin, 0.0)
    cap = np.where(kind == 1, cpn0 + 0.05, 1.0)
    fico = np.clip(np.round(735 + 50 * rng.standard_normal(n)), 560, 820)
    ltv = np.round(np.clip(0.35 + 0.6 * rng.beta(4, 2, n), 0.35, 0.97), 2)
    sfee = rng.choice([0.0025, 0.00375, 0.005], n)
    bal0 = np.round(np.exp(np.log(250_000.0) + 0.5 * rng.standard_normal(n)), 2)
    out = {'bal0': bal0, 'kind': kind, 'cpn0': cpn0, 'margin': margin,
           'rfreq': rfreq.astype(np.int64), 'floor': floor, 'cap': cap,
           'term': term.astype(np.int64), 'age0': age0.astype(np.int64),
           'io': io.astype(np.int64), 'fico': fico.astype(float), 'ltv': ltv.astype(float),
           'sfee': sfee}
    return {k: np.ascontiguousarray(v) for k, v in out.items()}


def level_pool(n, rate, term=360, bal=100_000.0):
    """n identical fixed level-pay loans (no IO, no servicing fee): the known-answer pool."""
    one = lambda v, dt=float: np.full(n, v, dtype=dt)  # noqa: E731
    return {'bal0': one(bal), 'kind': one(0, np.int64), 'cpn0': one(rate), 'margin': one(0.0),
            'rfreq': one(1, np.int64), 'floor': one(0.0), 'cap': one(1.0),
            'term': one(term, np.int64), 'age0': one(0, np.int64), 'io': one(0, np.int64),
            'fico': one(750.0), 'ltv': one(0.7), 'sfee': one(0.0)}
