"""F8: pro-rata funding between decisions (``fixedprop2.prorata_funding``) as the default of
every policy, against Milestone I's funding sale ('m1'), on the rule (run 0), optimiser (run 2)
and Bermuda (runberm, at the capture's opening) runs, strategy mode.

usage:
  python fund_run.py check RUN            accounting identities and what differs, both modes
                                          -> results/check_<RUN>.json
Identities per month: cash roll-forward (cash = cash before + trade cash + conversions + margin
+ sweep), units roll-forward (months without a merge: q = q_prev + dq, matured rows zeroed),
liquidity after a funding month >= floor.  What differs: funding months, value sold, rows sold,
realised gain on funding sales (sale value - cost paid, units x (pv - pk_cost)), haircut and
spread cost, closing value, rows held.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import step as st  # noqa: E402
import fixedprop2 as fp  # noqa: E402
from model import helpers as mh  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


class Obs:
    def __init__(self, path, P):
        self.path, self.P = path, P
        self.prev = None
        self.w = dict(cash_rollforward=0.0, units_rollforward=0.0)
        self.f = dict(funding_months=0, value_sold=0.0, rows_sold=0, realised_gain=0.0,
                      haircut=0.0, cost=0.0, min_gap_rel=np.inf, max_gap_rel=-np.inf,
                      below_floor_months=0, decision_value_sold=0.0,
                      sold_value_no_cost=0.0, max_over_rel_need=-np.inf)
        self.prev_books = {}
        self.rows, self.value = [], []

    def __call__(self, M):
        P, t = self.P, M.t
        f = self.path.fxv[t]
        r = M.cash - (M.cash_pre + M.trade_cash + M.conv + M.vm.sum(axis=0) + M.sweep)
        self.w['cash_rollforward'] = max(self.w['cash_rollforward'],
                                         float(np.abs(r).max()) / max(1.0, abs(M.value)))
        q0 = self.prev
        if q0 is not None and set(M.qty) <= set(q0) | set(M.dq):
            for d, u in M.qty.items():
                base = q0.get(d, np.zeros(len(u))) + M.dq.get(d, 0.0)
                base = np.where(np.asarray(M.books[d].pk_last_pay) <= self.path.date[t], 0.0,
                                base)
                self.w['units_rollforward'] = max(self.w['units_rollforward'],
                                                  float(np.max(np.abs(u - base), initial=0.0)))
        funding = (not M.decision) and M.plan.method not in ('none',) and M.funding_need > 0
        sold = 0.0
        for d, dq in M.dq.items():
            if d in M.new:
                continue
            s = np.maximum(-dq, 0.0)
            if not s.any():
                continue
            v = M.vals[d]
            sold += float(s @ v.pvc)
            if funding:
                self.f['rows_sold'] += int((s > 0).sum())
                b = M.books.get(d) or self.prev_books.get(d)
                cost = None if b is None else b.pk_cost
                if cost is not None:
                    cost = np.asarray(cost, float)
                    ok = np.isfinite(cost) & (s > 0)
                    self.f['realised_gain'] += float(s[ok] @ (v.pv[ok] - cost[ok]))
                    self.f['sold_value_no_cost'] += float(s[~ok] @ v.pvc[~ok])
        if funding:
            self.f['funding_months'] += 1
            self.f['value_sold'] += sold
            self.f['haircut'] += float(np.asarray(M.haircut) @ f)
            self.f['cost'] += float(M.cost_rep)
            liq = float(mh.liquidity(M.cash, f, P.REP, P.param('fx_cost')))
            g = (liq - M.cash_floor) / max(1.0, M.cash_floor)
            self.f['min_gap_rel'] = min(self.f['min_gap_rel'], g)
            self.f['max_gap_rel'] = max(self.f['max_gap_rel'], g)
            self.f['below_floor_months'] += g < -1e-9
            self.f['max_over_rel_need'] = max(self.f['max_over_rel_need'],
                                              (liq - M.cash_floor) / max(1e-12, M.funding_need))
        elif M.plan.method not in ('none',):
            self.f['decision_value_sold'] += sold
        self.rows.append(int(sum(int(np.count_nonzero(u)) for u in M.qty.values())))
        self.value.append(float(M.value))
        self.prev = {d: np.array(u) for d, u in M.qty.items()}
        self.prev_books = dict(M.books)
        return None


def run_one(run, mode_f):
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'strategy')
    P.funding_mode = mode_f
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    obs = Obs(path, P)
    P.emit = obs
    tf = [0.0, 0]
    f0 = P.funding

    def fund(*a, **k):
        t1 = _pc()
        try:
            return f0(*a, **k)
        finally:
            tf[0] += _pc() - t1
            tf[1] += 1
    P.funding = fund
    c0, _ = st.opening_carry(path, spec, P)
    obs.prev = {d: np.array(u) for d, u in c0.qty.items()}
    obs.prev_books = dict(c0.books)
    t0 = _pc()
    carry, _, _ = st.run_loop(c0, mis, P, strat)
    return dict(funding=mode_f, loop_s=_pc() - t0, funding_s=tf[0], funding_calls=tf[1],
                identities=obs.w, differs=obs.f, end_value=obs.value[-1],
                rows_held_mean=float(np.mean(obs.rows)), rows_held_max=max(obs.rows),
                rows_held_end=obs.rows[-1], note='functional run (timers informational)')


def cmd_check(a):
    run = int(a[0]) if a[0].isdigit() else a[0]
    res = dict(run=run, m1=run_one(run, 'm1'), prorata=run_one(run, 'prorata'))
    (HERE / 'results' / f'check_{run}.json').write_text(json.dumps(res, indent=1, default=float))
    for k in ('m1', 'prorata'):
        r = res[k]
        print(run, k, json.dumps(dict(loop=round(r['loop_s'], 2), fund_s=round(r['funding_s'], 3),
                                      calls=r['funding_calls'], id=r['identities'],
                                      end_value=r['end_value'], rows_mean=r['rows_held_mean'],
                                      **r['differs']), default=float))


if __name__ == '__main__':
    {'check': cmd_check}[sys.argv[1]](sys.argv[2:])
