"""Monthly outputs of the step: measures computed from a month's identities (``step.Month``)
and reducers that turn granular rows into what an output specification asks for (X3).

Measures restated from Milestone I's read-backs (``cells_run.py``):
  shortfall       borrowing needed at the month end (``shortfall``)
  limit_breaches  the mandate's limits breached after the month (``limit_breaches``)
"""
from __future__ import annotations

import numpy as np

import env

env.setup()

from model import helpers as mh  # noqa: E402


def shortfall(M, fxv):
    return float(np.maximum(0.0, -M.cash) @ fxv)


def limit_breaches(M, books, fxv, limits, codes):
    """{'attr:name': share} breached after month t (Milestone I ``limit_breaches``; valuation
    'all')."""
    q = M.qty
    lims = tuple(limits)
    attrs = sorted({lim.attr for lim in lims})
    inv = {a: {} for a in attrs}
    tot = 0.0
    for d in q:
        b = books[d]
        con = b.contracts
        ccy = np.asarray(b.pk_ccy)
        x = np.asarray(q[d], float) * np.asarray(M.vals[d].pvc, float)
        tot += float(x.sum())
        for a in attrs:
            dd = inv[a]
            for p in np.nonzero(x)[0]:
                nm = int(ccy[p]) if a == 'ccy' else (con[p].get(a) if p < len(con) else None)
                nm = mh.limit_key(a, nm, codes)
                dd[nm] = dd.get(nm, 0.0) + float(x[p])
    base = tot + float(M.cash @ fxv)
    out = {}
    if base <= 0:
        return out
    for lim in lims:
        dd = inv.get(lim.attr, {})
        keyed = {mh.limit_key(lim.attr, k, codes): (lo, hi) for k, lo, hi in lim.per_key}
        exempt = {mh.limit_key(lim.attr, k, codes) for k in lim.exempt}
        names = set(dd) | set(keyed)
        for nm in sorted(names, key=repr):
            if nm is None or nm in exempt:
                continue
            lo, hi = keyed.get(nm, (lim.min_share, lim.max_share))
            if nm not in keyed and lim.per_key and lim.max_share == float('inf') \
                    and lim.min_share <= 0:
                continue
            v = dd.get(nm, 0.0)
            lb = mh.limit_label(lim.attr, nm, codes)
            if v > hi * base * (1 + 1e-9):
                out[f'{lim.attr}:{lb}'] = v / base
            if lo > 0 and v < lo * base * (1 - 1e-9):
                out[f'{lim.attr}:{lb}:min'] = v / base
    return out


# ------------------------------------------------------------------------------ X3: reducers

MEASURES = ('units', 'value', 'value_cash', 'value_deriv', 'book')
LEVELS = ('none', 'portfolio', 'class', 'cohort', 'instrument')


class Reducer:
    """Output specification + reducers (PLAN-M2 B2).  ``level``:

      portfolio   per month: MEASURES summed by instrument currency [m, C + 1]
      class       per month: by class (``class_attr`` of the contract, + other) and currency
                  [m, K + 1, C + 1] (the default aggregated output)
      cohort      per month: {cohort: [m, C + 1]}
                  (currency column C: packages with legs in several currencies)
      instrument  per month: the held rows: cohort, row, origin (cohort, row), MEASURES [m, n]

    Every level also keeps cash [C], collateral total [C], receipts [C], trade cash [C] and
    the month's value.  Measures per held row: units u, u pv, u pvc, u pvd (reporting
    currency) and u x price paid (book value).  Reducers are sums (np.bincount); ratios are
    ratios of these sums.  ``months``: the months to keep (None: all); ``sink``: None keeps
    records in memory (``self.out``), else ``sink(t, record)`` receives each (streamed)."""

    def __init__(self, level, C, classes, class_attr='sector', months=None, sink=None,
                 open_cost=None):
        if level not in LEVELS:
            raise ValueError(f'output level {level!r}')
        self.level = level
        self.C = C
        self.classes = {c: i for i, c in enumerate(classes)}
        self.K = len(classes) + 1           # + other
        self.class_attr = class_attr
        self.months = None if months is None else frozenset(months)
        self.sink = sink
        self.out = [] if sink is None else None
        self._keys = {}
        self.open_cost = open_cost      # price of the opening lots (no price recorded on them)
        self._ucache = {}

    def keys(self, att):
        e = self._keys.get(id(att))
        if e is not None and e[0] is att:
            return e[1]
        b = att.book
        k = np.asarray([self.classes.get(c.get(self.class_attr), self.K - 1)
                        for c in b.contracts], np.int64)
        ccy = np.asarray(b.pk_ccy, np.int64)
        ccy = np.where(ccy < 0, self.C, ccy)  # packages of several currencies: column C
        key = k * (self.C + 1) + ccy
        cost = np.asarray(b.pk_cost, float)
        m = np.isnan(cost)
        if m.any():
            cost = cost.copy()
            org = np.asarray(b.pk_origin)[m]
            cost[m] = (self.open_cost[org[:, 1]] if self.open_cost is not None
                       and np.all(org[:, 0] == 0) else 0.0)
        self._keys[id(att)] = (att, (key, ccy, cost))
        return key, ccy, cost

    def __call__(self, M):
        if self.level == 'none' or (self.months is not None and M.t not in self.months):
            return None
        C, K = self.C + 1, self.K
        rec = dict(t=M.t, cash=M.cash, coll=M.coll.sum(axis=0), receipts=M.receipts,
                   trade_cash=M.trade_cash, value=M.value)
        lv = self.level
        if lv in ('portfolio', 'class'):
            n = K * C if lv == 'class' else C
            acc = np.zeros((len(MEASURES), n))
        elif lv == 'cohort':
            acc = {}
        else:
            parts = []
        if len(self._keys) > len(M.books):     # drop the keys of books no longer held
            live = {id(b) for b in M.books.values()}
            self._keys = {k: e for k, e in self._keys.items() if k in live}
        if lv != 'instrument':
            self._ucache = {d: e for d, e in self._ucache.items() if d in M.qty}
        for d, u in M.qty.items():
            att = M.books[d]
            key, ccy, cost = self.keys(att)
            v = M.vals[d]
            if lv != 'instrument':
                g = key if lv == 'class' else ccy
                m = n if lv != 'cohort' else C
                # units and book value change only with the units: kept per cohort while the
                # carry's units array is the same object (the step never changes one in place)
                e = self._ucache.get(d)
                if e is None or e[0] is not u or e[1] is not att:
                    e = self._ucache[d] = (u, att, np.bincount(g, u, minlength=m),
                                           np.bincount(g, u * cost, minlength=m))
                rows = (e[2], np.bincount(g, u * v.pv, minlength=m),
                        np.bincount(g, u * v.pvc, minlength=m),
                        np.bincount(g, u * v.pvd, minlength=m), e[3])
                if lv == 'cohort':
                    acc[d] = np.stack(rows)
                else:
                    for i in range(len(MEASURES)):
                        acc[i] += rows[i]
            else:
                W = (u, u * v.pv, u * v.pvc, u * v.pvd, u * cost)
                h = np.flatnonzero(u)
                org = att.book.pk_origin[h]
                parts.append((np.full(len(h), d, np.int64), h, org,
                              np.stack([w[h] for w in W])))
        if lv == 'class':
            rec['by'] = acc.reshape(len(MEASURES), K, C)
        elif lv in ('portfolio', 'cohort'):
            rec['by'] = acc
        else:
            if parts:
                rec['cohort'] = np.concatenate([p[0] for p in parts])
                rec['row'] = np.concatenate([p[1] for p in parts])
                rec['origin'] = np.concatenate([p[2] for p in parts])
                rec['m'] = np.concatenate([p[3] for p in parts], axis=1)
        if self.sink is None:
            self.out.append(rec)
        else:
            self.sink(M.t, rec)
        return None


class FileSink:
    """Streams each month's record to one binary file (numpy arrays, pickled dict)."""

    def __init__(self, path):
        import pickle
        self._pickle = pickle
        self.f = open(path, 'wb')
        self.bytes = 0

    def __call__(self, t, rec):
        b = self._pickle.dumps(rec, protocol=5)
        self.f.write(b)
        self.bytes += len(b)

    def close(self):
        self.f.close()

    @staticmethod
    def read(path):
        import pickle
        out = []
        with open(path, 'rb') as f:
            while True:
                try:
                    out.append(pickle.load(f))
                except EOFError:
                    return out
