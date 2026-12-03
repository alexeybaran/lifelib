"""The numbers behind REPORT's statements on the fixture (live model; the tests assert bounds on
the same quantities).  usage: python bench/report_numbers.py [OUT.json]"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
import abs3_path  # noqa: E402

import numpy as np  # noqa: E402

import fixture as F  # noqa: E402
from almcore import assetlib  # noqa: E402
from almcore.assetlib import books  # noqa: E402
from almcore.portfoliolib import decision as dec  # noqa: E402
from model import universe as U  # noqa: E402


def main(out):
    m = F.build()
    P0, PS = m.Path[0], m.Path[F.STRESS]
    res = {}
    labs = list(P0.Supplier.k_labels())
    # expectation vs realisation
    fb = P0.Supplier.flowbook(-1)
    res['forward_path_E_minus_R_max'] = max(float(np.abs(fb.E[:, v, v:] - fb.R[:, v:]).max())
                                           for v in (0, 12, 24, 36))
    fs = PS.Supplier.flowbook(-1)
    e, r = fs.E[:, 29, 30:].sum(axis=1), fs.R[:, 30:].sum(axis=1)
    res['stress_path_receipts_months_30_47'] = dict(expected_as_of_29=e.tolist(), realised=r.tolist())
    # values, risk: deal -1 at node 12, prepayment-adjusted vs flows held
    N = P0.Supplier.Deal[-1].Node[12]
    K = N.risk()
    info = m.Scenarios.set_info()
    plan = P0.risk_plan()
    held = np.asarray(assetlib.value_risk(assetlib.attach(N.book(0), info), N.ctx(0), plan).lk)
    par = m.Scenarios.shock_index('par.USD')
    res['node12_V'] = fb.V[:, 12].tolist()
    res['node12_par_K_prepay_adjusted'] = K[:, labs.index('par.USD')].tolist()
    res['node12_par_K_flows_held'] = held[:, par].reshape(-1, 2).sum(axis=1).tolist()
    res['node12_spread_K'] = {l: K[:, labs.index(l)].tolist() for l in labs if l.startswith('spread')}
    res['zs'] = [float(x) for x in P0.Supplier.Deal[-1].zs()]
    # hedge: tranche M at node 0 by par swaps at the five keys
    ctx = P0.ctx(-1)
    att = assetlib.attach(fb, info, m.Universe.csas)
    st = dec.Settings(kr_cols=np.arange(10), J=5, edges=np.array([12]), codes=m.Universe.codes)
    tr = dec.unit_table(att, assetlib.value_risk(att, ctx, plan), ctx, st)
    eff = U.spot_date(U.node_date(0))
    tpl = books.prepare([U.irs('USD', eff, y, 0.0, True, 'CPTY2') for y in (2, 5, 10, 20, 30)],
                        U.conventions())
    a0, a1 = (assetlib.attach(books.reprice(tpl, [x] * 5), info, m.Universe.csas) for x in (0.0, 1.0))
    rates = U.par_rates(tpl, assetlib.values(a0, ctx), assetlib.values(a1, ctx))
    sw = assetlib.attach(books.reprice(tpl, rates), info, m.Universe.csas)
    swt = dec.unit_table(sw, assetlib.value_risk(sw, ctx, plan, shocked=lambda k: P0.ctx_shock(-1, k)), ctx, st)
    A = swt.kr[:, :5].T
    k_tr = tr.kr[2, :5]
    n = np.linalg.solve(A, -k_tr)
    N0 = P0.Supplier.Deal[-1].Node[0]
    h0 = np.asarray(assetlib.value_risk(assetlib.attach(N0.book(0), info), ctx, plan).lk)[:, :5]
    n_static = np.linalg.solve(A, -h0.reshape(-1, 2, 5).sum(axis=1)[2])
    res['hedge_M_node0'] = dict(tranche_kr=k_tr.tolist(), swap_notionals=n.tolist(),
                                residual=(k_tr + A @ n).tolist(),
                                static_notionals=n_static.tolist(),
                                static_residual=(k_tr + A @ n_static).tolist())
    # portfolio
    runs = {}
    for rr in (0, 1, 2, 3, 4, 5):
        R = P0.Run[rr]
        q0 = R.qty(-1)
        v_abs = sum(float(q0[c] @ R.val(c, -1).pv) for c in q0 if c < 0)
        v_all = sum(float(q0[c] @ R.val(c, -1).pv) for c in q0)
        bought = {dm: R.decision(dm)['flow_units'].tolist() for dm in (11, 23, 35)}
        sold = {}
        for dm in (11, 23, 35):
            p = R.decision(dm)['plan']
            sold[dm] = float(sum(abs(x) for c, x in zip(p.sell_cohort, p.sell_units) if c < 0 or c >= 500_000))
        runs[rr] = dict(label=R.run_spec().label, abs_share_opening=v_abs / v_all,
                        flow_units_bought=bought, abs_units_sold=sold,
                        spv_shares_after={dm: {k: v for k, v in R.limit_breaches(dm).items() if 'SPV' in k}
                                          for dm in (11, 23)})
    res['runs'] = runs
    Path(out).write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, default=float)[:2000])


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'results' / 'numbers.json')
