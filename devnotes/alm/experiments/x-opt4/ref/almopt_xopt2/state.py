"""Decision inputs (copied from x-opt/optlib/problem.py: Holdings, Candidates, LiabTarget,
DecisionMarket, terms_hash).  Plain dataclasses of arrays."""
from dataclasses import dataclass

import numpy as np

KR_SCALE = 1e4
KEYS = ('2y', '5y', '10y', '20y', '30y')
CCY = ('USD', 'EUR', 'GBP', 'JPY')


@dataclass
class Holdings:
    """State at the decision: held units (stable ids) and cash before trades."""
    cohort: np.ndarray        # [N] int
    row: np.ndarray           # [N] int
    q: np.ndarray             # [N] signed units held
    free: np.ndarray          # [N] units that may be sold (|q| minus encumbered)
    ev: object                # xo.ue.Eval-like: v, vcash, vccy, kr, krd, lad, carry, notional, cost
    attrs: dict               # issuer, rating, sector, ccy, deriv, netting, kind  ([N] each)
    cash: np.ndarray          # [C] local, before trades


@dataclass
class Candidates:
    book: object              # prepared pool (xo.ue.Book-like: u_* attributes)
    ev: object
    tiehash: np.ndarray       # [M] in [0, 1): deterministic hash of the terms

    @property
    def attrs(self):
        b = self.book
        return dict(issuer=b.u_issuer, rating=b.u_rating, sector=b.u_sector, ccy=b.u_ccy,
                    deriv=b.u_deriv, netting=b.u_netting, kind=b.u_kind, lot=b.u_lot,
                    min=b.u_min)


@dataclass
class LiabTarget:
    value_ccy: np.ndarray     # [C] reporting
    kr: np.ndarray            # [C*J] reporting per bp (value(shocked) - value(base))
    lad: np.ndarray           # [C, B] cumulative outflows, local


@dataclass
class DecisionMarket:
    as_of: int
    fx: np.ndarray            # [C] reporting per unit


def terms_hash(book):
    """Deterministic hash in [0, 1) of each unit's terms (not its position in the pool), so
    that a re-ordered pool breaks ties the same way."""
    cols = [book.u_issuer, book.u_kind, book.u_ccy, book.u_tenor, book.u_netting,
            np.round(np.asarray(book.P @ np.ones(book.nl)) * 1e6).astype(np.int64)]
    # coupons of the first fixed leg (rounded) distinguish par / off-par bonds
    first = book.P.indices[book.P.indptr[:-1]]
    leg_amt = np.zeros(book.nl)
    np.maximum.at(leg_amt, book.f_leg, book.f_amt * (book.f_amt < 0.5))
    cols.append(np.round(leg_amt[first] * 1e7).astype(np.int64))
    hv = np.zeros(book.nu, dtype=np.uint64)
    for c in cols:
        x = np.asarray(c).astype(np.int64).view(np.uint64)
        hv = (hv ^ x) * np.uint64(1099511628211)
        hv ^= hv >> np.uint64(29)
    return (hv >> np.uint64(11)).astype(np.float64) / float(1 << 53)
