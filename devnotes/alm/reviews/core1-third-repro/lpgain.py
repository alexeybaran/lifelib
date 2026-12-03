from common import *
from dataclasses import replace
from almcore.portfoliolib import decision as dec
P = m.Path[0]
def parts(inp, pl):
    qh, qc = dec.post_units(inp, pl)
    tabs = [(inp.held, qh), (inp.cand, qc)]
    cf = float(inp.window) + sum(float(np.asarray(u) @ x.wcf) for x, u in tabs if x is not None and x.n)
    S = inp.held.dvd.shape[1]
    st = [sum(float(np.asarray(u) @ x.dvd[:, k]) for x, u in tabs if x is not None and x.n) for k in range(S)]
    dv_c = [float(np.asarray(qc) @ inp.cand.dvd[:, k]) for k in range(S)]
    dv_h = [float(np.asarray(qh) @ inp.held.dvd[:, k]) for k in range(S)]
    return cf, st, dv_h, dv_c
for r, t, oc in [(25, 23, 0.9), (25, 23, 0.7), (1, 23, None), (1, 11, None), (30, 23, None)]:
    R = P.Run[r]
    inp = R.Decision[t].inputs()
    if oc is not None:
        inp = replace(inp, floor=oc * R.value_pre(t))
    pl = R.strategy().decide(inp, trial=R.trial_id(), k=R.decision_index(t)) if oc is not None else R.decision(t)['plan']
    cf, st, dh, dc = parts(inp, pl)
    pre_st = [float(inp.held.q @ inp.held.dvd[:, k]) for k in range(len(st))]
    pre_cf = float(inp.window) + float(inp.held.q @ inp.held.wcf)
    nd = sum(1 for x in pl.buy_rows if x < inp.cand.n and np.any(inp.cand.dvd[list(inp.cand.row).index(x) if False else 0] != 0))
    print(f"r={r} t={t} oc={oc} {pl.method}: stresses {inp.stresses}; PRE cf={pre_cf:,.0f} stress={np.round(pre_st)} bracket={max(0, -(pre_cf+min(pre_st))):,.0f} | POST cf={cf:,.0f} stress={np.round(st)} (held {np.round(dh)}, bought {np.round(dc)}) bracket={max(0, -(cf+min(st))):,.0f}  diag buffer_after={pl.diagnostics.get('buffer_after')}")
