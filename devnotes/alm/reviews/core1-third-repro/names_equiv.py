import sys
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import test_mandate as TM
from almcore.mandate import xmandate, lp_decide, A
from almcore.mandate.xmandate import Limit

def r_names_dense(m, D, p, V):
    if p.buy_names <= 1 or not D.cand.n:
        return
    tot = (A.absinv * V.buy).sum()
    m.subject_to('names', A.absinv * V.buy - tot.expand(D.cand, key='ccy', weight=1.0 / p.buy_names)
                 <= 0.0, relax=p.relax_weight('names'))

rng = np.random.default_rng(7)
fx = np.array([1.0, 1.1])
worst = 0.0; nsame = 0; ncase = 0
for case in range(16):
    n_iss = int(rng.integers(2, 12))
    bn = int(rng.choice([2, 3, 7, 20, 50]))
    cash = np.array([float(rng.uniform(5e4, 6e5)), float(rng.uniform(0, 1e5))])
    tol = float(rng.choice([0.05, 0.5, 1e6]))
    turn = float(rng.choice([0.1, 0.3, 1.0]))
    lim = (Limit('issuer', 'issuer', max_share=float(rng.choice([0.01, 0.03, 1.0]))),) if case % 2 else ()
    inp = TM.inputs(C=2, cash=cash, cand=TM.pool(fx, 2, 2, n_iss=n_iss))
    md = TM.mandate(kr_tol_rel=tol, allow_derivatives=bool(case % 3 == 0), turnover_max=turn, buy_names=bn)
    if lim:
        md = md.with_params(limits=lim)
    try:
        ps = lp_decide(md, inp, pricing=0)
        pd = lp_decide(md.with_rule('names', r_names_dense), inp, pricing=0)
    except Exception as e:
        print('case', case, 'error', repr(e)); continue
    ncase += 1
    os_, od = ps.diagnostics.get('objective'), pd.diagnostics.get('objective')
    same_rows = np.array_equal(ps.buy_rows, pd.buy_rows)
    du = float(np.max(np.abs(ps.buy_units - pd.buy_units))) if same_rows else float('nan')
    # each plan feasible for the other formulation's names rows (the buy projection)
    def names_ok(p):
        v = np.abs(p.buy_units * inp.cand.v[p.buy_rows])
        return (v.max() <= v.sum() / bn * (1 + 1e-7) + 1e-6) if len(v) else True
    nsame += same_rows
    rel = abs(os_ - od) / max(abs(od), 1) if (os_ is not None and od is not None) else None
    if rel is not None: worst = max(worst, rel)
    print(f'case {case}: n_iss={n_iss} bn={bn} tol={tol} turn={turn} lim={bool(lim)} status {ps.status}/{pd.status} '
          f'obj sparse={os_} dense={od} rel={rel} same rows={same_rows} max|du|={du:.2e} names ok {names_ok(ps)}/{names_ok(pd)} n_buy={len(ps.buy_rows)}/{len(pd.buy_rows)}')
print('cases', ncase, 'same rows', nsame, 'worst rel objective diff', worst)
