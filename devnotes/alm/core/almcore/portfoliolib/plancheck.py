"""The model's checks on a strategy's plan (ninth check M2): every TradePlan the model takes --
a decision's (rule, optimiser or a strategy written outside the core), a funding sale, a monthly
reinvestment -- is checked before it changes any state, and its bid-offer cost is computed by
the core from the unit tables (a strategy does not supply it).

Errors (``PlanError``, naming the strategy, run, month, unit and amount) -- a plan that would
corrupt the state:
* vectors that are not one-dimensional or whose lengths differ within a group (buys, sales,
  FX conversions), a cost vector of the wrong length;
* a number that is not finite (NaN, inf) in units, sales, FX amounts and rates, cost;
* a purchase of a row the decision's pool does not offer, a row bought twice, negative units;
* a sale of a unit the book does not hold, negative units, a ``sell_dq`` that does not reduce
  the holding (-sign(q) x units), more than the unit's free (unencumbered) units -- the free
  units are the decision's ``held.free``, and where the plan is applied the model's own
  holdings less encumbrance;
* an FX conversion between unknown currencies, a negative amount, a rate that is not positive,
  a cost rate outside [0, 1).

Reported, not raised -- a strategy is allowed to be bad, not to corrupt the state: liquidity
below floor + buffer after the plan (the model's funding rule tops it up; what it cannot is
``floor_gap``), the mandate's limit breaches (``Run.limit_breaches``), turnover."""
import numpy as np


class PlanError(ValueError):
    """A plan the model refuses (it would corrupt the run's state)."""


TOL = 1e-9


def _arr(plan, name):
    return np.asarray(getattr(plan, name))


def check_shapes(plan, C, where):
    """Shapes, alignment and finiteness of every field."""
    for group in (('buy_rows', 'buy_units'), ('sell_cohort', 'sell_row', 'sell_units', 'sell_dq'),
                  ('fx_from', 'fx_to', 'fx_amount', 'fx_rate')):
        arrs = [_arr(plan, n) for n in group]
        for n, a in zip(group, arrs):
            if a.ndim != 1:
                raise PlanError(f'{where}: {n} is not a vector (shape {a.shape})')
        if len({len(a) for a in arrs}) > 1:
            raise PlanError(f'{where}: ' + ', '.join(f'{n} has {len(a)}'
                                                    for n, a in zip(group, arrs)))
    for n in ('buy_units', 'sell_units', 'sell_dq', 'fx_amount', 'fx_rate'):
        a = np.asarray(_arr(plan, n), float)
        bad = ~np.isfinite(a)
        if bad.any():
            i = int(np.nonzero(bad)[0][0])
            raise PlanError(f'{where}: {n}[{i}] = {a[i]!r} is not finite')
    cost = np.asarray(plan.cost, float)
    if cost.shape != (C,) or not np.all(np.isfinite(cost)):
        raise PlanError(f'{where}: cost {cost!r} is not {C} finite numbers')
    r = float(plan.fx_cost_rate)
    if not (np.isfinite(r) and 0.0 <= r < 1.0):
        raise PlanError(f'{where}: fx_cost_rate {r!r} outside [0, 1)')
    ff, ft = _arr(plan, 'fx_from'), _arr(plan, 'fx_to')
    if len(ff):
        if ((ff < 0) | (ff >= C) | (ft < 0) | (ft >= C) | (ff == ft)).any():
            raise PlanError(f'{where}: an FX conversion between unknown currencies '
                            f'({ff.tolist()} -> {ft.tolist()})')
        if (_arr(plan, 'fx_amount') < 0).any() or (_arr(plan, 'fx_rate') <= 0).any():
            raise PlanError(f'{where}: an FX conversion with a negative amount or a rate <= 0')
    bu = np.asarray(plan.buy_units, float)
    if (bu < 0).any():
        i = int(np.nonzero(bu < 0)[0][0])
        raise PlanError(f'{where}: buy_units[{i}] = {bu[i]} < 0 (row {int(plan.buy_rows[i])})')
    su = np.asarray(plan.sell_units, float)
    if (su < 0).any():
        i = int(np.nonzero(su < 0)[0][0])
        raise PlanError(f'{where}: sell_units[{i}] = {su[i]} < 0')


def check_decision_plan(inp, plan, where):
    """A decision's plan against its inputs (the pool and the held units).  Returns the core's
    bid-offer cost [C] (local): a purchase pays its cash part's bid-offer as a fee (its
    derivative part is struck off-mid, the bid-offer posted through the margin on its day-one
    value), a sale its whole bid-offer -- as the rule and the optimiser charge it."""
    C = len(inp.fx)
    check_shapes(plan, C, where)
    c, h = inp.cand, inp.held
    fx = np.asarray(inp.fx, float)
    rows = np.asarray(plan.buy_rows)
    cost = np.zeros(C)
    if len(rows):
        if rows.dtype.kind not in 'iu':
            raise PlanError(f'{where}: buy_rows are not integers ({rows.dtype})')
        if len(np.unique(rows)) != len(rows):
            raise PlanError(f'{where}: a row bought twice ({rows.tolist()})')
        order = np.argsort(c.row, kind='stable')
        pos = np.searchsorted(c.row, rows, sorter=order)
        pos = np.minimum(pos, c.n - 1)
        idx = order[pos] if c.n else pos
        miss = (c.n == 0) | (np.asarray(c.row)[idx] != rows) if c.n else np.ones(len(rows), bool)
        if np.any(miss):
            i = int(np.nonzero(miss)[0][0])
            raise PlanError(f'{where}: row {int(rows[i])} ({plan.buy_units[i]} units) is not '
                            'in the pool')
        bu = np.asarray(plan.buy_units, float)
        np.add.at(cost, c.ccy[idx], bu * c.cost_cash[idx] / fx[c.ccy[idx]])
    su = np.asarray(plan.sell_units, float)
    if len(su):
        if h is None or not h.n:
            raise PlanError(f'{where}: sales without held units')
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        sold = np.zeros(h.n)
        idx = np.empty(len(su), np.int64)
        for k, (a, b, u, d) in enumerate(zip(plan.sell_cohort, plan.sell_row, su, plan.sell_dq)):
            i = key.get((int(a), int(b)))
            if i is None:
                raise PlanError(f'{where}: sale of (cohort {int(a)}, row {int(b)}), {u} units: '
                                'not held')
            want = -np.sign(h.q[i]) * u
            if abs(float(d) - want) > TOL * max(1.0, abs(u)):
                raise PlanError(f'{where}: sale of (cohort {int(a)}, row {int(b)}): sell_dq {d} '
                                f'does not reduce the holding {h.q[i]} by {u} units')
            sold[i] += u
            idx[k] = i
        over = sold - np.asarray(h.free, float)
        bad = over > TOL * np.maximum(1.0, np.abs(h.free))
        if bad.any():
            i = int(np.nonzero(bad)[0][0])
            raise PlanError(f'{where}: sale of (cohort {int(h.cohort[i])}, row {int(h.row[i])}) '
                            f'{sold[i]} units > its free (unencumbered) units {h.free[i]}')
        np.add.at(cost, h.ccy[idx], su * h.cost[idx] / fx[h.ccy[idx]])
    return cost


def check_applied(plan, held, enc, new, C, where):
    """A plan where the model applies it (any month): against the model's own holdings
    {cohort: units} less encumbrance {cohort: units}, and the new cohorts {id: units}."""
    check_shapes(plan, C, where)
    dq = {}
    for a, b, d in zip(plan.sell_cohort, plan.sell_row, plan.sell_dq):
        a, b = int(a), int(b)
        if a not in held:
            raise PlanError(f'{where}: sale from cohort {a}, which the run does not hold')
        if not 0 <= b < len(held[a]):
            raise PlanError(f'{where}: sale of row {b} of cohort {a} ({len(held[a])} rows)')
        dq.setdefault(a, np.zeros(len(held[a])))[b] += float(d)
    for a, d in dq.items():
        q = np.asarray(held[a], float)
        e = np.asarray(enc.get(a, np.zeros(len(q))), float)
        after = q + d
        flip = (np.sign(after) * np.sign(q) < 0) | ((q == 0) & (d != 0))
        short = np.abs(after) < np.abs(e) - TOL * np.maximum(1.0, np.abs(e))
        grow = np.abs(after) > np.abs(q) + TOL * np.maximum(1.0, np.abs(q))
        for name, m in (('sells more than held', flip), ('sells encumbered units', short),
                        ('increases a holding', grow)):
            if m.any():
                i = int(np.nonzero(m)[0][0])
                raise PlanError(f'{where}: cohort {a}, row {i}: the plan {name} (held {q[i]}, '
                                f'encumbered {e[i]}, change {d[i]})')
    for d, u in new.items():
        u = np.asarray(u, float)
        if not np.all(np.isfinite(u)) or (u < 0).any():
            raise PlanError(f'{where}: new cohort {d} with units that are negative or not '
                            'finite')


def take_plan(inp, plan, where):
    """The decision's plan as the model takes it: checked (``check_decision_plan``) and carrying
    the core's cost; a strategy's own cost, where it differs, is kept in
    ``diagnostics['cost_supplied']``."""
    from dataclasses import replace
    from .tradeplan import TradePlan
    if not isinstance(plan, TradePlan):
        raise PlanError(f'{where}: decide returned {type(plan).__name__}, not a TradePlan')
    cost = check_decision_plan(inp, plan, where)
    supplied = np.asarray(plan.cost, float)
    if np.allclose(supplied, cost, rtol=1e-9, atol=1e-12):
        return plan
    return replace(plan, cost=cost, diagnostics=dict(plan.diagnostics, cost_supplied=supplied))
