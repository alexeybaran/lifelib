"""X17 valuation variants for the step (``Policies.valuer``): each is a callable
``(cohort id, attached book, units held, month inputs) -> UnitValues`` replacing
``assetlib.values(book, ctx)``, and books its time and rows valued in ``step.KERNEL`` as
``kvalues`` does.

  Lean      every package, one compiled call per cohort-month (no per-call allocation in the
            kernel, one package pass)                                         bit-equal
  Rows      (iii) only packages with nonzero units (others 0)                  bit-equal on what is used
  Block(B)  (i) every package of a cohort for B months in one call, served month by month
                                                                              bit-equal
  RowsBlock (i)+(iii) packages nonzero at the block's first month, B months    bit-equal on what is used
  MTab      (ii) per-month discount table instead of the per-day memo          NOT exact
  Lazy      (iv) nothing until read; the derivative part (margin) values only packages with a
            derivative; anything else values the cohort (as Rows)            bit-equal on what is used
"""
import time

import numpy as np

from almcore.assetlib import risk
from almcore.assetlib.attach import _set_arrays

import kern17
import step as st

vk = kern17.load()
_pc = time.perf_counter


def pbook(att):
    pb = getattr(att, '_m2_pbook', None)
    if pb is None:
        b = att.book
        pb = vk.PBook(_set_arrays(b.a, att.codes), b.pk_lo, b.pk_leg, b.pk_ratio,
                      b.pk_cash_ratio, b.pk_deriv_ratio)
        try:
            object.__setattr__(att, '_m2_pbook', pb)
        except (AttributeError, TypeError):
            pass
    return pb


def _book(n_rows, nleg, t0, s):
    K = st.KERNEL
    K.n_values += 1
    K.rows_values += n_rows
    K.t_values += _pc() - t0


def _check(err, what):
    if err:
        raise ValueError(f'{what}: a fixing on or before the date is missing')


class Lean:
    def __call__(self, d, att, u, mi):
        t0 = _pc()
        pb = pbook(att)
        lv, pv, pvc, pvd = (np.zeros(pb.nleg), np.zeros(pb.npkg), np.zeros(pb.npkg),
                            np.zeros(pb.npkg))
        _check(vk.cohort_values(pb, mi.ctx, lv, pv, pvc, pvd), 'Lean')
        _book(pb.npkg, pb.nleg, t0, self)
        return risk.UnitValues(lv, pv, pvc, pvd)


class Rows:
    def __call__(self, d, att, u, mi):
        t0 = _pc()
        pb = pbook(att)
        rows = np.flatnonzero(np.asarray(u) != 0).astype(np.int64)
        lv, pv, pvc, pvd = (np.zeros(pb.nleg), np.zeros(pb.npkg), np.zeros(pb.npkg),
                            np.zeros(pb.npkg))
        _check(vk.rows_values(pb, mi.ctx, rows, lv, pv, pvc, pvd), 'Rows')
        _book(len(rows), pb.nleg, t0, self)
        return risk.UnitValues(lv, pv, pvc, pvd)


class Block:
    """Per-unit values of a cohort for months t .. t+B-1 in one call at its first month that
    is not cached (the contexts of later months are path inputs, built on request)."""

    def __init__(self, B=12, rows=False):
        self.B = B
        self.rows = rows
        self.cache = {}             # cohort -> (t0, n months, lv, pv, pvc, pvd)
        self.last_t = None
        self.months_valued = 0

    def __call__(self, d, att, u, mi):
        t = mi.t
        if t != self.last_t:
            self.last_t = t
            for k in [k for k, v in self.cache.items() if v[0] + v[1] <= t]:
                del self.cache[k]
        e = self.cache.get(d)
        if e is not None and e[0] <= t < e[0] + e[1]:
            m = t - e[0]
            return risk.UnitValues(e[2][m], e[3][m], e[4][m], e[5][m])
        t0 = _pc()
        pb = pbook(att)
        path = mi.path
        last = path.T - 1 if hasattr(path, 'T') else t + self.B - 1
        ms = list(range(t, min(t + self.B, last + 1)))
        mks = [path.ctx(x) for x in ms]
        nm = len(ms)
        lv = np.zeros((nm, pb.nleg))
        pv, pvc, pvd = np.zeros((nm, pb.npkg)), np.zeros((nm, pb.npkg)), np.zeros((nm, pb.npkg))
        if self.rows:
            rows = np.flatnonzero(np.asarray(u) != 0).astype(np.int64)
            err = 0
            for i in range(nm):
                err |= vk.rows_values(pb, mks[i], rows, lv[i], pv[i], pvc[i], pvd[i])
            n = len(rows) * nm
        else:
            err = vk.block_values(pb, mks, lv, pv, pvc, pvd)
            n = pb.npkg * nm
        _check(err, 'Block')
        _book(n, pb.nleg, t0, self)
        self.months_valued += nm
        self.cache[d] = (t, nm, lv, pv, pvc, pvd)
        return risk.UnitValues(lv[0], pv[0], pvc[0], pvd[0])


class MTab:
    def __call__(self, d, att, u, mi):
        t0 = _pc()
        pb = pbook(att)
        lv, pv, pvc, pvd = (np.zeros(pb.nleg), np.zeros(pb.npkg), np.zeros(pb.npkg),
                            np.zeros(pb.npkg))
        _check(vk.cohort_values_mtab(pb, mi.ctx, mi.t, lv, pv, pvc, pvd), 'MTab')
        _book(pb.npkg, pb.nleg, t0, self)
        return risk.UnitValues(lv, pv, pvc, pvd)


class LazyValues:
    """UnitValues computed when read: ``pvd`` alone values only packages with a derivative
    part (the margin needs nothing else); ``pv``, ``pvc``, ``lv`` value the packages held."""
    __slots__ = ('att', 'u', 'mi', '_full', '_pvd', 'lk', 'pk', 'pkd', 'labels')

    def __init__(self, att, u, mi):
        self.att, self.u, self.mi = att, u, mi
        self._full = None
        self._pvd = None
        self.lk = self.pk = self.pkd = None
        self.labels = ()

    def _value(self, rows):
        t0 = _pc()
        pb = pbook(self.att)
        lv, pv, pvc, pvd = (np.zeros(pb.nleg), np.zeros(pb.npkg), np.zeros(pb.npkg),
                            np.zeros(pb.npkg))
        _check(vk.rows_values(pb, self.mi.ctx, rows, lv, pv, pvc, pvd), 'Lazy')
        _book(len(rows), pb.nleg, t0, None)
        return lv, pv, pvc, pvd

    def _all(self):
        if self._full is None:
            rows = np.flatnonzero(np.asarray(self.u) != 0).astype(np.int64)
            self._full = self._value(rows)
        return self._full

    @property
    def pvd(self):
        if self._full is not None:
            return self._full[3]
        if self._pvd is None:
            hd = np.asarray(self.att.book.pk_has_deriv, bool) & (np.asarray(self.u) != 0)
            rows = np.flatnonzero(hd).astype(np.int64)
            self._pvd = (np.zeros(self.att.book.npkg) if not len(rows)
                         else self._value(rows)[3])
        return self._pvd

    @property
    def pv(self):
        return self._all()[1]

    @property
    def pvc(self):
        return self._all()[2]

    @property
    def lv(self):
        return self._all()[0]


class Lazy:
    def __call__(self, d, att, u, mi):
        return LazyValues(att, u, mi)
