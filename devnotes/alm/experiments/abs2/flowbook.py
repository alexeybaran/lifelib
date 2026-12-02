"""FlowBook: rows of supplied cash flows (ARCHITECTURE 4.2), the hand-off of Cell-modelled assets (X-ABS contract, unchanged).

A row is one tradable unit (here: one ABS tranche, per unit of original face). The book carries
the three unit-economics matrices on one path: R[row, month] receipts, V[row, date] value at
each valuation date (conditional expected flows, no look-ahead), K[row, date, shock] =
value(shock) - value(base). Like FixedBook it is immutable data; unlike FixedBook its rows were
computed by a model (loans + waterfall Cells), not prepared from contract terms.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FlowBook:
    labels: tuple
    ccy: np.ndarray        # [n] currency index
    R: np.ndarray          # [n, months] receipts per unit
    V: np.ndarray          # [n, dates] value per unit at each valuation date
    K: np.ndarray          # [n, dates, shocks] risk per unit
    dates: tuple           # valuation months

    @property
    def n(self):
        return len(self.labels)


def receipts(book, qty, t):
    """Cash received in month t for units held qty [n] (by currency would group on ccy)."""
    return float(np.dot(qty, book.R[:, t]))


def value(book, qty, d):
    return float(np.dot(qty, book.V[:, d]))


def risk(book, qty, d):
    return qty @ book.K[:, d, :]


def concat(*books):
    """Rows of several books as one (the portfolio sees one R / V / K whatever the source)."""
    return FlowBook(labels=sum((b.labels for b in books), ()),
                    ccy=np.concatenate([b.ccy for b in books]),
                    R=np.concatenate([b.R for b in books]), V=np.concatenate([b.V for b in books]),
                    K=np.concatenate([b.K for b in books]), dates=books[0].dates)
