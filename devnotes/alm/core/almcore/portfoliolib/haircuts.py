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
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class HaircutRule:
    on: str                         # 'receipts' | 'sales'
    attr: str                       # contract attribute
    value: object                   # its value, or '*'
    rate: float
    max_months_held: int = -1       # -1: any holding period


@dataclass(frozen=True)
class Haircuts:
    rules: tuple = ()

    def any(self, on):
        return any(r.on == on and r.rate != 0.0 for r in self.rules)

    def masks(self, book, on):
        """((rate, mask, max_months_held), ...) of the rules for ``on``: the attribute part,
        computed once per book (the holding-period part is applied by ``apply``)."""
        out = []
        for r in self.rules:
            if r.on != on or r.rate == 0.0:
                continue
            if r.value == '*':
                m = np.ones(book.npkg, dtype=bool)
            elif r.attr == 'family':
                m = np.array([f == r.value for f in book.pk_family], dtype=bool)
            else:
                m = np.array([c.get(r.attr) == r.value for c in book.contracts], dtype=bool)
            out.append((r.rate, m, r.max_months_held))
        return tuple(out)

    @staticmethod
    def apply(masks, npkg, held=None):
        """Rates per package from ``masks`` and the months held."""
        out = np.zeros(npkg)
        for rate, m, mx in masks:
            if mx >= 0:
                if held is None:
                    raise ValueError('a haircut rule with a holding period needs months held')
                m = m & (np.asarray(held) <= mx)
            out = np.where(m, np.maximum(out, rate), out)
        return out

    def rates(self, book, on, held=None):
        """Rate per package of ``book`` for ``on`` ('receipts' | 'sales'); ``held``: months
        held per package (for rules with a holding period)."""
        out = np.zeros(book.npkg)
        for r in self.rules:
            if r.on != on or r.rate == 0.0:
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
            out = np.where(m, np.maximum(out, r.rate), out)
        return out


NO_HAIRCUTS = Haircuts()
