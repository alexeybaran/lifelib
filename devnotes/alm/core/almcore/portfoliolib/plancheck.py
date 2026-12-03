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
  holdings less encumbrance (each beyond 1e-9 of the units, at least 1e-9: a whole holding
  sold with a solver's rounding passes);
* an FX conversion between unknown currencies, a negative amount, a rate that is not positive,
  a cost rate outside [0, 1).

Reported, not raised -- a strategy is allowed to be bad, not to corrupt the state: liquidity
below floor + buffer after the plan (the model's funding rule tops it up; what it cannot is
``floor_gap``), the mandate's limit breaches (``Run.limit_breaches``), turnover."""
import numpy as np


class PlanError(ValueError):
    """A plan the model refuses (it would corrupt the run's state)."""


TOL = 1e-9            # units: a sale beyond the holding / free units by more than TOL x max(1, units)
FX_RTOL = 1e-12       # FX rate and cost rate against the market's / the model's
COST_RTOL = 1e-9      # a funding or reinvestment plan's cost against the core's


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
        # (cohort, row) -> held index, vectorised (W1: 4,234 sales of 5,207 units a decision)
        hk = (np.asarray(h.cohort, np.int64) << 32) + np.asarray(h.row, np.int64)
        sk = (np.asarray(plan.sell_cohort, np.int64) << 32) + np.asarray(plan.sell_row, np.int64)
        order = np.argsort(hk, kind='stable')
        idx = order[np.minimum(np.searchsorted(hk, sk, sorter=order), h.n - 1)]
        miss = hk[idx] != sk
        if miss.any():
            k = int(np.nonzero(miss)[0][0])
            raise PlanError(f'{where}: sale of (cohort {int(plan.sell_cohort[k])}, row '
                            f'{int(plan.sell_row[k])}), {su[k]} units: not held')
        want = -np.sign(np.asarray(h.q, float)[idx]) * su
        d = np.asarray(plan.sell_dq, float)
        bad = np.abs(d - want) > TOL * np.maximum(1.0, np.abs(su))
        if bad.any():
            k = int(np.nonzero(bad)[0][0])
            raise PlanError(f'{where}: sale of (cohort {int(plan.sell_cohort[k])}, row '
                            f'{int(plan.sell_row[k])}): sell_dq {d[k]} does not reduce the '
                            f'holding {h.q[idx[k]]} by {su[k]} units')
        sold = np.bincount(idx, su, minlength=h.n)
        over = sold - np.asarray(h.free, float)
        bad = over > TOL * np.maximum(1.0, np.abs(h.free))
        if bad.any():
            i = int(np.nonzero(bad)[0][0])
            raise PlanError(f'{where}: sale of (cohort {int(h.cohort[i])}, row {int(h.row[i])}) '
                            f'{sold[i]} units > its free (unencumbered) units {h.free[i]}')
        np.add.at(cost, h.ccy[idx], su * h.cost[idx] / fx[h.ccy[idx]])
    return cost


def check_fx(plan, fx, fx_cost, where):
    """Tenth check MAJOR-1(a): an FX conversion is at the market's rate ``fx[from] / fx[to]``
    (``fx`` reporting value of a unit of each currency) and the model's cost rate ``fx_cost``
    -- a strategy does not set the price of a conversion.  Within ``FX_RTOL`` relative (the
    core's own plans compute the same ratio)."""
    ff = np.asarray(plan.fx_from, np.int64)
    if not len(ff):
        return
    ft = np.asarray(plan.fx_to, np.int64)
    fx = np.asarray(fx, float)
    want = fx[ff] / fx[ft]
    got = np.asarray(plan.fx_rate, float)
    bad = np.abs(got - want) > FX_RTOL * np.abs(want)
    if bad.any():
        i = int(np.nonzero(bad)[0][0])
        raise PlanError(f'{where}: FX conversion {i} ({int(ff[i])} -> {int(ft[i])}, '
                        f'{plan.fx_amount[i]}) at rate {got[i]!r}, not the market\'s {want[i]!r}')
    if abs(float(plan.fx_cost_rate) - float(fx_cost)) > FX_RTOL * max(abs(float(fx_cost)), 1e-300):
        raise PlanError(f'{where}: FX cost rate {plan.fx_cost_rate!r}, not the model\'s '
                        f'{float(fx_cost)!r}')


def check_cost(plan, want, C, where):
    """Tenth check MAJOR-1(b, c): the cost of a funding or reinvestment plan (local, by
    currency) is the core's ``want`` -- within ``COST_RTOL`` of it (the core's own plans sum the
    same terms in another order)."""
    got = np.asarray(plan.cost, float)
    want = np.asarray(want, float)
    if got.shape != (C,):
        raise PlanError(f'{where}: cost {got!r} is not {C} numbers')
    tol = COST_RTOL * max(float(np.abs(want).max(initial=0.0)), 1e-9)
    bad = np.abs(got - want) > tol
    if bad.any():
        i = int(np.nonzero(bad)[0][0])
        raise PlanError(f'{where}: cost {got[i]!r} in currency {i}, not the core\'s '
                        f'{want[i]!r} (the bid-offer of the units traded)')


def check_buy_rows(plan, n, where):
    """Tenth check m-5: the purchases of a plan bought from a pool of ``n`` rows (a monthly
    reinvestment): integer rows of the pool, each once, units finite and >= 0."""
    rows = np.asarray(plan.buy_rows)
    if not len(rows):
        return
    if rows.dtype.kind not in 'iu':
        raise PlanError(f'{where}: buy_rows are not integers ({rows.dtype})')
    bad = (rows < 0) | (rows >= n)
    if bad.any():
        i = int(np.nonzero(bad)[0][0])
        raise PlanError(f'{where}: row {int(rows[i])} ({plan.buy_units[i]} units) is not in the '
                        f'pool of {n} rows')
    if len(np.unique(rows)) != len(rows):
        raise PlanError(f'{where}: a row bought twice ({rows.tolist()})')


def check_sell_direction(plan, held, where):
    """Each sale's ``sell_dq`` (the holding change and the proceeds) is ``-sign(q) x sell_units``
    (the units the core prices the sale's bid-offer on) against the holdings ``{cohort: units}``
    it is taken from, within ``TOL`` -- for every plan, as ``check_decision_plan`` does for a
    decision's (final review M-1: a ``fund`` override with ``sell_units`` x 0 and ``sell_dq`` kept
    sold with no bid-offer).  Cohorts not held and rows out of range are left to the caller."""
    sc = np.asarray(plan.sell_cohort, np.int64)
    sr = np.asarray(plan.sell_row, np.int64)
    su = np.asarray(plan.sell_units, float)
    sd = np.asarray(plan.sell_dq, float)
    for a in np.unique(sc).tolist():
        q = held.get(a)
        if q is None:
            continue
        q = np.asarray(q, float)
        k = np.nonzero((sc == a) & (sr >= 0) & (sr < len(q)))[0]
        want = -np.sign(q[sr[k]]) * su[k]
        off = np.abs(sd[k] - want) > TOL * np.maximum(1.0, np.abs(su[k]))
        if off.any():
            i = int(k[np.nonzero(off)[0][0]])
            raise PlanError(f'{where}: sale of (cohort {a}, row {int(sr[i])}): sell_dq {sd[i]} is '
                            f'not -sign(held {q[sr[i]]}) x sell_units {su[i]}')


def check_applied(plan, held, enc, new, C, where, fx=None, fx_cost=None):
    """A plan where the model applies it (any month): against the model's own holdings
    {cohort: units} less encumbrance {cohort: units}, and the new cohorts {id: units}; its FX
    conversions at the market's rate and the model's cost (``fx``, ``fx_cost``: tenth check)."""
    check_shapes(plan, C, where)
    if fx is not None:
        check_fx(plan, fx, 0.0 if fx_cost is None else fx_cost, where)
    check_sell_direction(plan, held, where)
    dq = {}
    sc = np.asarray(plan.sell_cohort, np.int64)
    sr = np.asarray(plan.sell_row, np.int64)
    sd = np.asarray(plan.sell_dq, float)
    for a in np.unique(sc).tolist():                     # by cohort, vectorised within one
        if a not in held:
            raise PlanError(f'{where}: sale from cohort {a}, which the run does not hold')
        m = sc == a
        rows, n = sr[m], len(held[a])
        bad = (rows < 0) | (rows >= n)
        if bad.any():
            raise PlanError(f'{where}: sale of row {int(rows[bad][0])} of cohort {a} ({n} rows)')
        dq[a] = np.bincount(rows, sd[m], minlength=n)
    for a, d in dq.items():
        q = np.asarray(held[a], float)
        e = np.asarray(enc.get(a, np.zeros(len(q))), float)
        after = q + d
        # beyond the rounding of a whole holding sold (W1 run 7, month 287: 200.10114906531166
        # held, 200.10114906531172 sold)
        noise = TOL * np.maximum(1.0, np.abs(q))
        flip = ((np.sign(after) * np.sign(q) < 0) | (q == 0)) & (np.abs(after) > noise)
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
    if not np.allclose(supplied, cost, rtol=1e-9, atol=1e-12):
        plan = replace(plan, cost=cost, diagnostics=dict(plan.diagnostics, cost_supplied=supplied))
    # tenth check m-4: the post-plan buffer the model holds is the core's (post_buffer of the
    # plan's post-trade units), not a strategy's number (-1e12 suppressed the funding top-up)
    from .decision import post_buffer, post_units
    buf = float(post_buffer(inp, *post_units(inp, plan)))
    sup = plan.diagnostics.get('buffer_after')
    if sup is None or not (float(sup) == buf):
        d = dict(plan.diagnostics, buffer_after=buf)
        if sup is not None:
            d['buffer_after_supplied'] = sup
        plan = replace(plan, diagnostics=d)
    return plan
