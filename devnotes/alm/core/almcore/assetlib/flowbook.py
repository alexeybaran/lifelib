"""FlowBook: rows supplied by a Cell-modelled asset (ARCHITECTURE 3, 4.2; X-ABS hand-off).

A row is one tradable unit (an ABS tranche per unit of original face, a loan pool share, any
asset whose cash flows a model computes rather than a contract schedule).  The supplier hands
the portfolio the three unit-economics tables on one path:

* ``R[row, month]``  realised receipts per unit in model month ``month`` on the path (local
  currency of the row): read only month by month, as they are received;
* ``E[row, node, month]`` expected receipts per unit in month ``month`` >= ``node`` as of node
  ``node`` (the supplier's projection on the market observed at the node: no look-ahead);
  NaN where not supplied.  Read by decisions at the node (liquidity ladder).  Required at
  every node a decision reads the row (a missing one raises);
* ``V[row, node]``   value per unit at time node ``node`` (local currency), the supplier's
  conditional valuation at that node (no look-ahead); NaN where not supplied;
* ``K[row, node, j]`` value(shock j) - value(base) per unit at ``node`` for the shocks named
  ``k_labels[j]`` (local currency); optional.
* ``last[row]`` (ABS-3) the model month of the row's last possible payment (a legal final
  maturity: path-independent, known when the row is created), its maturity ``pk_last_pay``
  -- read by decisions as the row's tenor and life.  Optional: when omitted, the last month
  with a realised receipt is used, which reads the path after a node whenever the row's end
  depends on the path (prepayment, calls): a supplier of path-dependent rows must state it.
* ``L[row, node]`` (tenth-check review of ABS-3, M1) the model month of the row's last EXPECTED
  receipt as of ``node`` -- the supplier's statement, independent of the model's horizon (it
  may lie beyond it); NaN where not stated; a month before ``node`` means nothing more is
  expected.  Decisions read it as the row's tenor (``expected_last``).  Where it is not stated
  the core falls back to the last month of E with a receipt beyond a relative tolerance -- E
  stops at the horizon, so that fallback truncates a longer tenor at the horizon: a supplier
  whose rows outlive the horizon states L.

Unlike a ``LegBook`` the rows were computed by a model, so a FlowBook is attached to one path
(its tables are path data).  Names: ``ccy`` per row is a currency **name**, resolved when the
book is attached to a scenario set, like every other book.  The portfolio sees a FlowBook
through the same interface as a leg book (packages of one cash leg, ratio 1, no netting set):
``values``, ``value_risk``, ``receipts`` dispatch on ``book.kind``.
"""
from __future__ import annotations

import numpy as np

from .attach import Attached, LabelError, _lookup


class FlowBook:
    kind = 'flows'
    E = None                      # (books pickled before the expected-receipts column)
    last = None                   # (books pickled before the stated maturity)
    L = None                      # (books pickled before the stated expected last month)
    E_RTOL = 1e-12                # the fallback from E: a receipt counts beyond this x the row's largest

    def __init__(self, contracts, ccy, R, V, conv, K=None, k_labels=(), source='', E=None,
                 last=None, L=None):
        n = len(contracts)
        self.contracts = tuple(contracts)
        self.ccy_names = tuple(ccy)
        self.R = np.ascontiguousarray(R, dtype=float).reshape(n, -1)
        self.V = np.ascontiguousarray(V, dtype=float).reshape(n, -1)
        self.E = None if E is None else np.ascontiguousarray(E, dtype=float)
        if self.E is not None and self.E.shape[:1] != (n,):
            raise ValueError(f'E must be [rows, nodes, months], got {self.E.shape}')
        self.K = None if K is None else np.ascontiguousarray(K, dtype=float)
        self.k_labels = tuple(k_labels)
        self.conv = conv
        self.source = source
        self.last = None if last is None else np.asarray(last, np.int64).reshape(n).copy()
        self.L = None if L is None else np.asarray(L, dtype=float).reshape(n, -1).copy()
        self._init()

    def _init(self, origin=None, cost=None):
        n = len(self.contracts)
        self.npkg = self.nleg = n
        self.names = {'ccy': tuple(sorted(set(self.ccy_names))), 'curve': (), 'index': (),
                      'netting': ()}
        self.lg_ccy_local = np.array([self.names['ccy'].index(c) for c in self.ccy_names],
                                     dtype=np.int64)
        self.pk_lo = np.arange(n + 1, dtype=np.int64)
        self.pk_leg = np.arange(n, dtype=np.int64)
        self.pk_ratio = np.ones(n)
        self.lg_deriv = np.zeros(n, dtype=bool)
        self.pk_deriv_ratio = np.zeros(n)
        self.pk_cash_ratio = np.ones(n)
        self.pk_has_deriv = np.zeros(n, dtype=bool)
        self.pk_netting = -np.ones(n, dtype=np.int64)
        self.pk_family = tuple(c.get('family', 'FLOWS') for c in self.contracts)
        self.pk_liq_rank = np.array([c.get('liq_rank', 60) for c in self.contracts], np.int64)
        from ..scenariolib.schema import node_date
        last = np.zeros(n, dtype=np.int64)
        stated = getattr(self, 'last', None)
        for i in range(n):
            if stated is not None:
                m = int(stated[i])
            else:
                nz = np.nonzero(self.R[i])[0]
                m = int(nz[-1]) if len(nz) else -1
            last[i] = node_date(self.conv.base_date, m + 1)     # month m closes at node m + 1
        self.pk_last_pay = last
        self.pk_origin = (np.column_stack([np.full(n, -1), np.arange(n)]).astype(np.int64)
                          if origin is None else np.asarray(origin, np.int64).reshape(n, 2))
        self.pk_cost = np.full(n, np.nan) if cost is None else np.asarray(cost, float)
        self._att = {}

    def __getstate__(self):
        d = dict(self.__dict__)
        d.pop('_att', None)
        d.pop('_last_month', None)
        d.pop('_codes', None)
        return d

    def __setstate__(self, d):
        self.__dict__.update(d)
        self._att = {}

    @property
    def nflows(self):
        return int(np.count_nonzero(self.R))

    @property
    def pk_last_month(self):
        x = self.__dict__.get('_last_month')
        if x is None:
            x = self.__dict__['_last_month'] = np.array(
                [self.conv.month(d) for d in self.pk_last_pay], dtype=np.int64)
        return x

    def expected_last(self, node):
        """[npkg] model month of each row's last expected receipt as of ``node`` (from E; the
        tenor a decision at the node reads, core change 3); the stated maturity
        (``pk_last_month``) where no expectation is supplied at the node; ``node - 1`` for a
        row expected to receive nothing more."""
        out = np.array(self.pk_last_month, dtype=np.int64)
        node = int(node)
        stated = np.zeros(len(out), bool)
        L = getattr(self, 'L', None)
        if L is not None and 0 <= node < L.shape[1]:
            # the supplier's statement (independent of the horizon; tenth-check review, M1)
            v = L[:, node]
            stated = ~np.isnan(v)
            out[stated] = np.maximum(v[stated], node - 1).astype(np.int64)
        E = getattr(self, 'E', None)
        if E is None or node < 0 or node >= E.shape[1] or stated.all():
            return out
        # fallback from E (truncated at the horizon): the last month with a receipt beyond a
        # relative tolerance -- a residue of 1e-19 is not a receipt (review m2)
        e = E[:, node, node:]
        ok = ~np.isnan(e).any(axis=1) & ~stated
        a = np.abs(np.nan_to_num(e))
        nz = a > self.E_RTOL * a.max(axis=1, keepdims=True, initial=0.0)
        any_ = nz.any(axis=1)
        lastnz = e.shape[1] - 1 - np.argmax(nz[:, ::-1], axis=1)
        out[ok] = np.where(any_[ok], node + lastnz[ok], node - 1)
        return out

    def leg_units(self, q):
        return np.asarray(q, dtype=float)

    def live_flows(self, date):
        return int((self.pk_last_pay > date).sum())

    def attr(self, name, default=None):
        return tuple(c.get(name, default) for c in self.contracts)

    def deriv_view(self):
        return None

    def with_origin(self, cohort):
        return _copy(self, origin=np.column_stack([np.full(self.npkg, int(cohort)),
                                                   np.arange(self.npkg)]))

    def with_cost(self, cost):
        return _copy(self, cost=cost)


def _copy(b, rows=None, origin=None, cost=None):
    rows = np.arange(b.npkg) if rows is None else np.asarray(rows, np.int64)
    out = FlowBook.__new__(FlowBook)
    out.contracts = tuple(b.contracts[r] for r in rows)
    out.ccy_names = tuple(b.ccy_names[r] for r in rows)
    out.R, out.V = b.R[rows], b.V[rows]
    out.K = None if b.K is None else b.K[rows]
    out.E = None if getattr(b, 'E', None) is None else b.E[rows]
    out.k_labels, out.conv, out.source = b.k_labels, b.conv, b.source
    out.last = None if getattr(b, 'last', None) is None else b.last[rows]
    out.L = None if getattr(b, 'L', None) is None else b.L[rows]
    out._init(origin=b.pk_origin[rows] if origin is None else origin,
              cost=b.pk_cost[rows] if cost is None else cost)
    return out


def restate(book, like):
    """``book`` (the same rows re-supplied, e.g. on another path) with the stable ids and the
    price paid of ``like`` (core change 4, ABS-3)."""
    if book.npkg != like.npkg:
        raise ValueError(f'restate: {book.npkg} rows supplied for {like.npkg} carried')
    return _copy(book, origin=like.pk_origin, cost=like.pk_cost)


def take(book, rows):
    return _copy(book, rows)


def concat(books):
    books = [b for b in books if b is not None and b.npkg]
    T = max(b.R.shape[1] for b in books)
    N = max(b.V.shape[1] for b in books)
    out = FlowBook.__new__(FlowBook)
    out.contracts = tuple(c for b in books for c in b.contracts)
    out.ccy_names = tuple(c for b in books for c in b.ccy_names)
    out.R = np.concatenate([np.pad(b.R, ((0, 0), (0, T - b.R.shape[1]))) for b in books])
    out.V = np.concatenate([np.pad(b.V, ((0, 0), (0, N - b.V.shape[1])), constant_values=np.nan)
                            for b in books])
    if all(getattr(b, 'E', None) is not None for b in books):
        M = max(b.E.shape[2] for b in books)
        out.E = np.concatenate([np.pad(b.E, ((0, 0), (0, N - b.E.shape[1]), (0, M - b.E.shape[2])),
                                       constant_values=np.nan) for b in books])
    else:
        out.E = None
    labs = books[0].k_labels
    if all(b.K is not None and b.k_labels == labs for b in books):
        out.K = np.concatenate([np.pad(b.K, ((0, 0), (0, N - b.K.shape[1]), (0, 0)),
                                       constant_values=np.nan) for b in books])
        out.k_labels = labs
    else:
        out.K, out.k_labels = None, ()
    out.conv, out.source = books[0].conv, '+'.join(sorted({b.source for b in books}))
    out.last = (np.concatenate([b.last for b in books])
                if all(getattr(b, 'last', None) is not None for b in books) else None)
    if out.last is None and any(getattr(b, 'last', None) is not None for b in books):
        raise ValueError('concat: every flow book states its maturities (last) or none does')
    if any(getattr(b, 'L', None) is not None for b in books):
        nl = max(b.L.shape[1] for b in books if getattr(b, 'L', None) is not None)
        out.L = np.concatenate([np.pad(b.L, ((0, 0), (0, nl - b.L.shape[1])), constant_values=np.nan)
                                if getattr(b, 'L', None) is not None
                                else np.full((b.npkg, nl), np.nan) for b in books])
    else:
        out.L = None
    out._init(origin=np.concatenate([b.pk_origin for b in books]),
              cost=np.concatenate([b.pk_cost for b in books]))
    return out


class AttachedFlows(Attached):
    pass


REQUIRED = ('R', 'V')          # realised receipts, values: every row, every month it is held
OPTIONAL = ('E', 'K')          # expectations (required at a node a decision reads the row) and
                               # risk (a plan column not supplied raises at use, except other
                               # currencies' rate shocks: zero)


def attach_flows(book, info, csa, label):
    for col in REQUIRED:
        x = getattr(book, col, None)
        if x is None or np.asarray(x).ndim != 2 or np.asarray(x).shape[0] != book.npkg:
            raise LabelError(f'{label}: the supplier did not provide the required column {col} '
                             f'(FlowBook contract: required {REQUIRED}, optional {OPTIONAL})')
    codes = {'ccy': np.array([_lookup(info.currencies, n, 'currency', 'scenario set', label)
                              for n in book.names['ccy']], dtype=np.int64),
             'curve': np.zeros(0, np.int64), 'index': np.zeros(0, np.int64),
             'netting': np.zeros(0, np.int64)}
    lg_ccy = codes['ccy'][book.lg_ccy_local] if book.npkg else np.zeros(0, np.int64)
    return AttachedFlows(book, None, lg_ccy, lg_ccy.copy(), book.pk_netting.copy(), info.key,
                         None if csa is None else csa.key, codes)


# ------------------------------------------------------------------ unit economics

def values(att, ctx):
    from .risk import UnitValues
    b = att.book
    node = int(ctx.as_of)
    if node >= b.V.shape[1]:
        raise LabelError(f'flow book {b.source!r}: no value supplied at node {node}')
    lv = np.array(b.V[:, node], dtype=float)
    if np.any(np.isnan(lv)):
        raise LabelError(f'flow book {b.source!r}: no value supplied at node {node}')
    f = np.array([ctx.fx_today(int(k)) for k in att.lg_ccy]) if b.npkg else np.zeros(0)
    pv = lv * f
    return UnitValues(lv, pv, pv.copy(), np.zeros(b.npkg))


def value_risk(att, ctx, plan, shocked=None):
    from .risk import UnitValues
    u = values(att, ctx)
    b = att.book
    J = plan.nj
    node = int(ctx.as_of)
    lk = np.zeros((b.npkg, J))
    f = u.pv / np.where(u.lv == 0.0, 1.0, u.lv)
    for j, lab in enumerate(plan.labels):
        sh = plan.shocks[j]
        if b.K is not None and lab in b.k_labels:
            if node >= b.K.shape[1] or np.isnan(b.K[:, node, b.k_labels.index(lab)]).any():
                raise LabelError(f'flow book {b.source!r}: no risk {lab!r} supplied at node '
                                 f'{node} (the FlowBook contract: K at every node a decision '
                                 'reads the row)')
            lk[:, j] = b.K[:, node, b.k_labels.index(lab)]
        elif sh.kind == 'fx':
            continue                                   # package level below
        elif b.K is None or sh.kind in ('spread', 'basis'):
            continue                                   # not supplied: no exposure stated
        elif sh.kind in ('keyrate', 'parallel') and sh.ccy is not None \
                and sh.ccy not in b.ccy_names:
            continue                                   # another currency's rates: no exposure
        else:
            raise LabelError(f'flow book {b.source!r} supplies no column {lab!r}')
    pk = lk * f[:, None]
    for j, sh in enumerate(plan.shocks):
        if sh.kind == 'fx':
            k = info_ccy(ctx, sh.ccy)
            pk[:, j] = np.where(att.lg_ccy == k, u.pv * sh.size, 0.0)
    return UnitValues(u.lv, u.pv, u.pvc, u.pvd, lk, pk, np.zeros_like(pk), plan.labels)


def info_ccy(ctx, name):
    return ctx.info.currencies.index(name)


def receipts(att, fix, m0, nm):
    b = att.book
    out = np.zeros((b.npkg, nm))
    lo, hi = max(m0, 0), min(m0 + nm, b.R.shape[1])
    if hi > lo:
        out[:, lo - m0:hi - m0] = b.R[:, lo:hi]
    return out


def expected(book, node):
    """Expected receipts per unit as of ``node`` [rows, months] (months before the node: 0).
    A row without expectations at the node raises: realised receipts are never read ahead."""
    E = getattr(book, 'E', None)
    if E is None or node >= E.shape[1] or np.isnan(E[:, node, node:]).any():
        raise ValueError(f'{book.source or "flow book"}: no expected receipts supplied at node '
                         f'{node} (the FlowBook contract: E[row, node, month] at every node a '
                         'decision reads the row)')
    out = np.nan_to_num(E[:, node, :])
    out[:, :node] = 0.0
    return out
