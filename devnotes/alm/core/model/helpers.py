"""Plain functions the model's Cells call (a module Reference ``mh``): no state, no cache.

Kept out of the Spaces so that objects (books, contexts) are arguments of functions, not keys
of cached Cells."""
import numpy as np

from almcore import assetlib
from almcore.portfoliolib import MERGE_BASE, Position, Scaled, FromRun

FLOW_BASE = 500_000          # cohort ids FLOW_BASE + t + 1: flow-book purchases at close t


def born(cid):
    """Model month a cohort id was created at (before the run: -1)."""
    c = int(cid)
    if c >= MERGE_BASE:
        return c - MERGE_BASE - 1
    if c >= FLOW_BASE:
        return c - FLOW_BASE - 1
    return c - 1 if c > 0 else -1


def dval(book, info, csas, ctx):
    """Derivative-part value per unit (reporting) of an attached book at ``ctx``, valuing its
    derivative legs only (the selective valuation mode's monthly margin)."""
    dv = book.deriv_view()
    if dv is None or dv.nleg == 0:
        return np.zeros(book.npkg)
    return assetlib.values(assetlib.attach(dv, info, csas), ctx).pv


def months_held(book, t):
    org = np.asarray(book.pk_origin[:, 0])
    return np.array([t - born(c) if c > 0 else 10**6 for c in org], dtype=np.int64)


def ccy_vector(pairs, currencies):
    out = np.zeros(len(currencies))
    for name, amt in pairs:
        if name not in currencies:
            raise KeyError(f'opening cash in {name!r}: not a currency of the set {currencies}')
        out[currencies.index(name)] += float(amt)
    return out


def coll_vector(pairs, csas, C, csa_ccy):
    """Opening collateral by netting-set name (amount in the CSA currency) -> [NS, C]."""
    out = np.zeros((csas.n, C))
    for name, amt in pairs:
        if name not in csas.names:
            raise KeyError(f'opening collateral of netting set {name!r}: not in the CSA table '
                           f'{csas.names}')
        k = csas.index(name)
        out[k, csa_ccy[k]] += float(amt)
    return out


def par_pool(tpl, ctx, info, csas, par_rates):
    """A candidate template repriced to par on ``ctx`` and attached."""
    n = tpl.npkg
    a0 = assetlib.attach(assetlib.reprice(tpl, [0.0] * n), info, csas)
    a1 = assetlib.attach(assetlib.reprice(tpl, [1.0] * n), info, csas)
    u0 = assetlib.values(a0, ctx)
    u1 = assetlib.values(a1, ctx)
    r = par_rates(tpl, u0, u1)
    return assetlib.attach(assetlib.reprice(tpl, [float(x) for x in r]), info, csas,
                           label=f'candidates at node {ctx.as_of}')


def stack_units(parts):
    """Units of merged cohorts in rowmap order: parts = [(q_of_part, rows)]."""
    return np.concatenate([np.asarray(q)[r] for q, r in parts]) if parts else np.zeros(0)


def eligible(book, rules):
    """Candidates a mandate allows: ``rules`` = ((attribute, allowed names), ...) on the
    contracts (both strategy implementations read the resulting column)."""
    ok = np.ones(book.npkg, dtype=bool)
    for attr, allowed in rules:
        ok &= np.array([c.get(attr) in allowed for c in book.contracts], dtype=bool)
    return ok
