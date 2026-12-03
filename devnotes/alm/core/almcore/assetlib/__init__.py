"""assetlib: contracts -> prepared leg books (packages of legs) -> unit economics.

* ``books``    contract dicts -> ``LegBook`` (BondPortfolio schedules via ``sched``); names of
  currencies, curve roles, indices and netting sets are kept on the book;
  ``take`` / ``concat`` / ``reprice`` / ``merge`` for cohorts and candidate pools.
* ``attach``   names -> the scenario set's integer codes, once (``attach(book, info, csa)``).
* ``flowbook`` rows supplied by a Cell-modelled asset (R, V, K tables), same interface.
* ``legkern``  the one leg kernel (values, sparse analytic risk, receipts, package FX).
* ``risk``     the bridge from marketlib shocks to kernel columns; ``value_risk`` /
  ``values`` / ``receipts``: the unit-economics entry points (R, V, K).
"""
from . import attach as attach_mod, books, flowbook, legkern, risk
from .attach import Attached, LabelError, attach
from .books import Conventions, LegBook, prepare, take as take_legs, concat as concat_legs, reprice, \
    shift_float_spread, dated_book
from .flowbook import FlowBook
from .risk import RiskPlan, values, value_risk, receipts, UnitValues


def take(book, rows):
    """Sub-book of packages ``rows`` (leg book or flow book; attached books are unwrapped)."""
    b = book.book if isinstance(book, Attached) else book
    return flowbook.take(b, rows) if b.kind == 'flows' else books.take(b, rows)


def concat(bs):
    """One book of several (all leg books, or all flow books)."""
    bs = [b.book if isinstance(b, Attached) else b for b in bs if b is not None]
    bs = [b for b in bs if b.npkg]
    kinds = {b.kind for b in bs}
    if len(kinds) > 1:
        raise TypeError('concat: leg books and flow books are concatenated separately')
    return flowbook.concat(bs) if kinds == {'flows'} else books.concat(bs)


def merge(parts):
    """Cohort merging: the live rows of several cohorts folded into one book per kind.

    ``parts``: list of (book, rows).  Returns ``(merged, rowmap)`` per book kind present, as a
    list of (book, rowmap) with ``rowmap[i] = (part index, row)``.  Every package keeps its
    stable origin id (``pk_origin``: cohort and row where it was created) and its cost column.
    Values of a merged book equal the values of its parts row for row (the kernel's result does
    not depend on how rows are blocked)."""
    out = []
    for kind in ('legs', 'flows'):
        sel = [(i, (b.book if isinstance(b, Attached) else b), np.asarray(r, np.int64))
               for i, (b, r) in enumerate(parts)
               if (b.book if isinstance(b, Attached) else b).kind == kind and len(r)]
        if not sel:
            continue
        book = concat([take(b, r) for _, b, r in sel])
        rowmap = np.concatenate([np.column_stack([np.full(len(r), i), r]) for i, _, r in sel])
        out.append((book, rowmap))
    return out


import numpy as np  # noqa: E402
