"""TradePlan: the immutable result of a decision (optimiser, rule or funding rule).

Units and signs (ARCHITECTURE 2.1):
* units are units of a *tradable unit* (an instrument or a fixed-ratio package of legs);
* ``buy_units`` > 0 for rows of the candidate pool (only these become the new cohort);
* ``sell_units`` >= 0 units sold or closed, always in the direction that reduces |holding|;
  ``sell_dq`` = -sign(holding) x sell_units is the signed change of the holding;
* prices are values per unit at ``as_of`` in reporting currency; ``*_cash`` is the cash moved
  per unit in the unit's settlement currency (cash-instrument legs only; derivative legs are
  collateralised and move no trade cash);
* ``cost`` [C] and ``cash_delta`` [C] are in local currency; cash received is positive;
  ``cash_delta`` includes trade cash, costs and FX conversions;
* FX conversion f converts ``fx_amount[f]`` (> 0) of ``fx_from`` into
  ``fx_amount x fx_rate x (1 - fx_cost_rate)`` of ``fx_to``.
"""
from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True, eq=False)
class TradePlan:
    as_of: int
    status: str                         # optimal | relaxed | rule | fund | none | failed
    method: str                         # lp | milp | round | rule | qp | fund
    ncur: int
    buy_rows: np.ndarray                # int, ascending, into candidates(d)
    buy_units: np.ndarray
    buy_price: np.ndarray
    buy_cash: np.ndarray
    buy_ccy: np.ndarray
    sell_cohort: np.ndarray
    sell_row: np.ndarray
    sell_units: np.ndarray
    sell_dq: np.ndarray
    sell_price: np.ndarray
    sell_cash: np.ndarray
    sell_ccy: np.ndarray
    fx_from: np.ndarray
    fx_to: np.ndarray
    fx_amount: np.ndarray
    fx_rate: np.ndarray
    fx_cost_rate: float
    cost: np.ndarray                    # [C] local
    cash_delta: np.ndarray              # [C] local
    objective: float = float('nan')
    objective_parts: dict = field(default_factory=dict)
    diagnostics: dict = field(default_factory=dict)
    inputs_digest: str = ''

    def dq_by_cohort(self):
        """{cohort: (rows, signed dq)} for the sales/closes."""
        out = {}
        for c in np.unique(self.sell_cohort):
            m = self.sell_cohort == c
            out[int(c)] = (self.sell_row[m], self.sell_dq[m])
        return out

    def traded_value(self):
        return float(np.abs(self.buy_units * self.buy_price).sum()
                     + np.abs(self.sell_units * self.sell_price).sum())


def plan_dq(plan, books):
    """Signed unit changes by held cohort {cohort: dq[npkg]} of a plan's sales / closes."""
    out = {}
    for c, r, d in zip(plan.sell_cohort, plan.sell_row, plan.sell_dq):
        c = int(c)
        if c not in out:
            out[c] = np.zeros(books[c].npkg)
        out[c][int(r)] += d
    return out


def empty_plan(as_of, ncur, status='none', method='none'):
    z = np.zeros(0)
    zi = np.zeros(0, np.int64)
    return TradePlan(as_of=as_of, status=status, method=method, ncur=ncur, buy_rows=zi,
                     buy_units=z, buy_price=z, buy_cash=z, buy_ccy=zi, sell_cohort=zi,
                     sell_row=zi, sell_units=z, sell_dq=z, sell_price=z, sell_cash=z,
                     sell_ccy=zi, fx_from=zi, fx_to=zi, fx_amount=z, fx_rate=z,
                     fx_cost_rate=0.0, cost=np.zeros(ncur), cash_delta=np.zeros(ncur))
