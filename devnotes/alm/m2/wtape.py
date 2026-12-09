"""W1: the reference run of the plain step (``step.py``) recorded as (1) a trade tape that the
kernel-held book replays and (2) the month-by-month figures it must reproduce.

The reference is ``step.run_loop`` with Milestone I's funding sale (``funding='m1'``, the
identity setting of X1/X2), ``fast_hold`` off (``portfoliolib.apply`` every month, as Milestone
I), on a capture:

* ``replay``   decisions apply the captured plans (X1 replay mode; equal to the capture);
* ``rule``     decisions made by the run's own strategy (strategy mode; run 0: Milestone I's rule);
* ``fixed``    decisions made by X6's fixed proportions (``fixedprop.FixedProportions``: buys pro
               rata over every eligible candidate; the book grows to 24-30 k rows);
* ``fixedm``   the same with the merge policy on (fold above 12 live cohorts: Milestone I's
               default), so that the 24-30 k-row book is merged too.

``n < 5000``: the opening book is f6's stratified sample (``booksample.apply``).

Tape (what the kernel takes as given; everything else it computes):
* the plans of decision months and of monthly reinvestment months: sales ``(cohort, row, dq)``
  in plan order, the plan's cost by currency, its FX conversions, the new cohorts (book and
  units, in the order the step adds them);
* at decisions under ``buffer_use='margin'`` the buffer held after the decision (a decision
  output: stressed valuations in Python), and the opening's;
* the opening position (Position openings: cohorts, units, encumbered units, cash).
Funding months are recorded too (plans, for the tape-mode check), but the kernel sizes and
applies funding sales itself.

Reference figures per month: cash, collateral, value, value before trades, receipts and their
haircut, MTM before and after, trade cash, haircut lost, FX conversions, sweep, floor, need,
liquidity, the plan's method, the cohort order, value by rating class (0..7, 8 = unrated) of
the closing holdings, and the full holdings at sampled months.

usage:  python wtape.py RUN MODE [N] [OUT]    (RUN: 0 | run2 | ... ; MODE: replay|rule|fixed|fixedm)
"""
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

import env

env.setup()

import pathdata  # noqa: E402
import step as st  # noqa: E402
import reinvest  # noqa: E402
from almcore.portfoliolib import decision as pdec  # noqa: E402

OUT = Path(os.environ.get('W1_OUT', '/root/alm_build/m2/w1/tapes'))
P1 = Path(__file__).resolve().parents[1] / 'experiments' / 'm2' / 'p1'
SAMPLE_EVERY = 25


def rating_class(book):
    """Rating class per package: the decision's rating code (0..7), 8 unrated."""
    from almcore.portfoliolib.decision import Codes
    codes = Codes()
    r = [c.get('rating') for c in book.contracts]
    g = np.array([codes.ratings.index(x) if x in codes.ratings else 8 for x in r], np.int64)
    return g


def class_values(M, books, G=9):
    """Value of the closing holdings by rating class: cohorts in order, rows in order, rows held
    only (u != 0), sequential sums (the kernel's ``k_class_value`` order)."""
    out = np.zeros(G)
    for d, u in M.qty.items():
        b = books[d]
        g = rating_class(b.book if hasattr(b, 'book') else b)
        pv = M.vals[d].pv
        for r in np.nonzero(u)[0]:
            out[g[r]] += u[r] * pv[r]
    return out


def setup(run, mode, n=5000):
    root = env.CAPTURE
    path = pathdata.PathData(root, run)
    if n < 5000:
        sys.path.insert(0, str(P1 / 'f6'))
        import booksample
        booksample.apply(path, n)
    spec = path.cap.run_spec['spec']
    if mode == 'fixedm':                        # fixed proportions with Milestone I's default
        import dataclasses                      # merge policy (fold above 12 live cohorts)
        from almcore.portfoliolib.spec import MergePolicy
        spec = dataclasses.replace(spec, merge=MergePolicy(threshold=12))
    S0 = st.strategy_object(path, spec)
    run_id = int(path.cap.manifest['run'])
    if mode in ('fixed', 'fixedm'):
        import fixedprop
        S = fixedprop.FixedProportions(dict(S0.params))
    else:
        S = S0
    P = st.make_policies(path, spec, S.params, S, trial=run_id, funding='m1')
    P.reinvest_policy = reinvest.reinvest
    if mode == 'replay':
        plans = path.cap.plans
        strat = st.Replay({t: plans[t] for t in path.cap.manifest['decisions']})
    else:
        import decide
        strat = decide.Deciding(S, trial=run_id)
    return path, spec, S, P, strat


def plan_record(p, new, nu):
    """The trades of a plan as the kernel takes them (``new``: {cohort: attached book},
    ``nu``: {cohort: units}, in the order the step adds them)."""
    return dict(method=p.method,
                sell_cohort=np.asarray(p.sell_cohort, np.int64).copy(),
                sell_row=np.asarray(p.sell_row, np.int64).copy(),
                sell_dq=np.asarray(p.sell_dq, float).copy(),
                cost=np.asarray(p.cost, float).copy(),
                fx_from=np.asarray(p.fx_from, np.int64).copy(),
                fx_to=np.asarray(p.fx_to, np.int64).copy(),
                fx_amount=np.asarray(p.fx_amount, float).copy(),
                fx_rate=np.asarray(p.fx_rate, float).copy(),
                fx_cost_rate=float(p.fx_cost_rate),
                new=[(int(d), (b.book if hasattr(b, 'book') else b), np.asarray(nu[d], float).copy())
                     for d, b in new.items()])


def record(run, mode, n=5000, out=None):
    t0 = time.perf_counter()
    path, spec, S, P, strat = setup(run, mode, n)
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    c0, v_open = st.opening_carry(path, spec, P)
    ref = []
    tape = {}
    samples = {}
    state = dict(books=dict(c0.books))

    orig_plan = strat.plan

    def plan(c, mi, M, P_):
        pl, new = orig_plan(c, mi, M, P_)
        state['new'] = {d: b for d, (b, u) in new.items()}
        state['new_units'] = {d: u for d, (b, u) in new.items()}
        return pl, new
    strat.plan = plan
    if P.reinvest_policy is not None:
        rp = P.reinvest_policy

        def rpol(c, mi, M, P_):
            r = rp(c, mi, M, P_)
            if r is not None:
                pl, new = r
                state['new'] = {d: b for d, (b, u) in new.items()}
                state['new_units'] = {d: u for d, (b, u) in new.items()}
            return r
        P.reinvest_policy = rpol
    after = getattr(strat, 'after', None)

    def emit(M):
        t = M.t
        p = M.plan
        new = state.pop('new', {})
        nu = state.pop('new_units', {})
        if mi_dec[t] or p.method == 'reinvest' or (len(p.sell_units) or len(p.buy_rows)):
            tape[t] = plan_record(p, new, nu)
        r = dict(t=t, cash=M.cash.copy(), coll=M.coll.copy(), value=float(M.value),
                 value_pre=float(M.value_pre), receipts=np.asarray(M.receipts, float).copy(),
                 rec_lost=np.asarray(M.rec_lost, float).copy(),
                 cash_pre=M.cash_pre.copy(), coll_pre=M.coll_pre.copy(),
                 mtm_pre=np.asarray(M.mtm_pre, float).copy(),
                 mtm_post=np.asarray(M.mtm_post, float).copy(),
                 trade_cash=np.asarray(M.trade_cash, float).copy(),
                 haircut=np.asarray(M.haircut, float).copy(), conv=np.asarray(M.conv, float).copy(),
                 cost=np.asarray(M.cost, float).copy(), sweep=np.asarray(M.sweep, float).copy(),
                 liquidity_pre=float(M.liquidity_pre), cash_floor=float(M.cash_floor),
                 operating_base=float(M.operating_base), funding_need=float(M.funding_need),
                 method=p.method, order=[int(d) for d in M.qty],
                 nrows=int(sum(len(u) for u in M.qty.values())),
                 nheld=int(sum(int(np.count_nonzero(u)) for u in M.qty.values())),
                 merge_ids=tuple(int(x) for x in M.merge_ids),
                 enc={int(d): e.copy() for d, e in M.enc.items()})
        books = dict(M.books)
        r['class_value'] = class_values(M, books)
        if t % SAMPLE_EVERY == 0 or t == months[-1] or mi_dec[t]:
            samples[t] = {int(d): u.copy() for d, u in M.qty.items()}
        ref.append(r)
        return None
    mi_dec = {mi.t: mi.is_decision for mi in mis}
    P.emit = emit
    held_buffer = {}
    if after is not None:
        def after2(c, mi, M, P_, qty, books):
            s = after(c, mi, M, P_, qty, books)
            held_buffer[mi.t] = s.held_buffer
            return s
        strat.after = after2
    else:
        orig_ds = st.decision_state

        def ds(plan_, mi, M, P_, qty, books):
            s = orig_ds(plan_, mi, M, P_, qty, books)
            held_buffer[mi.t] = s.held_buffer
            return s
        st.decision_state = ds
    t1 = time.perf_counter()
    carry, _, _ = st.run_loop(c0, mis, P, strat, keep=lambda t, em: None)
    t_loop = time.perf_counter() - t1
    o = spec.opening
    from model import helpers as mh
    if isinstance(o, mh.Scaled):
        opening = dict(kind='scaled', amount=float(o.amount), ratio=float(o.ratio),
                       cash=float(o.cash), target=float(o.amount if o.amount > 0
                                                         else o.ratio * path.liab_value(spec.v0 - 1)))
    else:
        opening = dict(kind='position',
                       cohorts=[(int(d), c0.books[d].book, c0.qty[d].copy(),
                                 c0.enc[d].copy() if d in c0.enc else None) for d in c0.qty],
                       cash=np.asarray(mh.ccy_vector(o.cash, path.info.currencies), float),
                       collateral=o.collateral)
    pr = S.params
    meta = dict(run=str(run), mode=mode, n=n, C=path.C, NS=path.NS, REP=path.REP, T=len(months),
                v0=int(spec.v0), merge=(bool(spec.merge.on), bool(spec.merge.at_decisions),
                                        int(spec.merge.threshold)),
                haircuts=spec.haircuts, decisions=[int(d) for d in path.cap.manifest['decisions']]
                if mode == 'replay' else [t for t in months if spec.is_decision(t)],
                params={k: pr.get(k) for k in (
                    'sale_mode', 'fx_cost', 'min_cash', 'operating_cash', 'operating_base',
                    'buffer_use', 'between', 'bond_cost', 'bond_half_spread', 'swap_cost_bp_yr',
                    'xccy_cost_bp_yr', 'buffer_at_open')},
                valuation=spec.valuation, sweep=bool(path.defaults['sweep']),
                opening_value=float(v_open), opening_cash=c0.cash.copy(),
                opening_coll=c0.coll.copy(), held_buffer_open=c0.dec.held_buffer,
                loop_s=t_loop, setup_s=t1 - t0)
    res = dict(meta=meta, opening=opening, tape=tape, ref=ref, samples=samples,
               held_buffer=held_buffer)
    if out is None:
        OUT.mkdir(parents=True, exist_ok=True)
        out = OUT / f'{run}_{mode}_{n}.pkl'
    with open(out, 'wb') as f:
        pickle.dump(res, f, protocol=5)
    return res, out


if __name__ == '__main__':
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    mode = a[1]
    n = int(a[2]) if len(a) > 2 else 5000
    res, out = record(run, mode, n)
    m = res['meta']
    print(out, 'loop', round(m['loop_s'], 2), 's; tape months', len(res['tape']),
          'max rows', max(r['nrows'] for r in res['ref']),
          'max cohorts', max(len(r['order']) for r in res['ref']))
