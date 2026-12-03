"""Unit economics entry points: receipts R, values V and risk K per unit held.

The shock *definition* lives in marketlib (``Shock``: kind, size, keys, currency, bucket,
compounding).  The kernel evaluates a subset of them analytically in one pass (a shock whose
effect on every log discount factor is ``-size * w(tau) * tau``); ``RiskPlan`` decides, per
shock, whether that is exact for the set at hand and routes every other shock (annual
compounding, composite, a rate shock reaching a non-continuous spread role, key tenors off
the grid, log-linear interpolation, ...) to revaluation on a shocked ``MarketContext``.
Both routes give value(shocked) - value(base) (ARCHITECTURE 2.1); tests check that they agree.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import flowbook, legkern
from .attach import Attached, LabelError, attach
from ..marketlib import CONTINUOUS

ANALYTIC, CONTEXT = 'analytic', 'context'
# Shock type codes of legkern (C constants there when compiled, so restated here).
SH_KR, SH_BASIS, SH_SPREAD, SH_FX, SH_PAR = 0, 1, 2, 3, 4


def _grid_has(grid, t):
    return bool(np.any(np.abs(np.asarray(grid) - t) <= 1e-12))


class RiskPlan:
    """Columns of a risk matrix: ``shocks[j]`` (marketlib Shocks, none of them the base),
    each evaluated analytically or on a shocked context (``route[j]``)."""

    def __init__(self, shocks, info, force_context=False):
        self.shocks = tuple(shocks)
        self.labels = tuple(s.name() for s in self.shocks)
        K = len(info.currencies)
        nonc_spread = any(r.kind == 'spread' and r.spread_comp != CONTINUOUS for r in info.roles)
        keys = None
        t, k, c, b, z, route = [], [], [], [], [], []
        for s in self.shocks:
            kind = s.kind
            ok = not force_context and s.roles is None
            if kind in ('keyrate', 'parallel'):
                ok = ok and s.compounding == 'continuous' and info.interp == 0 and not nonc_spread
                if kind == 'keyrate':
                    ok = ok and (keys is None or tuple(keys) == tuple(s.keys)) and all(
                        _grid_has(info.grid, x) for x in s.keys)
                    if ok:
                        keys = tuple(s.keys)
                cc = -1 if s.ccy is None else info.currencies.index(s.ccy)
                t.append(SH_KR if kind == 'keyrate' else SH_PAR)
                k.append(s.key if kind == 'keyrate' else -1)
                c.append(cc); b.append(-1); z.append(s.size)
            elif kind == 'basis':
                ok = ok and s.ccy is None
                t.append(SH_BASIS); k.append(-1); c.append(-1); b.append(-1); z.append(s.size)
            elif kind == 'spread':
                ok = ok and s.ccy is None and all(
                    r.spread_comp == CONTINUOUS for r in info.roles
                    if r.kind == 'spread' and (s.bucket is None or r.bucket == s.bucket))
                bi = -1 if s.bucket is None else (info.buckets.index(s.bucket)
                                                  if s.bucket in info.buckets else -2)
                t.append(SH_SPREAD); k.append(-1); c.append(-1); b.append(bi); z.append(s.size)
            elif kind == 'fx':
                ok = ok and s.ccy is not None
                cc = info.currencies.index(s.ccy) if s.ccy is not None else -1
                t.append(SH_FX); k.append(-1); c.append(cc); b.append(-1); z.append(s.size)
            else:
                ok = False
                t.append(-1); k.append(-1); c.append(-1); b.append(-1); z.append(0.0)
            route.append(ANALYTIC if ok else CONTEXT)
            if not ok:
                t[-1] = -1                      # the kernel ignores the column
        self.route = tuple(route)
        self.context_cols = tuple(j for j, r in enumerate(route) if r == CONTEXT)
        keys = np.asarray(keys if keys is not None else (), dtype=float)
        kr_tab = -np.ones((K + 1, max(len(keys), 1)), dtype=np.int32)
        par_tab = -np.ones(K + 1, dtype=np.int32)
        for j in range(len(t)):
            if t[j] == SH_KR:
                kr_tab[c[j] + 1, k[j]] = j
            elif t[j] == SH_PAR:
                par_tab[c[j] + 1] = j
        self.kshocks = legkern.Shocks(np.array(t, dtype=np.int32), np.array(k, dtype=np.int32),
                                      np.array(c, dtype=np.int32), np.array(b, dtype=np.int32),
                                      np.array(z, dtype=float), keys, kr_tab, par_tab)
        self.nj = len(self.shocks)

    def __len__(self):
        return self.nj


_EMPTY = None


def _empty_shocks():
    global _EMPTY
    if _EMPTY is None:
        _EMPTY = legkern.Shocks(np.zeros(0, np.int32), np.zeros(0, np.int32),
                                np.zeros(0, np.int32), np.zeros(0, np.int32), np.zeros(0),
                                np.zeros(0), -np.ones((1, 1), np.int32), -np.ones(1, np.int32))
    return _EMPTY


def _scratch(J):
    n = max(J, 8) + 8
    return np.zeros((6, n)), np.zeros((6, n), dtype=np.int32)


@dataclass
class UnitValues:
    """Per unit held at one context: leg values (leg currency) ``lv``; package values in the
    reporting currency ``pv`` and its cash-instrument / derivative parts ``pvc`` / ``pvd``;
    with risk, ``lk`` [leg, J], ``pk`` [pkg, J] and ``pkd`` (derivative part, the margin
    estimate) for the plan's columns."""
    lv: np.ndarray
    pv: np.ndarray
    pvc: np.ndarray
    pvd: np.ndarray
    lk: np.ndarray = None
    pk: np.ndarray = None
    pkd: np.ndarray = None
    labels: tuple = ()


def _pkg(book, ctx, sh, lv, lk, ratio, do_risk, J):
    scr, iscr = _scratch(J)
    v = np.zeros(book.npkg)
    k = np.zeros((book.npkg, J)) if do_risk else np.zeros((book.npkg, 1))
    legkern.pkg_value_risk(book.pk_lo, book.pk_leg, ratio, book.kbook, ctx, sh, lv, lk,
                           0, book.npkg, do_risk, v, k, scr, iscr)
    return v, k


def bound(book, info):
    """The book attached to ``info``'s labels: an ``Attached`` is checked against ``info``; a
    plain book is attached now (cached), its names resolved by name (never by position)."""
    if isinstance(book, Attached):
        book.check(info)
        return book
    return attach(book, info)


def values(book, ctx):
    """Values per unit at ``ctx`` (no risk).  ``book``: an attached book (or a LegBook /
    FlowBook, attached to ``ctx.info`` on the way)."""
    book = bound(book, ctx.info)
    if book.kind == 'flows':
        return flowbook.values(book, ctx)
    sh = _empty_shocks()
    lv = np.zeros(book.nleg)
    lk = np.zeros((book.nleg, 1))
    scr, iscr = _scratch(0)
    err = legkern.leg_value_risk(book.kbook, ctx, sh, 0, book.nleg, False, lv, lk, scr, iscr)
    if err:
        raise ValueError(f'leg kernel error {err}: a fixing on or before {ctx.date} is missing')
    pv, _ = _pkg(book, ctx, sh, lv, lk, book.pk_ratio, False, 0)
    pvc, _ = _pkg(book, ctx, sh, lv, lk, book.pk_cash_ratio, False, 0)
    pvd, _ = _pkg(book, ctx, sh, lv, lk, book.pk_deriv_ratio, False, 0)
    return UnitValues(lv, pv, pvc, pvd)


def value_risk(book, ctx, plan: RiskPlan, shocked=None):
    """Values and risk per unit at ``ctx`` for every column of ``plan``.  ``shocked(j)``
    returns the shocked context of column j (needed only for context-routed columns, e.g.
    ``lambda j: Market[v, s, j].context()``)."""
    book = bound(book, ctx.info)
    if book.kind == 'flows':
        return flowbook.value_risk(book, ctx, plan, shocked)
    J = plan.nj
    sh = plan.kshocks
    lv = np.zeros(book.nleg)
    lk = np.zeros((book.nleg, max(J, 1)))
    scr, iscr = _scratch(J)
    err = legkern.leg_value_risk(book.kbook, ctx, sh, 0, book.nleg, True, lv, lk, scr, iscr)
    if err:
        raise ValueError(f'leg kernel error {err}: a fixing on or before {ctx.date} is missing')
    pv, pk = _pkg(book, ctx, sh, lv, lk, book.pk_ratio, True, J)
    pvc, _ = _pkg(book, ctx, sh, lv, lk, book.pk_cash_ratio, False, J)
    pvd, pkd = _pkg(book, ctx, sh, lv, lk, book.pk_deriv_ratio, True, J)
    for j in plan.context_cols:
        if shocked is None:
            raise ValueError(f'shock {plan.labels[j]} needs a shocked context')
        u = values(book, shocked(j))
        lk[:, j] = u.lv - lv
        pk[:, j] = u.pv - pv
        pkd[:, j] = u.pvd - pvd
    return UnitValues(lv, pv, pvc, pvd, lk[:, :J], pk[:, :J], pkd[:, :J], plan.labels)


def receipts(book, fix, m0, nm, info=None):
    """R[leg, m]: cash per unit of leg in model month m0 + m on one path's fixing table
    (``marketlib.FixingTable``), leg currency.  The table's index names must be the set's."""
    if info is not None:
        book = bound(book, info)
    if not isinstance(book, Attached):
        raise LabelError('receipts need a book attached to a scenario set')
    if book.kind == 'flows':
        return flowbook.receipts(book, fix, m0, nm)
    if tuple(fix.names) != tuple(book.key[2]):
        raise LabelError(f'fixing table indices {fix.names} differ from the set labels {book.key[2]}')
    out = np.zeros((book.nleg, nm))
    err = legkern.leg_receipts(book.kbook, fix.table, fix.base, int(m0), 0, book.nleg, out)
    if err:
        raise ValueError('missing fixing in receipts')
    return out
