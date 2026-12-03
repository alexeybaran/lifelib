"""What a projection starts from: the opening position and the run specification.

A projection (``Run`` in the model) is a parameterised calculation whose **inputs** are one
``RunSpec``: the opening node, the opening position, the strategy, the horizon and the
valuation / merging policies.  Nothing in it is a fixed Reference of the model, so the outer
projection, a projection from a forward view at a node, a funding trial and a stressed rerun
are the same Space with different specs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True, eq=False)
class Position:
    """An opening portfolio: units by book, cash by currency, collateral by netting set.

    ``books``: ((cohort id, book), ...) -- prepared books (names unresolved); ``units``:
    matching unit arrays; ``encumbered``: units not free (posted / pledged; default none);
    ``cash``: ((currency name, amount), ...); ``collateral``: ((netting-set name, amount in
    the CSA currency), ...) -- collateral held (> 0) or posted (< 0).  Names are resolved when
    the run attaches the position to its scenario set (a missing name raises)."""
    books: tuple
    units: tuple
    cash: tuple = ()
    collateral: tuple = ()
    encumbered: tuple = ()

    def scaled(self, f):
        """The same position with every unit, cash and collateral amount times ``f``."""
        return Position(self.books, tuple(np.asarray(u) * f for u in self.units),
                        tuple((c, a * f) for c, a in self.cash),
                        tuple((n, a * f) for n, a in self.collateral),
                        tuple(np.asarray(e) * f for e in self.encumbered))


@dataclass(frozen=True)
class Scaled:
    """Opening = the model's opening book with its weights, scaled so that its value at the
    opening node is ``ratio`` x the liability value there (the outer projection's default);
    ``amount`` > 0 fixes the value instead (a funding trial: b)."""
    ratio: float = 1.05
    amount: float = 0.0
    cash: float = 0.0


@dataclass(frozen=True)
class FromRun:
    """Opening = the closing state of another run (``r``) on the path ``s`` after month
    ``t``: its cohorts (books and units), cash and collateral.  The forward view from a node
    starts from the outer projection this way."""
    s: int
    r: int
    t: int


@dataclass(frozen=True)
class MergePolicy:
    """Cohort merging (compaction): fold the live rows of old cohorts into one book.
    ``at_decisions``: at every decision date; ``threshold``: whenever more than this many
    cohorts are live (0: off unless at_decisions).  Ids stay stable (``pk_origin``)."""
    at_decisions: bool = False
    threshold: int = 0

    @property
    def on(self):
        return self.at_decisions or self.threshold > 0


@dataclass(frozen=True)
class StrategySpec:
    """Which strategy implementation and its settings (``kind``: 'rule' | 'mandate' |
    'none'); ``params``: ((name, value), ...) overriding the model's Strategy defaults."""
    kind: str = 'rule'
    params: tuple = ()

    def get(self, name, default=None):
        return dict(self.params).get(name, default)


@dataclass(frozen=True)
class RunSpec:
    """The inputs of one projection.  ``v0``: opening node (the run's first month is v0; its
    opening state is the state at node v0, i.e. after month v0 - 1); ``horizon``: months run
    end at ``horizon - 1``; ``decision_every``: months between decisions (12: annual; 1:
    monthly creation of cohorts); ``valuation``: 'all' (every cohort valued every month) or
    'selective' (derivative legs monthly for margin; cash instruments in months with sales,
    at decisions and at ``report_months``); ``haircuts``: haircuts on receipts and on sale
    proceeds applied in this run (a regulatory projection's default and downgrade costs; the
    outer projection has none)."""
    v0: int = 0
    opening: object = Scaled()
    strategy: StrategySpec = StrategySpec()
    horizon: int = 120
    decision_every: int = 12
    valuation: str = 'all'
    report_months: tuple = ()
    merge: MergePolicy = MergePolicy(threshold=12)     # (default: fold above 12 live cohorts)
    haircuts: object = None              # portfoliolib.Haircuts (None: none) -- framework data
    label: str = ''

    def decisions_before(self, t):
        """Number of decision months u < t (closed form)."""
        u = min(t, self.horizon - 1) - 1
        return max(0, (u - self.v0 + 1) // self.decision_every)

    def last_decision(self, t):
        """The latest decision month at or before t (-1: none)."""
        u = min(t, self.horizon - 2)
        n = (u - self.v0 + 1) // self.decision_every
        return self.v0 - 1 + n * self.decision_every if n >= 1 else -1

    def next_decision(self, t):
        """The first decision month after t (-1: none before the run's last month)."""
        n = max(0, (t - self.v0 + 1) // self.decision_every)
        u = self.v0 - 1 + (n + 1) * self.decision_every
        return u if u < self.horizon - 1 else -1

    def is_decision(self, t):
        return self.v0 <= t < self.horizon - 1 and (t + 1 - self.v0) % self.decision_every == 0 \
            and t + 1 - self.v0 > 0
