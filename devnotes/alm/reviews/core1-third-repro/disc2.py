from common import *
from almcore.portfoliolib import decision as dec
from almcore import portfoliolib as pf
import model.helpers as mh
for s, r, t in [(0, 25, 11), (0, 1, 23), (1, 37, 23)]:
    P = m.Path[s]; R = P.Run[r]
    D = R.Decision[t]; inp = D.inputs()
    pl = R.decision(t)['plan']
    f = np.asarray(P.fxv(t)); C = len(f)
    _, tc, _ = mh.plan_trades(pl, t, R.new_cohorts(t), R.cohort, lambda d: R.val(d, t),
                              lambda d: R.haircut_rates(d, t, 'sales'), R.qty(t - 1), C)
    conv, _ = mh.plan_fx(pl, C, f)
    q = R.held_after_decision(t)
    NS = len(R.mtm(t, False))
    mt = sum((pf.mtm_by_netting(R.cohort(d), q[d], R.dval(d, t), NS) for d in q), np.zeros(NS))
    vm_ = pf.coll_matrix(mt / f[R.csa_ccy()], R.csa_ccy(), C) - R.coll_pre(t)
    model_c = R.cash_pre(t) + tc - np.asarray(pl.cost, float) + conv + vm_.sum(axis=0)
    strat_c = np.asarray(inp.cash, float) + np.asarray(pl.cash_delta, float)
    print(f"s={s} r={r} t={t}: model cash {np.round(model_c,3)} strategy {np.round(strat_c,3)} diff {np.round(model_c-strat_c,4)}")
    print('   tc', np.round(tc,3), 'cost', np.round(pl.cost,4), 'conv', np.round(conv,3), 'cash_delta', np.round(pl.cash_delta,3), 'vm_post-vm_pre', np.round(vm_.sum(0)-R.vm_pre(t).sum(0),4))
    # strategy implied trade cash per currency: buys at price
    print('   mtm post by netting', np.round(mt, 2), ' mtm pre', np.round(R.mtm(t, False), 2))
