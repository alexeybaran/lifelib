"""Haircuts on receipts and on sale proceeds: a generic mechanism (no regulatory content).

A framework layer (e.g. default and downgrade costs of a regulatory projection) supplies the
rules as data; the core applies them where cash arrives:

* on **receipts** (``on='receipts'``): a share of each scheduled receipt of a package's cash
  legs is not received (the shortfall is a loss of the month);
* on **sale proceeds** (``on='sales'``): a share of the value of the cash legs sold is not
  received.

A rule matches packages by a contract attribute (``attr``: 'family', 'rating', 'issuer', any
key of the contract dict; ``value``: the attribute's value, or '*' for every package) and,
optionally, by the time since purchase (``max_months_held``: applies while the package has
been held at most that many months).  A package's rate is the largest matching rule's.

A rule's ``rate`` may be a **schedule by holding period** (a tuple): ``rate[k]`` applies while
the package has been held in period k -- months ``k * period_months + 1`` to ``(k + 1) *
period_months`` -- and the last entry thereafter (a framework's cumulative default cost, which
grows with the years held).  The clock of packages held before the run (``Haircuts.clock``):
'purchase' (default) counts them as held for a large number of months; 'run' counts from the
run's first month (held 1 in month v0) -- e.g. a regulatory projection that indexes initial
assets by projection year and purchases by the time since purchase.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class HaircutRule:
    on: str                         # 'receipts' | 'sales'
    attr: str                       # contract attribute
    value: object                   # its value, or '*'
    rate: object                    # float, or a tuple: the rate by holding period
    max_months_held: int = -1       # -1: any holding period
    period_months: int = 12         # length of a period of a schedule ``rate``

    def __post_init__(self):
        if isinstance(self.rate, (tuple, list)):
            if len(self.rate) == 0:
                raise ValueError('a haircut schedule needs at least one rate')
            if int(self.period_months) < 1:
                raise ValueError('period_months must be >= 1')
            object.__setattr__(self, 'rate', tuple(float(x) for x in self.rate))

    @property
    def scheduled(self):
        return isinstance(self.rate, tuple)

    def nonzero(self):
        return any(x != 0.0 for x in self.rate) if self.scheduled else self.rate != 0.0

    def at(self, held, n):
        """The rate of each of ``n`` packages: a constant, or the schedule read at the
        months ``held`` (period k = (held - 1) // period_months, the last entry after)."""
        if not self.scheduled:
            return self.rate
        if held is None:
            raise ValueError('a haircut schedule needs months held')
        k = (np.asarray(held, dtype=np.int64) - 1) // int(self.period_months)
        k = np.clip(k, 0, len(self.rate) - 1)
        return np.asarray(self.rate)[k] * np.ones(n)


CLOCKS = ('purchase', 'run')


@dataclass(frozen=True)
class Haircuts:
    rules: tuple = ()
    clock: str = 'purchase'         # packages held before the run: 'purchase' (a large
                                    # number of months) or 'run' (months since the run's v0)

    def __post_init__(self):
        if self.clock not in CLOCKS:
            raise ValueError(f'Haircuts.clock must be one of {CLOCKS}, not {self.clock!r}')

    def any(self, on):
        return any(r.on == on and r.nonzero() for r in self.rules)

    def masks(self, book, on):
        """((rule, mask, max_months_held), ...) of the rules for ``on``: the attribute part,
        computed once per book (the holding-period part is applied by ``apply``)."""
        out = []
        for r in self.rules:
            if r.on != on or not r.nonzero():
                continue
            if r.value == '*':
                m = np.ones(book.npkg, dtype=bool)
            elif r.attr == 'family':
                m = np.array([f == r.value for f in book.pk_family], dtype=bool)
            else:
                m = np.array([c.get(r.attr) == r.value for c in book.contracts], dtype=bool)
            out.append((r, m, r.max_months_held))
        return tuple(out)

    @staticmethod
    def apply(masks, npkg, held=None):
        """Rates per package from ``masks`` and the months held."""
        out = np.zeros(npkg)
        for r, m, mx in masks:
            if mx >= 0:
                if held is None:
                    raise ValueError('a haircut rule with a holding period needs months held')
                m = m & (np.asarray(held) <= mx)
            out = np.where(m, np.maximum(out, r.at(held, npkg)), out)
        return out

    def rates(self, book, on, held=None):
        """Rate per package of ``book`` for ``on`` ('receipts' | 'sales'); ``held``: months
        held per package (for rules with a holding period)."""
        out = np.zeros(book.npkg)
        for r in self.rules:
            if r.on != on or not r.nonzero():
                continue
            if r.value == '*':
                m = np.ones(book.npkg, dtype=bool)
            elif r.attr == 'family':
                m = np.array([f == r.value for f in book.pk_family], dtype=bool)
            else:
                m = np.array([c.get(r.attr) == r.value for c in book.contracts], dtype=bool)
            if r.max_months_held >= 0:
                if held is None:
                    raise ValueError('a haircut rule with a holding period needs months held')
                m &= np.asarray(held) <= r.max_months_held
            out = np.where(m, np.maximum(out, r.at(held, book.npkg)), out)
        return out


NO_HAIRCUTS = Haircuts()
