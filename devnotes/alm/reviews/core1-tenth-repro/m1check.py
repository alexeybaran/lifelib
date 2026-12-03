"""M1: the ninth reviewer's BarbellSwap (rev9 strats/my_strategies.py, unchanged) on the T=36
fixture, path 0, run 70's object with hedge_share 0.5 (the reviewer's run 101); and the built-in
strategies' plans through take_plan (cost replaced? -> 'cost_supplied')."""
import sys, json
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
sys.path.insert(0, '/home/user/alm_build/rev9-scratch/strats')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
import my_strategies as MS

m = F.get()
for s, share in ((0, 0.5), (1, 1.0)):
    R = m.Path[s].Run[70]
    st = R.strategy()
    mine = MS.BarbellSwap(dict(st.params, hedge_share=share))
    st.decide = mine.decide
    for t in range(R.v0(), R.last() + 1):
        R.cash(t)
        if not R.is_decision(t):
            continue
        inp = R.Decision[t].inputs()
        c = inp.cand
        pl = R.decision(t)['plan']
        pos = np.searchsorted(c.row, pl.buy_rows)
        bu = np.asarray(pl.buy_units, float)
        tr = R.trades(t)
        print(json.dumps(dict(
            s=s, t=t, hedge_share=share, method=pl.method, month_method=R.plan(t).method,
            n_swaps=int((c.deriv[pos] & (c.kind[pos] == 1)).sum()),
            plan_cost_rep=float(np.asarray(pl.cost) @ inp.fx),
            sum_bu_cost_cash=float(bu @ c.cost_cash[pos]), sum_bu_cost_deriv=float(bu @ c.cost_deriv[pos]),
            sum_bu_cost_whole=float(bu @ c.cost[pos]),
            entry_cost=tr['entry_cost'], month_cost_rep=tr['cost_rep'],
            cost_supplied=('cost_supplied' in pl.diagnostics))), flush=True)

# built-in strategies: does take_plan replace their cost (cost_supplied)?  same check path?
out = {}
for r in (0, 1, 3, 9, 10, 12, 13, 15, 29, 30, 31, 68, 69):
    R = m.Path[0].Run[r]
    for t in range(R.v0(), R.last() + 1):
        if R.is_decision(t):
            pl = R.decision(t)['plan']
            d = pl.diagnostics
            out[(r, t)] = (R.strategy().kind, pl.method, 'cost_supplied' in d,
                           float(np.max(np.abs(np.asarray(d['cost_supplied']) - np.asarray(pl.cost))))
                           if 'cost_supplied' in d else 0.0)
for k, v in out.items():
    print(k, v)
