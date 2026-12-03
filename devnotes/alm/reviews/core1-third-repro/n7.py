from common import *
import model.helpers as mh
from almcore import portfoliolib as pf
P = m.Path[0]
names = list(m.Universe.csas.names)
for r in (5, 36):
    R = P.Run[r]
    t = 11
    q = R.qty(t - 1)
    NS = len(names)
    V = R.mtm(t, False)
    f = np.asarray(P.fxv(t))
    sd = R.stress_dmtm(t)
    for k, sname in enumerate(R.param('stresses')):
        j = m.Scenarios.shock_index(sname)
        cs = P.ctx_shock(t, j); c0 = R.ctx(t)
        fx_s = np.array([cs.fx_today(i) for i in range(len(f))]); fx0 = np.array([c0.fx_today(i) for i in range(len(f))])
        Vs = np.zeros(NS)
        for d in q:
            st = mh.dval(R.cohort(d), m.Scenarios.set_info(), m.Universe.csas, cs)
            Vs += pf.mtm_by_netting(R.cohort(d), q[d], st, NS)
        cc = R.csa_ccy()
        for n in range(NS):
            c = cc[n]
            local_call = Vs[n] / fx_s[c] - V[n] / fx0[c]            # in the CSA currency
            hand = local_call * fx_s[c]
            naive = Vs[n] - V[n]
            print(f'r={r} {sname:12s} {names[n]} csa ccy={c} fx0={fx0[c]:.5f} (fxv {f[c]:.5f}) fx_s={fx_s[c]:.5f}  V={V[n]:12,.2f} Vs={Vs[n]:12,.2f}  hand call={hand:12,.4f}  model={sd[k][n]:12,.4f}  naive Vs-V={naive:12,.2f}')
