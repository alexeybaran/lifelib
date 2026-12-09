"""S1 stub core: the part every assembly style shares (PLAN-M2 row 12, v7 axis E).

Numerically trivial, shapes real: an instrument table (~50 rows), price and receipt kernels on
a flat rate, a step ``step(carry, month_inputs, policies, strategy) -> (carry, emitted)`` in the
month order of X1-SPEC section 2 (reduced: accrue, receipts, liability payment, value, plan,
apply, emit), between-decision policies as plain functions, a fixed-proportions strategy,
reducers, and a tiny PuLP-syntax layer with a fake solver.  Only the assembly layers
(``lib_e1``, ``lib_e2``, ``lib_e3``) differ between styles.
"""
import csv
from dataclasses import dataclass, field

import numpy as np

MONTHS = 600
DECISION_EVERY = 12
LAST_DECISION = 576            # decisions at 0, 12, ..., 576: 49
COST = 0.001                   # half-spread on value traded
BONDS = ('GOV', 'A', 'BBB')
SPREAD = {'GOV': 0.0, 'A': 0.005, 'BBB': 0.012, 'SWAP': 0.0}


class InputError(ValueError):
    pass


class PolicyError(ValueError):
    pass


# ------------------------------------------------------------------ instrument table

class Table:
    """Named columns of equal length; ``table['col']`` names the columns on a miss."""

    def __init__(self, columns):
        cols = {k: np.asarray(v) for k, v in columns.items()}
        n = {len(v) for v in cols.values()}
        if len(n) != 1:
            raise InputError(f'instrument table: columns of unequal length {n}')
        self.columns, self.n = cols, n.pop()

    def __getitem__(self, name):
        try:
            return self.columns[name]
        except KeyError:
            raise KeyError(f'instrument table has no column {name!r}; columns are '
                           f'{sorted(self.columns)}') from None

    def __len__(self):
        return self.n

    def __repr__(self):
        return f'<Table {self.n} rows: {", ".join(self.columns)}>'


def read_book(path):
    """Instrument table from a CSV with columns id, cls, coupon, maturity, units."""
    with open(path) as f:
        rows = list(csv.DictReader(f))
    conv = dict(id=int, coupon=float, maturity=int, units=float)
    return Table({k: [conv.get(k, str)(r[k]) for r in rows] for k in rows[0]})


def paths(n=1, seed=7, months=MONTHS):
    """Flat annual rate per month, shape (n, months + 1): a bounded random walk."""
    rng = np.random.default_rng(seed)
    steps = rng.normal(0.0, 0.0008, size=(n, months + 1))
    steps[:, 0] = 0.0
    return np.clip(0.03 + np.cumsum(steps, axis=1), 0.002, 0.08)


# ------------------------------------------------------------------ kernels

def price(tab, t, r):
    """Per-unit value at month t: a level-coupon bond (swaps: receive fixed, pay a par floater)."""
    n = np.maximum(tab['maturity'] - t, 0).astype(float)
    i = r / 12.0
    disc = (1.0 + i) ** -n
    bond = tab['coupon'] / 12.0 * (1.0 - disc) / i + disc
    swap = bond - 1.0
    v = np.where(tab['cls'] == 'SWAP', swap, bond)
    return np.where(n > 0, v, 0.0)


def receipts(tab, t, r):
    """Per-unit cash received in month t."""
    live = tab['maturity'] >= t
    bond = tab['coupon'] / 12.0 + (tab['maturity'] == t)
    swap = (tab['coupon'] - r) / 12.0
    return np.where(live & (t > 0), np.where(tab['cls'] == 'SWAP', swap, bond), 0.0)


# ------------------------------------------------------------------ carry, month inputs, month

@dataclass
class Carry:
    t: int
    qty: np.ndarray
    cash: float
    table: Table
    last_decision: tuple = None            # (month, dq)
    state: dict = field(default_factory=dict)


@dataclass
class MonthInputs:
    t: int
    rate: float
    liab_payment: float
    is_decision: bool


@dataclass
class Month:
    """The month's identities as policies see them; ``qty`` and ``cash`` move as each policy's
    trades are applied."""
    t: int
    table: Table
    price: np.ndarray
    qty: np.ndarray
    cash: float
    floor: float
    receipts: float
    liab_payment: float
    trades: np.ndarray

    @property
    def value(self):
        return self.qty * self.price

    @property
    def bond(self):
        return self.table['cls'] != 'SWAP'


@dataclass
class Policies:
    between: list = field(default_factory=list)   # in order; each f(month) -> dq or None
    outputs: list = field(default_factory=list)   # reducers; each r(month) -> dict or None
    floor: float = 0.01                           # cash floor, share of asset value


def _check(dq, m, who):
    if dq is None:
        return None
    dq = np.asarray(dq, float)
    if dq.shape != m.qty.shape:
        raise PolicyError(f'{who} at month {m.t} returned shape {dq.shape}; expected '
                          f'{m.qty.shape} (one unit change per instrument row)')
    if not np.isfinite(dq).all() or (m.qty + dq < -1e-9 * np.maximum(1, m.qty)).any():
        raise PolicyError(f'{who} at month {m.t}: not finite or sells more than held')
    return dq


def _apply(m, dq):
    v = dq * m.price
    m.cash -= v.sum() + COST * np.abs(v).sum()
    m.qty = m.qty + dq
    m.trades = m.trades + dq


def _name(f):
    return getattr(f, '__name__', type(f).__name__)


def step(c, mi, policies, strategy):
    tab = c.table
    p = price(tab, mi.t, mi.rate)
    rec = float(c.qty @ receipts(tab, mi.t, mi.rate))
    cash_pre = c.cash * (1.0 + mi.rate / 12.0) + rec - mi.liab_payment
    m = Month(mi.t, tab, p, c.qty.copy(), cash_pre, 0.0, rec, mi.liab_payment,
              np.zeros(tab.n))
    m.floor = policies.floor * float(m.value.sum())
    last, state = c.last_decision, c.state
    if mi.is_decision and strategy is not None:
        dq, state = strategy(m, c.state)
        dq = _check(dq, m, _name(strategy))
        if dq is not None:
            _apply(m, dq)
        last = (mi.t, m.trades.copy())
    else:
        for f in policies.between:
            dq = _check(f(m), m, _name(f))
            if dq is not None:
                _apply(m, dq)
    emitted = {}
    for r in policies.outputs:
        e = r(m)
        if e:
            emitted.update(e)
    return Carry(mi.t + 1, m.qty, m.cash, tab, last, state), emitted


def month_inputs(t, rates, liab):
    return MonthInputs(t, float(rates[t]), float(liab[t]),
                       t % DECISION_EVERY == 0 and t <= LAST_DECISION)


def opening(book, cash=0.02):
    """Carry at month 0: units from the table, cash as a share of its value."""
    qty = np.asarray(book['units'], float).copy()
    return Carry(0, qty, cash * float(qty @ price(book, 0, 0.03)), book)


def check_inputs(book, rates, liab, months):
    for name, a, n in (('rates', rates, months + 1), ('liabilities', liab, months)):
        if a is None:
            raise InputError(f'{name}: not given')
        if np.shape(a) != (n,) and not (name == 'rates' and np.ndim(a) == 1 and len(a) > n):
            raise InputError(f'{name}: shape {np.shape(a)}, expected ({n},)')
    if book is None:
        raise InputError('book: not given')


def run(book, rates, liab, policies, strategy, months=MONTHS, stop=None):
    """The month loop (A2s).  Returns (outputs, carry): outputs stacked by name (an array when
    emitted every month, else {month: value}); carry at the start of month ``stop`` (or the end)."""
    check_inputs(book, rates, liab, months)
    c = opening(book)
    out = {}
    end = months if stop is None else stop
    for t in range(end):
        c, e = step(c, month_inputs(t, rates, liab), policies, strategy)
        for k, v in e.items():
            out.setdefault(k, {})[t] = v
    res = {k: (np.array([d[t] for t in range(end)]) if len(d) == end else d)
           for k, d in out.items()}
    res['labels'] = {k: v for r in policies.outputs for k, v in getattr(r, 'labels', {}).items()}
    return res, c


def month(book, rates, liab, policies, strategy, t):
    """The month's identities at month t before any plan (what a policy receives)."""
    c = run(book, rates, liab, policies, strategy, stop=t)[1]
    mi = month_inputs(t, rates, liab)
    p = price(book, t, mi.rate)
    rec = float(c.qty @ receipts(book, t, mi.rate))
    m = Month(t, book, p, c.qty.copy(), c.cash * (1 + mi.rate / 12) + rec - mi.liab_payment,
              0.0, rec, mi.liab_payment, np.zeros(book.n))
    m.floor = policies.floor * float(m.value.sum())
    return m


# ------------------------------------------------------------------ library policies

def prorata_funding(m):
    """Raise cash up to the floor by selling every held bond row by one factor."""
    need = m.floor - m.cash
    if need <= 0:
        return None
    sellable = np.where(m.bond & (m.qty > 0), m.value, 0.0)
    net = sellable.sum() * (1.0 - COST)
    s = min(need / net, 1.0) if net > 0 else 0.0
    return -s * np.where(sellable > 0, m.qty, 0.0)


class FixedProportions:
    """Decision strategy: bond value by class held at fixed shares of (bonds + cash - floor),
    every held row of a class scaled by one factor; a class holding nothing buys its longest
    live row.  Shares: given, or the opening book's at the first decision."""

    def __init__(self, weights=None, column='cls'):
        self.weights, self.column = weights, column

    def classes(self, m):
        c = m.table[self.column]
        return np.array([BONDS.index(x) if x in BONDS else -1 for x in c])

    def target(self, m, state):
        if self.weights is not None:
            return np.asarray(self.weights, float), state
        if 'w' not in state:
            k = self.classes(m)
            H = np.bincount(k[k >= 0], m.value[k >= 0], minlength=len(BONDS))
            state = dict(state, w=H / H.sum())
        return state['w'], state

    def __call__(self, m, state):
        w, state = self.target(m, state)
        return rebalance(m, self.classes(m), w), state


def rebalance(m, k, w):
    """Fixed-proportions trades (the user-level arithmetic of ``m2/fixedprop2.rebalance``,
    reduced)."""
    G = len(BONDS)
    b = k >= 0
    H = np.bincount(k[b], m.value[b], minlength=G)
    x = w * (H.sum() + m.cash - m.floor) - H
    dq = np.zeros(len(k))
    for g in range(G):
        rows = b & (k == g)
        if H[g] > 0:
            dq[rows & (m.qty > 0)] = m.qty[rows & (m.qty > 0)] * x[g] / H[g]
        elif x[g] > 0:
            live = np.flatnonzero(rows & (m.price > 0))
            if len(live):
                j = live[np.argmax(m.table['maturity'][live])]
                dq[j] = x[g] / m.price[j]
    return dq


@dataclass
class DecisionData:
    t: int
    classes: tuple
    value: np.ndarray        # bond value by class
    yld: np.ndarray          # value-weighted coupon / price + class spread, by class


class Optimised(FixedProportions):
    """Decision strategy: shares by class from a user problem ``problem(d) -> (prob, w)``
    stated in PuLP syntax and solved by ``solver``; trades as fixed proportions."""

    def __init__(self, problem, solver=None, column='cls'):
        super().__init__(None, column)
        self.problem, self.solver = problem, solver or FakeSolver()

    def target(self, m, state):
        k = self.classes(m)
        b = k >= 0
        H = np.bincount(k[b], m.value[b], minlength=len(BONDS))
        cpn = np.bincount(k[b], (m.qty * m.table['coupon'])[b], minlength=len(BONDS))
        y = np.divide(cpn, H, out=np.zeros(len(BONDS)), where=H > 0)
        y = y + np.array([SPREAD[c] for c in BONDS])
        prob, w = self.problem(DecisionData(m.t, BONDS, H, y))
        prob.solve(self.solver)
        return np.array([w[c].varValue for c in BONDS]), dict(state, status=prob.status)


# ------------------------------------------------------------------ reducers

class aggregated:
    """Default monthly output: cash, asset value, value by the groups of column ``by``,
    receipts, liability payment.  (A class, not a closure: an assembly that keeps reducers in
    References must pickle them to be exported.)"""

    def __init__(self, by='cls'):
        self.by, self.labels, self.k = by, {}, None

    def __call__(self, m):
        if self.k is None:
            names, self.k = np.unique(m.table[self.by], return_inverse=True)
            self.labels['value_by'] = [str(x) for x in names]
        v = m.value
        return dict(cash=m.cash, value=float(v.sum()),
                    value_by=np.bincount(self.k, v, minlength=len(self.labels['value_by'])),
                    receipts=m.receipts, liab=m.liab_payment)


class detail:
    """Instrument-level value, units and trades for the months of one year."""

    def __init__(self, year):
        self.year = year

    def __call__(self, m):
        if m.t // 12 == self.year:
            return dict(detail_value=m.value.copy(), detail_qty=m.qty.copy(),
                        detail_trades=m.trades.copy())


# ------------------------------------------------------------------ PuLP syntax (stub) and solver

class LpExpr:
    def __init__(self, terms=None, const=0.0):
        self.terms, self.const = dict(terms or {}), const

    @staticmethod
    def of(x):
        return x if isinstance(x, LpExpr) else LpExpr({}, float(x))

    def __add__(self, o):
        o = LpExpr.of(o)
        t = dict(self.terms)
        for v, a in o.terms.items():
            t[v] = t.get(v, 0.0) + a
        return LpExpr(t, self.const + o.const)
    __radd__ = __add__

    def __neg__(self):
        return LpExpr({v: -a for v, a in self.terms.items()}, -self.const)

    def __sub__(self, o):
        return self + (-LpExpr.of(o))

    def __rsub__(self, o):
        return LpExpr.of(o) - self

    def __mul__(self, k):
        return LpExpr({v: a * float(k) for v, a in self.terms.items()}, self.const * float(k))
    __rmul__ = __mul__

    def __le__(self, o):
        return LpConstraint(self - o, '<=')

    def __ge__(self, o):
        return LpConstraint(LpExpr.of(o) - self, '<=')

    def __eq__(self, o):
        return LpConstraint(self - o, '==')

    __hash__ = object.__hash__


class LpVariable(LpExpr):
    def __init__(self, name, lowBound=None, upBound=None):
        super().__init__({self: 1.0})
        self.name, self.lowBound, self.upBound, self.varValue = name, lowBound, upBound, None

    @classmethod
    def dicts(cls, name, keys, lowBound=None, upBound=None):
        ub = upBound if isinstance(upBound, dict) else dict.fromkeys(keys, upBound)
        return {k: cls(f'{name}_{k}', lowBound, ub[k]) for k in keys}

    def __repr__(self):
        return self.name


class LpConstraint:
    def __init__(self, expr, sense):
        self.expr, self.sense = expr, sense


LpMaximize, LpMinimize = -1, 1


def lpSum(xs):
    e = LpExpr()
    for x in xs:
        e = e + x
    return e


class LpProblem:
    def __init__(self, name, sense=LpMinimize):
        self.name, self.sense, self.objective, self.constraints = name, sense, None, {}
        self.status = 'Not Solved'

    def __iadd__(self, item):
        item, name = item if isinstance(item, tuple) else (item, f'c{len(self.constraints)}')
        if isinstance(item, LpConstraint):
            self.constraints[name] = item
        else:
            self.objective = LpExpr.of(item)
        return self

    def variables(self):
        vs = dict.fromkeys(self.objective.terms)
        for c in self.constraints.values():
            vs.update(dict.fromkeys(c.expr.terms))
        return list(vs)

    def solve(self, solver):
        self.status = solver.solve(self)
        return self.status


class FakeSolver:
    """Solves only: optimise a linear objective over x with lb <= x <= ub and one budget row
    sum(x) == b (single-variable '<=' rows read as bounds), by filling in objective order."""

    def solve(self, prob):
        vs = prob.variables()
        lo = {v: v.lowBound or 0.0 for v in vs}
        hi = {v: np.inf if v.upBound is None else v.upBound for v in vs}
        budget = None
        for name, c in prob.constraints.items():
            e = c.expr
            if c.sense == '<=' and len(e.terms) == 1:
                (v, a), = e.terms.items()
                if a > 0:
                    hi[v] = min(hi[v], -e.const / a)
                else:
                    lo[v] = max(lo[v], -e.const / a)
            elif c.sense == '==' and set(e.terms.values()) == {1.0} and budget is None:
                budget = -e.const
            else:
                raise NotImplementedError(f'fake solver: constraint {name!r} not supported')
        if budget is None:
            raise NotImplementedError('fake solver: needs one budget row sum(x) == b')
        gain = {v: prob.sense * -prob.objective.terms.get(v, 0.0) for v in vs}
        x = dict(lo)
        left = budget - sum(lo.values())
        for v in sorted(vs, key=lambda v: (-gain[v], v.name)):
            d = min(hi[v] - x[v], left)
            x[v] += d
            left -= d
        if left > 1e-12:
            return 'Infeasible'
        for v in vs:
            v.varValue = x[v]
        return 'Optimal'
