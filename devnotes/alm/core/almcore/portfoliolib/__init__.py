"""portfoliolib: stateless array helpers the portfolio Cells call (no state, no cache).

Holdings are a mapping ``cohort -> units[npkg]`` (package units; a derivative-only package
may be held in negative units), with an **encumbered** mapping of the same shape (units
posted as collateral or pledged: they stay in value but cannot be sold or posted twice).
Cash is a vector per currency.  Collateral is a **position per netting set**: cash by
currency ``[NS, C]`` (v1; posted or received instrument units are reserved, ``CollateralUnits``).
Package values are in the reporting currency; leg-level amounts are in the leg's currency.
Every book passed here is *attached* (``assetlib.attach``): its currency and netting-set codes
are the scenario set's and the CSA table's.

Signs (ARCHITECTURE 2.1): cash received > 0; a collateral balance > 0 is collateral *held*
from the counterparty (a liability to return it), so the derivative MTM of a fully
collateralised netting set equals its balance; variation margin received > 0.

Modules: ``csa`` (CSA table, collateral position, buffer policies), ``haircuts`` (generic
haircuts on receipts and sale proceeds), ``spec`` (opening position, run specification),
``tradeplan`` (the strategy's result), ``decision`` (framework-neutral decision inputs),
``strategy`` (the one strategy interface and its two implementations).
"""
from __future__ import annotations

import numpy as np

from .csa import CSA, CSATable, CollateralUnits, buffer, coll_matrix, vm_by_netting
from .haircuts import HaircutRule, Haircuts, NO_HAIRCUTS
from .spec import Position, Scaled, FromRun, RunSpec, MergePolicy, StrategySpec
from .tradeplan import TradePlan, empty_plan, plan_dq

MERGE_BASE = 1_000_000          # cohort ids >= MERGE_BASE are merged cohorts


# ------------------------------------------------------------------------------ cohorts

def cohort_month(cid):
    """Model month in which cohort ``cid`` was created (opening and pre-run cohorts: -1)."""
    c = int(cid)
    if c >= MERGE_BASE:
        return c - MERGE_BASE - 1
    return c - 1 if c > 0 else -1


def months_held(book, t):
    """Months each package of ``book`` has been held at month ``t`` (by its origin cohort;
    a large number for packages held before the run)."""
    org = np.asarray(book.pk_origin[:, 0])
    born = np.where(org > 0, np.where(org >= MERGE_BASE, org - MERGE_BASE - 1, org - 1), -10**6)
    return t - born


# ------------------------------------------------------------------------------ reductions

def by_ccy(book, leg_amounts, C):
    return np.bincount(book.lg_ccy, weights=leg_amounts, minlength=C)


def receipts_ccy(book, R, q, m, C, haircut=None):
    """Cash received in month m by currency for package units q (R = unit receipts per leg),
    after the haircut on receipts (per package rate, cash legs only).  Returns (received,
    haircut amount) by currency."""
    if m < 0 or m >= R.shape[1]:
        return np.zeros(C), np.zeros(C)
    lu = book.leg_units(q) * R[:, m]
    gross = by_ccy(book, lu, C)
    if haircut is None or not np.any(haircut):
        return gross, np.zeros(C)
    h_leg = np.zeros(book.nleg)
    for p in np.nonzero(haircut)[0]:
        for e in range(book.pk_lo[p], book.pk_lo[p + 1]):
            l = book.pk_leg[e]
            if not book.lg_deriv[l]:
                h_leg[l] = haircut[p]
    lost = by_ccy(book, lu * h_leg, C)
    return gross - lost, lost


def trade_cash(book, dq, uv, C, haircut=None):
    """Cash by currency for trading dq package units (negative = sale) at the legs' values;
    sale proceeds of cash legs are reduced by the haircut (per package rate).  Returns
    (cash, haircut amount by currency)."""
    lu = book.leg_units(dq)
    cash = -by_ccy(book, lu * uv.lv, C)
    if haircut is None or not np.any(haircut):
        return cash, np.zeros(C)
    sold = np.minimum(dq, 0.0) * haircut
    lh = np.zeros(book.nleg)
    for p in np.nonzero(sold)[0]:
        for e in range(book.pk_lo[p], book.pk_lo[p + 1]):
            l = book.pk_leg[e]
            if not book.lg_deriv[l]:
                lh[l] += sold[p] * book.pk_ratio[e]
    lost = by_ccy(book, -lh * uv.lv, C)
    return cash - lost, lost


def mtm_by_netting(book, q, pvd, NS):
    """Derivative MTM (reporting currency) per netting set: units x derivative-part value."""
    if book.pk_netting is None:
        raise ValueError('book attached without a CSA table: its netting sets are unresolved')
    sel = book.pk_netting >= 0
    if not sel.any():
        return np.zeros(NS)
    return np.bincount(book.pk_netting[sel], weights=(q * pvd)[sel], minlength=NS)


def risk_by_netting(book, q, col, NS):
    return mtm_by_netting(book, q, col, NS)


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


def funding_sale(q, enc, books, vals, need, cost, mode='priority', haircuts=None):
    """Sell free long units of packages with a cash-instrument part until ``need`` of net
    liquidity (reporting currency) is raised.  Net liquidity of a unit is its cash-part value
    net of the proportional cost and of the haircut on sale proceeds (``haircuts[d]``: per
    package rate); its derivative legs are unwound at value and their collateral returned, so
    they raise nothing net.  Packages are sold whole (legs at fixed ratios).

    ``mode``: 'priority' (``liq_rank``, then cohort, then row: a fixed order) or 'pro_rata'
    (every sellable unit in proportion to its net liquidity).  Encumbered units are never
    sold.  Returns dq by cohort, liquidity raised, cost, haircut loss (reporting)."""
    rows = []
    for d in sorted(q):
        b = books[d]
        free = q[d] - (enc[d] if enc is not None and d in enc else 0.0)
        h = haircuts[d] if haircuts is not None and d in haircuts else np.zeros(b.npkg)
        pvc = vals[d].pvc
        lq = pvc * (1.0 - cost - h)
        org = b.pk_origin
        for p in np.nonzero((free > 1e-15) & (pvc > 0) & (lq > 0))[0]:
            # ordered by the package's stable origin id, so merging cohorts changes nothing
            rows.append((int(b.pk_liq_rank[p]), (int(org[p, 0]), int(org[p, 1])), d, int(p),
                         float(free[p]), float(lq[p]), float(pvc[p]), float(h[p])))
    dq, raised, c, hl = {}, 0.0, 0.0, 0.0
    if need <= 0 or not rows:
        return dq, raised, c, hl
    rows.sort(key=lambda r: (r[0], r[1]))
    if mode == 'pro_rata':
        tot = sum(f * l for _, _, _, _, f, l, _, _ in rows)
        frac = min(1.0, need / tot) if tot > 0 else 0.0
        for _, _, d, p, f, l, v, h in rows:
            x = f * frac
            dq.setdefault(d, np.zeros(books[d].npkg))[p] -= x
            raised += x * l
            c += x * v * cost
            hl += x * v * h
        return dq, raised, c, hl
    if mode != 'priority':
        raise ValueError(f'unknown sale mode {mode!r}')
    for _, _, d, p, f, l, v, h in rows:
        if raised >= need:
            break
        x = min(f, (need - raised) / l)
        dq.setdefault(d, np.zeros(books[d].npkg))[p] -= x
        raised += x * l
        c += x * v * cost
        hl += x * v * h
    return dq, raised, c, hl


def fx_convert(amount, k, rep, rate, cost, C):
    """Convert ``amount`` units of currency k into the reporting currency at ``rate``
    (value today) with a proportional cost: (cash change by currency, cost in reporting)."""
    out = np.zeros(C)
    usd = amount * rate
    c = abs(usd) * cost
    out[rep] = usd - c
    out[k] = -amount
    return out, c


def merge_candidates(q, threshold, keep=()):
    """Cohorts to fold into one merged cohort: every cohort with live units except ``keep``,
    if there are more than ``threshold`` of them (threshold 0: merge whenever there are >= 2)."""
    ids = sorted(d for d in q if d not in keep)
    return ids if len(ids) > max(threshold, 1) else []
