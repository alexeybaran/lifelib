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
from .decision import DecisionInputs, plan_from_units, liquidity, post_buffer  # strategy authors
from .plancheck import PlanError, check_decision_plan, check_applied, take_plan
from .plancheck import TOL as _TOL
from . import saa, buffers  # noqa: E402,F401

MERGE_BASE = 1_000_000          # cohort ids >= MERGE_BASE are merged cohorts


# ------------------------------------------------------------------------------ cohorts

# ------------------------------------------------------------------------------ reductions

def by_ccy(book, leg_amounts, C):
    return np.bincount(book.lg_ccy, weights=leg_amounts, minlength=C)


def _entries(book):
    """(package of each package-leg entry, leg of each entry, entry's leg is a cash leg), built
    once per book (S1: the haircut legs were found by a Python loop over packages and legs at
    every call).  Cached on the book; the book's arrays are fixed once attached."""
    e = getattr(book, '_pf_entries', None)
    if e is None:
        lo = np.asarray(book.pk_lo, np.int64)
        pe = np.repeat(np.arange(len(lo) - 1), np.diff(lo))
        le = np.asarray(book.pk_leg, np.int64)
        cash = ~np.asarray(book.lg_deriv, bool)[le]
        e = (pe, le, cash)
        try:
            object.__setattr__(book, '_pf_entries', e)
        except (AttributeError, TypeError):
            pass                                   # a book that takes no attribute: rebuilt
    return e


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
    # the rate of each cash leg (a leg of several packages: the last package's, as the loop
    # over packages in order set it)
    pe, le, cash_leg = _entries(book)
    h = np.asarray(haircut, float)[pe]
    sel = cash_leg & (h != 0.0)
    h_leg = np.zeros(book.nleg)
    h_leg[le[sel]] = h[sel]
    lost = by_ccy(book, lu * h_leg, C)
    return gross - lost, lost


def trade_cash(book, dq, uv, C, haircut=None, fx=None, deriv_ccy=None, entry=False):
    """Cash by currency for trading dq package units (negative = sale) at the legs' values;
    sale proceeds of cash legs are reduced by the haircut (per package rate).  Returns
    (cash, haircut amount by currency).

    ``deriv_ccy`` [npkg] (third review m1): a derivative's value is settled through the
    margin of its CSA, so the derivative legs' value of package p is booked in currency
    ``deriv_ccy[p]`` (its CSA's; -1: the legs' own currencies) at ``fx`` -- where the month's
    variation margin returns it -- not leg by leg (an FX forward at par exchanges no cash: its
    two legs' values would otherwise open a spurious FX position the sweep pays for).
    ``entry`` (a new cohort; third review, fourth round): every derivative bought -- a
    derivative-only package or a package's derivative part -- is struck at off-mid terms with
    no upfront exchange: its legs book no cash; its day-one value (-its bid-offer) is posted
    through the month's variation margin.  A package's cash legs are paid at value."""
    lu = book.leg_units(dq)
    if entry and getattr(book, 'kind', 'legs') == 'legs' and np.any(book.lg_deriv):
        cash = -by_ccy(book, np.where(np.asarray(book.lg_deriv, bool), 0.0, lu * uv.lv), C)
    elif deriv_ccy is None or fx is None or getattr(book, 'kind', 'legs') != 'legs' \
            or not np.any(book.lg_deriv):
        cash = -by_ccy(book, lu * uv.lv, C)
    else:
        der = np.asarray(book.lg_deriv, bool)
        cash = -by_ccy(book, np.where(der, 0.0, lu * uv.lv), C)
        pe = np.repeat(np.arange(book.npkg), np.diff(book.pk_lo))
        le = np.asarray(book.pk_leg)
        dq_ = np.asarray(dq, float)
        sel = der[le] & (dq_[pe] != 0.0)
        if sel.any():
            lc = np.asarray(book.lg_ccy)[le[sel]]
            vrep = dq_[pe[sel]] * book.pk_ratio[sel] * uv.lv[le[sel]] * np.asarray(fx)[lc]
            dc = np.asarray(deriv_ccy, np.int64)[pe[sel]]
            dc = np.where(dc >= 0, dc, lc)
            np.subtract.at(cash, dc, vrep / np.asarray(fx)[dc])
    if haircut is None or not np.any(haircut):
        return cash, np.zeros(C)
    sold = np.minimum(dq, 0.0) * haircut
    pe, le, cash_leg = _entries(book)
    sp = np.asarray(sold, float)[pe]
    sel = cash_leg & (sp != 0.0)
    lh = np.zeros(book.nleg)
    # (entries in the loop's order, packages then legs: the same sums)
    np.add.at(lh, le[sel], sp[sel] * np.asarray(book.pk_ratio, float)[sel])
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
            if d in prev:
                # tenth check m-2: a sale that takes the whole holding, within the checks'
                # tolerance (plancheck.TOL), leaves none -- not a residual short of 1e-9 x units
                p0 = np.asarray(prev[d], float)
                x = np.asarray(dq[d], float)
                snap = (p0 != 0.0) & (np.sign(x) == -np.sign(p0)) \
                    & (np.abs(u) <= _TOL * np.maximum(1.0, np.abs(p0)))
                if snap.any():
                    u[snap] = 0.0
        u[b.pk_last_pay <= date] = 0.0
        if np.any(u != 0.0):
            out[d] = u
    return out


def free_units(q, enc):
    """Units that can be sold or posted: held minus encumbered (long positions only)."""
    if enc is None or q is None:
        return q
    return q - enc


def funding_sale(q, enc, books, vals, need, cost, mode='priority', haircuts=None, fx_cost=0.0,
                 rep=None, relief=None, relief_free=0.0):
    """Sell free long units of packages with a cash-instrument part until ``need`` of net
    liquidity (reporting currency) is raised.  Net liquidity of a unit is its cash-part value
    net of the proportional cost and of the haircut on sale proceeds (``haircuts[d]``: per
    package rate); its derivative legs are unwound at value and their collateral returned, so
    they raise nothing net.  Packages are sold whole (legs at fixed ratios).

    ``mode``: 'priority' (``liq_rank``, then cohort, then row: a fixed order) or 'pro_rata'
    (every sellable unit in proportion to its net liquidity).  Encumbered units are never
    sold.  ``fx_cost``, ``rep``: proceeds in a currency other than the reporting one ``rep`` are
    swept at that cost, so they raise that much less.  ``relief`` {cohort: per-unit amount,
    reporting} (third review F1): what selling a unit costs the requirement besides its
    proceeds -- the window receipts it gives up (and the stressed gain of its derivative part),
    by which the cash-flow buffer rises; ``need`` is met net of it.  ``relief_free``
    (fourth review m1): the bracket's slack after the decision -- the first ``relief_free`` of
    relief given up does not raise the buffer (the bracket is not binding), so it is not
    netted: the sale is sized exactly (priority: the row where the slack runs out is split;
    pro rata: the kinked equation solved in closed form).  Returns dq by cohort, liquidity
    raised (net of the relief that binds), cost, haircut loss (reporting).  The liquidity
    before relief is ``funding_sale.last_proceeds``."""
    rows = []
    for d in sorted(q):
        b = books[d]
        free = q[d] - (enc[d] if enc is not None and d in enc else 0.0)
        h = haircuts[d] if haircuts is not None and d in haircuts else np.zeros(b.npkg)
        pvc = vals[d].pvc
        cst = np.asarray(cost[d], float) if isinstance(cost, dict) else cost   # per package
        lq = pvc * (1.0 - cst - h)
        if rep is not None and fx_cost:
            lq = np.where(np.asarray(b.pk_ccy) != rep, lq - pvc * fx_cost, lq)
        rl = (np.asarray(relief[d], float) if relief is not None and d in relief
              else np.zeros(b.npkg))
        rl = np.broadcast_to(rl, (b.npkg,))
        org = b.pk_origin
        ok = (free > 1e-15) & (pvc > 0) & (lq > 0)
        if not relief_free:
            ok &= lq - rl > 0          # units raising nothing net are not sold
        for p in np.nonzero(ok)[0]:
            # ordered by the package's stable origin id, so merging cohorts changes nothing
            rows.append((int(b.pk_liq_rank[p]), (int(org[p, 0]), int(org[p, 1])), d, int(p),
                         float(free[p]), float(lq[p]), float(pvc[p]), float(h[p]),
                         float(np.broadcast_to(cst, (b.npkg,))[p]), float(rl[p])))
    dq, raised, c, hl = {}, 0.0, 0.0, 0.0
    funding_sale.last_proceeds = 0.0
    if need <= 0 or not rows:
        return dq, raised, c, hl
    rows.sort(key=lambda r: (r[0], r[1]))
    free_left = max(float(relief_free), 0.0)

    def take(d, p, x, l, v, h, k):
        nonlocal raised, c, hl
        dq.setdefault(d, np.zeros(books[d].npkg))[p] -= x
        c += x * v * k
        hl += x * v * h
        funding_sale.last_proceeds += x * l
    if mode == 'pro_rata':
        A = sum(f * l for _, _, _, _, f, l, _, _, _, _ in rows)
        Rt = sum(f * r for _, _, _, _, f, _, _, _, _, r in rows)
        # raised(frac) = frac A - max(0, frac Rt - free): the kink at frac = free / Rt
        k0 = free_left / Rt if Rt > 0 else np.inf
        if A <= 0:
            return dq, raised, c, hl
        if need <= min(k0, 1.0) * A:
            frac = need / A
        elif k0 >= 1.0:
            # the slack absorbs all the relief: the need exceeds everything sellable -- sell
            # it all (fifth review F4: the netted branch raised 8.75 of 10 available)
            frac = 1.0
        else:
            frac = (need - free_left) / (A - Rt) if A - Rt > 0 else 1.0
        frac = float(min(max(frac, 0.0), 1.0))
        for _, _, d, p, f, l, v, h, k, r in rows:
            take(d, p, f * frac, l, v, h, k)
        raised = frac * A - max(0.0, frac * Rt - free_left)
        return dq, raised, c, hl
    if mode != 'priority':
        raise ValueError(f'unknown sale mode {mode!r}')
    for _, _, d, p, f, l, v, h, k, r in rows:
        if raised >= need:
            break
        left = f
        # segment 1: relief absorbed by the bracket's slack (not netted)
        if free_left > 0 and r > 0:
            x1 = min(left, free_left / r)
            x1 = min(x1, (need - raised) / l)
            take(d, p, x1, l, v, h, k)
            raised += x1 * l
            free_left -= x1 * r
            left -= x1
        elif free_left > 0:
            x1 = min(left, (need - raised) / l)
            take(d, p, x1, l, v, h, k)
            raised += x1 * l
            left -= x1
        if left <= 1e-15 or raised >= need:
            continue
        ln = l - r                                    # segment 2: relief netted
        if ln <= 0:
            continue
        x2 = min(left, (need - raised) / ln)
        take(d, p, x2, l, v, h, k)
        raised += x2 * ln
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
