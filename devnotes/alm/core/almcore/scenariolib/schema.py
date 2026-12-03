"""The standard market scenario representation: plain arrays plus labels, no behaviour.

A ``ScenarioSet`` is a rectangular array of curves, FX spots and cash rates indexed by
(scenario, time node, curve role, tenor node), with labels that say what each axis means.
It holds no pricing logic: ``marketlib`` turns one (scenario, time node) of it into a
``MarketContext``.  Everything here is NumPy and the standard library.

Conventions (DESIGN.md section 3):

* ``zero[s, i, c, g]`` is the **continuously compounded zero rate** of curve role ``c``,
  observed at time node ``months[i]`` of scenario ``s``, for the tenor ``grid[g]`` in years
  (Act/365F when the tenor comes from dates; ``m / 12`` when it comes from whole months).
  For a ``spread`` role it is a zero *spread* in the role's own compounding (``spread_comp``,
  ``spread_freq``), added to the base curve's zero rate quoted in that compounding
  (QuantLib ``ZeroSpreadedTermStructure``).
* ``grid[0] == 0``; the rate stored there is the short end (the limit of the zero rate as
  the tenor goes to 0).  Interpolation in tenor is linear in the zero rate (QuantLib
  ``ZeroCurve`` with ``Linear``) unless ``interp == 'loglinear_df'``; extrapolation beyond
  the last node is flat in the instantaneous forward (QuantLib's ``enableExtrapolation``).
* ``fx[s, i, k]`` is the value, in the reporting currency, of one unit of currency ``k``
  (the reporting currency's column is 1).
* ``cash[s, i, k]`` is the continuously compounded rate earned by cash in currency ``k``
  from month ``months[i]`` to the next month.
* Time nodes are whole months from ``base_date`` (month 0).  A path may have any increasing
  set of nodes; derived sets (conditional views, prescribed paths) generate their nodes.

Storage is scenario-major (``zero[s]`` is one contiguous block), so one path can be read
from a memory-mapped file or generated on demand without touching the others
(``ScenarioSet.path``).
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

KINDS = ('disc', 'proj', 'spread')
INTERP = ('linear_zero', 'loglinear_df')
EXTRAP = ('flat_forward',)

# Compounding codes, shared with marketlib (QuantLib / pureql values).
SIMPLE, COMPOUNDED, CONTINUOUS = 0, 1, 2


@dataclass(frozen=True)
class CurveRole:
    """What one curve of a set is.

    ``name`` follows ``<CCY>.<what>``: ``USD.OIS`` (discount, own collateral),
    ``EUR.USDcsa`` (EUR flows collateralised in USD: carries the cross-currency basis),
    ``USD.SOFR3M`` (projection), ``A.CORP.USD`` (credit spread bucket over ``base``).
    """
    name: str
    kind: str                         # 'disc' | 'proj' | 'spread'
    ccy: str
    csa: Optional[str] = None         # disc: collateral currency (None = own currency)
    index: Optional[str] = None       # proj: index name, e.g. 'SOFR3M'
    index_tenor_months: int = 0       # proj: accrual period of the index
    bucket: Optional[str] = None      # spread: rating/sector bucket, e.g. 'A.CORP'
    base: Optional[str] = None        # spread: name of the disc role it is a spread over
    spread_comp: int = CONTINUOUS     # spread: compounding of the quoted spread
    spread_freq: int = -1             # spread: frequency (pureql code; -1 NoFrequency)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f'curve role kind must be one of {KINDS}, got {self.kind!r}')
        if self.kind == 'spread' and not self.base:
            raise ValueError(f'spread role {self.name} needs a base disc role')


@dataclass
class ScenarioPath:
    """One scenario: arrays [time, ...] (views into the set where possible, never copies)."""
    months: np.ndarray                # int32[T]
    zero: np.ndarray                  # float64[T, C, G]
    fx: np.ndarray                    # float64[T, K]
    cash: np.ndarray                  # float64[T, K]
    credit: dict = field(default_factory=dict)   # name -> float64[T, B]


@dataclass(frozen=True)
class FixingHistory:
    """Published fixings of one index before month 0 (inside the path, fixings are read
    from the path's own past curves).  ``months`` < 0, increasing; ``rates`` in the index's
    simple-compounding convention."""
    index: str
    months: np.ndarray
    rates: np.ndarray


@dataclass
class ScenarioSet:
    """Labels plus a source of paths.

    ``source(s) -> ScenarioPath`` is the only way to reach data: a dense array, a memory-mapped
    file or a generator (G2++ adapter, derived views).  ``n_scen`` paths, ids 0..n_scen-1.
    """
    base_date: int                    # QuantLib serial of month 0 (for date-based oracles)
    months: np.ndarray                # int32[T]: month index of each time node
    grid: np.ndarray                  # float64[G]: tenor nodes in years, grid[0] == 0
    roles: tuple                      # CurveRole per curve axis
    currencies: tuple                 # currency per fx/cash axis
    reporting_ccy: str
    n_scen: int
    source: Callable[[int], ScenarioPath]
    interp: str = 'linear_zero'
    extrap: str = 'flat_forward'
    fixings: tuple = ()               # FixingHistory per index (pre-t0)
    credit_labels: dict = field(default_factory=dict)   # name -> tuple of bucket labels
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        self.months = np.ascontiguousarray(self.months, dtype=np.int32)
        self.grid = np.ascontiguousarray(self.grid, dtype=np.float64)
        if self.grid[0] != 0.0 or np.any(np.diff(self.grid) <= 0):
            raise ValueError('grid must start at 0 and increase strictly')
        if np.any(np.diff(self.months) <= 0):
            raise ValueError('months must increase strictly')
        if self.interp not in INTERP or self.extrap not in EXTRAP:
            raise ValueError('unknown interpolation or extrapolation')
        names = [r.name for r in self.roles]
        if len(set(names)) != len(names):
            raise ValueError('curve role names must be unique')
        for r in self.roles:
            if r.kind == 'spread' and r.base not in names:
                raise ValueError(f'spread role {r.name}: base {r.base} is not a role')
        if self.reporting_ccy not in self.currencies:
            raise ValueError('reporting currency must be one of the currencies')

    # -- labels ----------------------------------------------------------------------------
    def role_index(self, name: str) -> int:
        for i, r in enumerate(self.roles):
            if r.name == name:
                return i
        raise KeyError(name)

    def ccy_index(self, ccy: str) -> int:
        return self.currencies.index(ccy)

    def disc_index(self, ccy: str, csa: Optional[str] = None) -> int:
        """Curve discounting ``ccy`` flows collateralised in ``csa`` (default: own)."""
        csa = csa or ccy
        for i, r in enumerate(self.roles):
            if r.kind == 'disc' and r.ccy == ccy and (r.csa or r.ccy) == csa:
                return i
        raise KeyError(f'no disc curve for {ccy} collateralised in {csa}')

    def time_index(self, month: int) -> int:
        i = int(np.searchsorted(self.months, month))
        if i >= len(self.months) or self.months[i] != month:
            raise KeyError(f'month {month} is not a time node')
        return i

    @property
    def shape(self):
        return (self.n_scen, len(self.months), len(self.roles), len(self.grid))

    def nbytes(self, itemsize=8):
        S, T, C, G = self.shape
        K = len(self.currencies)
        return S * T * (C * G + 2 * K) * itemsize

    # -- data --------------------------------------------------------------------------------
    def path(self, s: int) -> ScenarioPath:
        if not 0 <= s < self.n_scen:
            raise IndexError(f'scenario {s} outside 0..{self.n_scen - 1}')
        return self.source(s)

    def labels(self) -> dict:
        """Everything except data, JSON-serialisable."""
        return dict(base_date=int(self.base_date), months=self.months.tolist(),
                    grid=self.grid.tolist(), roles=[dataclasses.asdict(r) for r in self.roles],
                    currencies=list(self.currencies), reporting_ccy=self.reporting_ccy,
                    n_scen=int(self.n_scen), interp=self.interp, extrap=self.extrap,
                    fixings=[dict(index=f.index, months=np.asarray(f.months).tolist(),
                                  rates=np.asarray(f.rates).tolist()) for f in self.fixings],
                    credit_labels={k: list(v) for k, v in self.credit_labels.items()},
                    meta=self.meta)


# ------------------------------------------------------------------------------------------
# Dense sources and the file format

class DenseSource:
    """Paths from full arrays (in memory or memory-mapped): ``path(s)`` returns views."""

    def __init__(self, zero, fx, cash, months, credit=None):
        self.zero, self.fx, self.cash = zero, fx, cash
        self.months = months
        self.credit = credit or {}

    def __call__(self, s):
        return ScenarioPath(self.months, self.zero[s], self.fx[s], self.cash[s],
                            {k: v[s] for k, v in self.credit.items()})


def from_arrays(*, base_date, months, grid, roles, currencies, reporting_ccy, zero, fx=None,
                cash=None, credit=None, **kw) -> ScenarioSet:
    zero = np.asarray(zero, dtype=np.float64)
    S, T = zero.shape[:2]
    K = len(currencies)
    fx = np.ones((S, T, K)) if fx is None else np.asarray(fx, dtype=np.float64)
    cash = np.zeros((S, T, K)) if cash is None else np.asarray(cash, dtype=np.float64)
    months = np.asarray(months, dtype=np.int32)
    return ScenarioSet(base_date=base_date, months=months, grid=grid, roles=tuple(roles),
                       currencies=tuple(currencies), reporting_ccy=reporting_ccy, n_scen=S,
                       source=DenseSource(zero, fx, cash, months, credit), **kw)


def materialise(sset: ScenarioSet, scenarios=None, out=None):
    """Dense arrays of (a subset of) a set; ``out`` may be preallocated (e.g. a memmap)."""
    scenarios = range(sset.n_scen) if scenarios is None else scenarios
    S, T, C, G = len(scenarios), len(sset.months), len(sset.roles), len(sset.grid)
    K = len(sset.currencies)
    zero = np.empty((S, T, C, G)) if out is None else out['zero']
    fx = np.empty((S, T, K)) if out is None else out['fx']
    cash = np.empty((S, T, K)) if out is None else out['cash']
    for j, s in enumerate(scenarios):
        p = sset.path(s)
        zero[j] = p.zero
        fx[j] = p.fx
        cash[j] = p.cash
    return zero, fx, cash


def write(sset: ScenarioSet, folder, dtype=np.float64, scenarios=None):
    """Directory format: ``labels.json`` plus one ``.npy`` per array, scenario-major, so that
    ``read(..., mmap=True)`` maps them and a path is one contiguous slice of each file."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    scenarios = list(range(sset.n_scen)) if scenarios is None else list(scenarios)
    S, T, C, G = len(scenarios), len(sset.months), len(sset.roles), len(sset.grid)
    K = len(sset.currencies)
    out = {name: np.lib.format.open_memmap(folder / f'{name}.npy', mode='w+', dtype=dtype,
                                           shape=shape)
           for name, shape in (('zero', (S, T, C, G)), ('fx', (S, T, K)), ('cash', (S, T, K)))}
    for j, s in enumerate(scenarios):
        p = sset.path(s)
        out['zero'][j] = p.zero
        out['fx'][j] = p.fx
        out['cash'][j] = p.cash
    for a in out.values():
        a.flush()
    labels = sset.labels()
    labels['n_scen'] = S
    labels['meta'] = {**labels['meta'], 'scenarios': scenarios}
    (folder / 'labels.json').write_text(json.dumps(labels, indent=1, default=str))
    return folder


def read(folder, mmap=True) -> ScenarioSet:
    folder = Path(folder)
    lab = json.loads((folder / 'labels.json').read_text())
    mode = 'r' if mmap else None
    zero, fx, cash = (np.load(folder / f'{n}.npy', mmap_mode=mode) for n in ('zero', 'fx', 'cash'))
    months = np.asarray(lab['months'], dtype=np.int32)
    return ScenarioSet(
        base_date=lab['base_date'], months=months, grid=np.asarray(lab['grid']),
        roles=tuple(CurveRole(**r) for r in lab['roles']), currencies=tuple(lab['currencies']),
        reporting_ccy=lab['reporting_ccy'], n_scen=lab['n_scen'],
        source=DenseSource(zero, fx, cash, months), interp=lab['interp'], extrap=lab['extrap'],
        fixings=tuple(FixingHistory(f['index'], np.asarray(f['months']), np.asarray(f['rates']))
                      for f in lab['fixings']),
        credit_labels={k: tuple(v) for k, v in lab['credit_labels'].items()}, meta=lab['meta'])


# ------------------------------------------------------------------------------------------
# Standard grids

def standard_grid():
    """30 tenor nodes in years: 0, 1/2/3/6/9 months, 1..10y, then to 100y.  Contains the five
    key-rate tenors 2, 5, 10, 20, 30 (owner's decision, D-M0)."""
    g = [0.0, 1 / 12, 2 / 12, 3 / 12, 6 / 12, 9 / 12] + [float(y) for y in range(1, 11)] + \
        [12.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    g.insert(16, 11.0)   # 30 nodes
    return np.array(g)


def short_dense_grid():
    """107 tenor nodes in years for stored or imported sets (owner's decision, 2026-12-02):
    monthly to 2y, quarterly to 10y, semi-annual to 20y, annual to 50y.  Contains the five
    key-rate tenors.  Model-generated sets use the monthly grid instead (``monthly_grid``),
    generated per path on demand."""
    g = list(np.arange(0, 25) / 12.0) + list(2.0 + np.arange(1, 33) / 4.0) \
        + list(10.0 + np.arange(1, 21) / 2.0) + [float(y) for y in range(21, 51)]
    return np.array(g)


def monthly_grid(n_months):
    """Every whole month 0..n_months: interpolation never acts on whole-month tenors."""
    return np.arange(n_months + 1, dtype=np.float64) / 12.0


# ------------------------------------------------------------------------------------------
# Dates of time nodes (X-INT): month m of a set is a calendar date, so that date-based
# instruments (Act/365F from the node date) and month-based liabilities (m / 12) read the
# same node.  Node m is the last day of the calendar month m months after base_date's month
# when base_date is a month end (the default, 2024-12-31), otherwise the same day of month.

_EXCEL0 = 693594        # date(1899, 12, 30).toordinal(): serial 0 (QuantLib / Excel serials)


def serial_to_date(serial):
    import datetime
    return datetime.date.fromordinal(int(serial) + _EXCEL0)


def date_to_serial(d):
    return d.toordinal() - _EXCEL0


def node_date(base_date: int, m: int) -> int:
    """Serial of time node ``m`` (whole months from ``base_date``)."""
    import calendar
    import datetime
    b = serial_to_date(base_date)
    y, mo = divmod(b.month - 1 + int(m), 12)
    y += b.year
    mo += 1
    last_b = calendar.monthrange(b.year, b.month)[1]
    last = calendar.monthrange(y, mo)[1]
    day = last if b.day == last_b else min(b.day, last)
    return date_to_serial(datetime.date(y, mo, day))


def node_dates(base_date: int, months) -> np.ndarray:
    return np.array([node_date(base_date, m) for m in np.asarray(months)], dtype=np.int32)


def month_of_date(base_date: int, serial: int) -> int:
    """The model month u that contains ``serial``: node_date(u) < serial <= node_date(u + 1).
    Month u is the period between node u and node u + 1 (cash paid in it is a receipt of
    month u; the close of month u is node u + 1)."""
    d = serial_to_date(serial)
    b = serial_to_date(base_date)
    u = (d.year - b.year) * 12 + (d.month - b.month) - 1
    while node_date(base_date, u + 1) < serial:
        u += 1
    while node_date(base_date, u) >= serial:
        u -= 1
    return u
