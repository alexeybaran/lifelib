"""portfoliolib: stateless array helpers the Portfolio Cells call (no state, no cache).

Holdings are a mapping ``cohort -> units[npkg]`` (package units; a derivative-only package
may be held in negative units), with an **encumbered** mapping of the same shape (units
posted as collateral or otherwise not free: they stay in value but cannot be sold or posted
twice).  Cash is a vector per currency.  Collateral is a **position per netting set**: cash
by currency ``[NS, C]`` (plus, reserved, posted/received instrument units).  All values of
packages are in the reporting currency; leg-level amounts are in the leg's currency.

Signs (ARCHITECTURE 2.1): cash received > 0; a collateral balance > 0 is collateral *held*
from the counterparty (a liability to return it), so the derivative MTM of a fully
collateralised netting set equals its balance; variation margin received > 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


# ------------------------------------------------------------------------------ CSA table

@dataclass(frozen=True)
class CSA:
    """One credit support annex, keyed by netting set (owner's requirement, 2026-12-02).
    Version 1 reads ``ccy`` and ``rate_ccy`` (collateral earns that currency's cash rate)
    only; the other fields are reserved so that thresholds, MTAs, eligible collateral and
    settlement lags do not need a restructuring later."""
    netting_set: int
    name: str
    ccy: int                         # currency index of cash collateral
    rate_ccy: int = -1               # cash rate the balance earns (-1: ccy's own)
    threshold: float = 0.0           # reserved
    mta: float = 0.0                 # reserved
    eligible: tuple = ('cash',)      # reserved: collateral classes
    haircuts: tuple = ()             # reserved
    settlement_lag_days: int = 0     # reserved
    reuse: bool = True               # reserved: received collateral may be re-used


@dataclass(frozen=True)
class CSATable:
    rows: tuple

    @property
    def n(self):
        return len(self.rows)

    def ccy(self):
        return np.array([r.ccy for r in self.rows], dtype=np.int64)

    def rate_ccy(self):
        return np.array([r.ccy if r.rate_ccy < 0 else r.rate_ccy for r in self.rows],
                        dtype=np.int64)


# ------------------------------------------------------------------------------ reductions

def by_ccy(book, leg_amounts, C):
    return np.bincount(book.a["lg_ccy"], weights=leg_amounts, minlength=C)


def receipts_ccy(book, R, q, m, C):
    """Cash received in month m by currency for package units q (R = unit receipts per leg)."""
    if m < 0 or m >= R.shape[1]:
        return np.zeros(C)
    return by_ccy(book, book.leg_units(q) * R[:, m], C)


def trade_cash(book, dq, uv, C):
    """Cash by currency for buying dq package units (negative = sale) at the legs' values."""
    return -by_ccy(book, book.leg_units(dq) * uv.lv, C)


def mtm_by_netting(book, q, uv, NS):
    """Derivative MTM (reporting currency) per netting set: units x derivative-part value."""
    sel = book.pk_netting >= 0
    return np.bincount(book.pk_netting[sel], weights=(q * uv.pvd)[sel], minlength=NS)


def risk_by_netting(book, q, pkd_col, NS):
    sel = book.pk_netting >= 0
    return np.bincount(book.pk_netting[sel], weights=(q * pkd_col)[sel], minlength=NS)


def value_by(book, q, uv, C):
    """(total, cash-instrument part, derivative part) and total by package currency."""
    tot = np.array([q @ uv.pv, q @ uv.pvc, q @ uv.pvd])
    ccy = np.bincount(book.pk_ccy, weights=q * uv.pv, minlength=C)
    return tot, ccy


def value_by_family(book, q, uv):
    out = {}
    for p in range(book.npkg):
        if q[p] != 0.0:
            k = (book.pk_family[p], int(book.pk_ccy[p]))
            out[k] = out.get(k, 0.0) + q[p] * uv.pv[p]
    return out


# ------------------------------------------------------------------------------ trades

def apply(prev, dq, books, date):
    """qty(t) = qty(t-1) + dq with packages matured on or before ``date`` zeroed; empty
    cohorts dropped."""
    out = {}
    for d in set(prev) | set(dq):
        b = books[d]
        u = np.zeros(b.npkg)
        if d in prev:
            u = u + prev[d]
        if d in dq:
            u = u + dq[d]
        u[b.pk_last_pay <= date] = 0.0
        if np.any(u != 0.0):
            out[d] = u
    return out


def free_units(q, enc):
    """Units that can be sold or posted: held minus encumbered (long positions only)."""
    if enc is None or q is None:
        return q
    return q - enc


def priority_sale(q, enc, books, vals, need, cost):
    """Sell free long units of packages with a cash-instrument part, in ``liq_rank`` order,
    until ``need`` of net liquidity (reporting currency) is raised.  Net liquidity of a unit
    is its cash-part value net of the proportional cost: its derivative legs are unwound at
    value and their collateral returned, so they raise nothing net.  Packages are sold whole
    (legs at fixed ratios).  Returns dq by cohort, liquidity raised, cost."""
    order = []
    for d in q:
        b = books[d]
        free = q[d] - (enc[d] if enc is not None and d in enc else 0.0)
        pvc = vals[d].pvc
        for p in np.nonzero((free > 0) & (pvc > 0))[0]:
            order.append((int(b.pk_liq_rank[p]), d, int(p)))
    order.sort()
    dq = {}
    raised = 0.0
    c = 0.0
    for _, d, p in order:
        if raised >= need:
            break
        free = q[d][p] - (enc[d][p] if enc is not None and d in enc else 0.0)
        lq = vals[d].pvc[p] * (1.0 - cost)
        x = min(free, (need - raised) / lq)
        dq.setdefault(d, np.zeros(books[d].npkg))[p] -= x
        raised += x * lq
        c += x * vals[d].pvc[p] * cost
    return dq, raised, c


def fx_convert(amount, k, rep, rate, cost, C):
    """Convert ``amount`` units of currency k into the reporting currency at ``rate``
    (value today) with a proportional cost: (cash change by currency, cost in reporting)."""
    out = np.zeros(C)
    usd = amount * rate
    c = abs(usd) * cost
    out[rep] = usd - c
    out[k] = -amount
    return out, c


# ------------------------------------------------------------------------------ collateral

def vm_by_netting(mtm_post, coll_pre):
    """Variation margin received per netting set when collateral is reset to the MTM."""
    return mtm_post - coll_pre


def coll_matrix(by_ns, csa: CSATable, C):
    """Collateral position as cash [NS, C] in each CSA's currency (reporting-currency amounts
    converted by the caller when a CSA is not in the reporting currency)."""
    out = np.zeros((csa.n, C))
    out[np.arange(csa.n), csa.ccy()] = by_ns
    return out


def buffer(stressed_dmtm, mode='net'):
    """Liquidity buffer for margin calls from the stressed change of derivative MTM per
    netting set (reporting currency; a fall in MTM is a margin call paid).  'net': calls
    and receipts net across netting sets (owner's decision 2026-12-02); 'gross': each
    netting set's call counts and nothing received offsets it."""
    d = np.asarray(stressed_dmtm, dtype=float)
    if mode == 'net':
        return float(max(0.0, -d.sum()))
    if mode == 'gross':
        return float(np.maximum(0.0, -d).sum())
    raise ValueError(mode)
