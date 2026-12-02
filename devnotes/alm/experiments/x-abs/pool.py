"""Loan tape generator and exact grouping for X-ABS.

``make_pool(n, seed)`` returns a dict of attribute arrays for n heterogeneous loans at the
cut-off (month 0). ``revolving_template(k, seed)`` gives the attributes of the new loans
bought in each month of a revolving period (unit balance; the coupon is set from the market
at purchase). ``group(pool)`` merges loans whose model-relevant attributes are all equal
(the mechanics are linear in balance, so the merge is exact).
"""
import numpy as np

import absparams as P
import market as M

FIELDS = ('bal0', 'kind', 'cpn0', 'margin', 'rfreq', 'floor', 'cap', 'term', 'age0', 'io',
          'fico', 'ltv', 'sfee')
KEY_FIELDS = FIELDS[1:]          # everything but the balance


def make_pool(n, seed=7, banded=False):
    rng = np.random.default_rng(seed)
    kind = (rng.random(n) < 0.30).astype(np.int64)          # 30% floating
    term = np.where(kind == 1, 360, rng.choice([360, 240, 180], n, p=[0.7, 0.1, 0.2]))
    age0 = np.minimum(rng.integers(0, 121, n), term - 12)
    io = np.where(kind == 1, rng.choice([0, 60], n), rng.choice([0, 120], n, p=[0.85, 0.15]))
    eighth = 0.00125
    cpn_fix = np.round(np.clip(0.055 + 0.008 * rng.standard_normal(n), 0.03, 0.085) / eighth) * eighth
    margin = np.where(kind == 1, rng.choice([0.0225, 0.0250, 0.0275, 0.0300], n), 0.0)
    rfreq = np.where(kind == 1, rng.choice([6, 12], n), 1)
    idx0 = M.observed(M.curves(0))[1][0]
    cpn_flt = np.round((idx0 + margin) / eighth) * eighth
    cpn0 = np.where(kind == 1, cpn_flt, cpn_fix)
    floor = np.where(kind == 1, margin, 0.0)
    cap = np.where(kind == 1, cpn0 + 0.05, 1.0)
    fico = np.clip(np.round(735 + 50 * rng.standard_normal(n)), 560, 820)
    ltv = np.round(np.clip(0.35 + 0.6 * rng.beta(4, 2, n), 0.35, 0.97), 2)
    if banded:                                              # a tape reported in bands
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


def group(pool):
    """Exact cohorts: loans equal in every attribute but the balance, balances summed."""
    keys = np.rec.fromarrays([pool[k] for k in KEY_FIELDS], names=KEY_FIELDS)
    uniq, inv = np.unique(keys, return_inverse=True)
    out = {k: np.asarray(uniq[k]) for k in KEY_FIELDS}
    out['bal0'] = np.bincount(inv, weights=pool['bal0'], minlength=len(uniq))
    out['kind'] = out['kind'].astype(np.int64)
    for k in ('rfreq', 'term', 'age0', 'io'):
        out[k] = out[k].astype(np.int64)
    return {k: out[k] for k in FIELDS}, inv


def revolving_template(k, seed=11):
    """k purchase templates for a revolving pool: unit balances (weights summing to 1), age 0 at
    purchase; cpn0 holds the add-on over the market mortgage rate (fixed loans); floating loans
    take index + margin with floor = margin and no cap."""
    t = make_pool(k, seed)
    t['bal0'] = t['bal0'] / t['bal0'].sum()
    t['age0'][:] = 0
    t['cpn0'] = np.where(t['kind'] == 1, 0.0, t['cpn0'] - 0.055)
    t['cap'] = np.where(t['kind'] == 1, 1.0, t['cap'])
    return t


def new_loans(t, revolve):
    """Every loan the pool can buy, flattened over purchase months 1..revolve: the template's
    attributes plus start (purchase month), coh (month - 1), add (the coupon add-on); age0 = -c."""
    k = len(t['bal0'])
    out = {f: np.tile(t[f], revolve) for f in FIELDS}
    c = np.repeat(np.arange(1, revolve + 1), k)
    out['age0'] = -c.astype(np.int64)
    out['start'] = c.astype(np.int64)
    out['coh'] = (c - 1).astype(np.int64)
    out['add'] = np.tile(t['cpn0'], revolve)
    out['cpn0'] = np.zeros(k * revolve)
    return out


def new_coupons(nl, mr, idx):
    """Note rates of the new loans on one view's market rows."""
    flt = np.minimum(np.maximum(idx[nl['start']] + nl['margin'], nl['floor']), nl['cap'])
    return np.where(nl['kind'] == 1, flt, mr[nl['start']] + nl['add'])
